#!/usr/bin/env python3
"""Reproduce the Massachusetts tract summaries from NHGIS version 20230403."""

import argparse
import csv
import json
from pathlib import Path
from statistics import mean, median


STATE_FIPS = "25"
EXPECTED_TRACTS = 1478
SOURCE_COLUMNS = ("state", "gisjoin", "H7V001_sf", "H7V001_dp")
GROUPS = (
    ("1-999", 1, 999),
    ("1000-2499", 1000, 2499),
    ("2500-4999", 2500, 4999),
    ("5000+", 5000, None),
)
THRESHOLDS = (
    500, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 4500,
    5000, 5500, 6000, 6500, 7000, 7500, 8000, 9000, 10000,
)


def load_population_pairs(path):
    """Return published and demonstration counts, validating tract identifiers."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        header = next(rows, [])
        missing = set(SOURCE_COLUMNS) - set(header)
        if missing:
            raise ValueError(f"Missing NHGIS column(s): {', '.join(sorted(missing))}")
        state, identifier, published, demonstration = (
            header.index(name) for name in SOURCE_COLUMNS
        )
        counts = {}
        for line_number, row in enumerate(rows, start=2):
            if not row:
                continue
            if len(row) <= state:
                raise ValueError(f"Missing state code at CSV record {line_number}.")
            if row[state].strip() != STATE_FIPS:
                continue
            try:
                gisjoin = row[identifier].strip()
                pair = int(row[published]), int(row[demonstration])
            except (IndexError, ValueError) as error:
                raise ValueError(
                    f"Incomplete record or invalid count at CSV record {line_number}."
                ) from error
            if not gisjoin or gisjoin in counts:
                raise ValueError(
                    f"Missing or duplicate GISJOIN at CSV record {line_number}."
                )
            if min(pair) < 0:
                raise ValueError(f"Negative count at CSV record {line_number}.")
            counts[gisjoin] = pair
    if len(counts) != EXPECTED_TRACTS:
        raise ValueError(
            f"Expected {EXPECTED_TRACTS} Massachusetts tracts for version 20230403; "
            f"found {len(counts)}."
        )
    return list(counts.values())


def group_results(counts):
    for label, lower, upper in GROUPS:
        pairs = [
            (published, demo)
            for published, demo in counts
            if lower <= published and (upper is None or published <= upper)
        ]
        differences = [abs(demo - published) for published, demo in pairs]
        relative = [
            100 * difference / published
            for difference, (published, _) in zip(differences, pairs)
        ]
        yield (
            label,
            len(pairs),
            f"{mean(differences):.2f}",
            f"{mean(relative):.3f}",
            f"{median(relative):.3f}",
        )


def threshold_results(counts):
    results = []
    distinct_crossing_tracts = set()
    for threshold in THRESHOLDS:
        upward = downward = 0
        for index, (published, demo) in enumerate(counts):
            if published < threshold <= demo:
                upward += 1
                distinct_crossing_tracts.add(index)
            elif demo < threshold <= published:
                downward += 1
                distinct_crossing_tracts.add(index)
        crossings = upward + downward
        results.append(
            (threshold, crossings, f"{100 * crossings / len(counts):.3f}", upward, downward)
        )
    return results, len(distinct_crossing_tracts)


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def analyze(nhgis, output_dir):
    counts = load_population_pairs(nhgis)
    differences = [abs(demo - published) for published, demo in counts]
    thresholds, distinct_crossing_tracts = threshold_results(counts)
    total_tracts = len(counts)
    unchanged = differences.count(0)
    zero_population = sum(published == 0 for published, _ in counts)
    summary = {
        "nhgis_version": "20230403",
        "state_fips": STATE_FIPS,
        "tracts": total_tracts,
        "changed_tracts": total_tracts - unchanged,
        "changed_pct": round(100 * (total_tracts - unchanged) / total_tracts, 2),
        "unchanged_tracts": unchanged,
        "unchanged_pct": round(100 * unchanged / total_tracts, 2),
        "mean_absolute_difference_residents": round(mean(differences), 2),
        "median_absolute_difference_residents": median(differences),
        "maximum_absolute_difference_residents": max(differences),
        "published_total_population": sum(published for published, _ in counts),
        "demonstration_total_population": sum(demo for _, demo in counts),
        "positive_published_population_tracts": total_tracts - zero_population,
        "zero_published_population_tracts": zero_population,
        "hypothetical_thresholds_tested": len(thresholds),
        "thresholds_without_crossings": sum(crossings == 0 for _, crossings, *_ in thresholds),
        "crossing_events": sum(crossings for _, crossings, *_ in thresholds),
        "distinct_crossing_tracts": distinct_crossing_tracts,
    }
    groups = list(group_results(counts))
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "population_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(
        output_dir / "population_groups.csv",
        (
            "published_population_group",
            "tracts",
            "mean_absolute_difference_residents",
            "mean_relative_difference_pct",
            "median_relative_difference_pct",
        ),
        groups,
    )
    write_csv(
        output_dir / "threshold_results.csv",
        (
            "threshold_residents",
            "crossing_tracts",
            "crossing_pct",
            "upward_crossings",
            "downward_crossings",
        ),
        thresholds,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--nhgis",
        type=Path,
        required=True,
        help="Path to nhgis_ppdd_20230403_p_tract.csv downloaded from IPUMS NHGIS.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("results"),
        help="Directory for the three aggregate outputs (default: results).",
    )
    args = parser.parse_args()
    try:
        analyze(args.nhgis.expanduser(), args.output_dir.expanduser())
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
