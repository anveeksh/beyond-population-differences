#!/usr/bin/env python3
"""Reproduce the 2019 USDA denominator substitution for Massachusetts tracts."""

import argparse
import csv
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from xml.parsers import expat
from zipfile import BadZipFile, ZipFile


FIXED_CUTOFF = Decimal("500")
SHARE_CUTOFF = Decimal("0.33")
ROUNDING_TOLERANCE = Decimal("0.0001")
GISJOIN_PATTERN = re.compile(r"G250[0-9]{3}0[0-9]{6}")
CASE_TRACTS = {"25025010204": "Fenway", "25025080601": "Nubian"}

# The data sheet in the official 2019 workbook corresponds to sheet3.xml.
# Check these headers before reading any data rows.
ATLAS_COLUMNS = {
    "A": "CensusTract",
    "B": "State",
    "D": "Urban",
    "E": "Pop2010",
    "J": "LILATracts_1And10",
    "O": "LowIncomeTracts",
    "R": "LA1and10",
    "Z": "LAPOP1_10",
}
MISSING_VALUES = {"", "NA", "NULL"}


@dataclass(frozen=True)
class AtlasTract:
    pop2010: int
    low_income: bool
    low_access: bool
    combined: bool
    beyond_distance: Decimal | None


class EndOfMassachusetts(Exception):
    """The worksheet has reached the next state after its Massachusetts block."""


def workbook_rows(workbook):
    """Read only the needed XLSX cells, retaining the decimal text stored in Excel."""
    records = []
    row = {}
    field = None
    shared = False
    token = None
    seen_header = False
    shared_strings = [
        "".join(item.itertext())
        for item in ET.fromstring(workbook.read("xl/sharedStrings.xml"))
    ]

    def start_cell(name, attributes):
        nonlocal row, field, shared, token
        if name == "row":
            row = {}
        elif name == "c":
            column = attributes["r"].rstrip("0123456789")
            field = ATLAS_COLUMNS.get(column)
            shared = attributes.get("t") == "s"
        elif name == "v" and field is not None:
            token = []

    def read_value(text):
        if token is not None:
            token.append(text)

    def end_cell(name):
        nonlocal token, seen_header
        if name == "v" and token is not None:
            value = "".join(token)
            row[field] = shared_strings[int(value)] if shared else value
            token = None
        elif name == "row":
            if not seen_header:
                if set(row) != set(ATLAS_COLUMNS.values()) or any(
                    label != value for label, value in row.items()
                ):
                    raise ValueError("The food-access workbook headers do not match the 2019 LRAM.")
                seen_header = True
            elif row.get("State") == "Massachusetts":
                records.append(row)
            elif records:
                # The official workbook is ordered by state and the expected
                # Massachusetts row count is verified below.
                raise EndOfMassachusetts

    parser = expat.ParserCreate()
    parser.StartElementHandler = start_cell
    parser.CharacterDataHandler = read_value
    parser.EndElementHandler = end_cell
    with workbook.open("xl/worksheets/sheet3.xml") as table:
        try:
            while chunk := table.read(512 * 1024):
                parser.Parse(chunk, False)
            parser.Parse(b"", True)
        except EndOfMassachusetts:
            pass
    return records


def atlas_flag(row, field):
    value = row.get(field)
    if value not in {"0", "1"}:
        raise ValueError(f"Invalid USDA flag {field} for tract {row.get('CensusTract')}.")
    return value == "1"


def read_atlas(path):
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Use the USDA 2019 LRAM Excel workbook to preserve stored precision.")

    with ZipFile(path) as workbook:
        rows = workbook_rows(workbook)

    atlas = {}
    for row in rows:
        geoid = row["CensusTract"]
        if not re.fullmatch(r"25[0-9]{9}", geoid) or geoid in atlas:
            raise ValueError(f"Invalid or duplicate USDA tract GEOID: {geoid}")
        atlas_flag(row, "Urban")
        low_income = atlas_flag(row, "LowIncomeTracts")
        low_access = atlas_flag(row, "LA1and10")
        combined = atlas_flag(row, "LILATracts_1And10")
        if combined != (low_income and low_access):
            raise ValueError(f"USDA's access and income flags do not reproduce the joint flag for {geoid}.")
        raw_numerator = row.get("LAPOP1_10", "").strip()
        numerator = None
        if raw_numerator.upper() not in MISSING_VALUES:
            numerator = Decimal(raw_numerator)
            if not numerator.is_finite() or numerator < 0:
                raise ValueError(f"Invalid USDA numerator for tract {geoid}.")
        atlas[geoid] = AtlasTract(int(row["Pop2010"]), low_income, low_access, combined, numerator)

    if len(atlas) != 1467:
        raise ValueError(f"Expected 1,467 Massachusetts tracts in the 2019 LRAM, found {len(atlas):,}.")
    return atlas


def read_nhgis(path):
    fields = ("state", "gisjoin", "H7V001_sf", "H7V001_dp")
    counts = {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source)
        header = next(reader, [])
        if not all(field in header for field in fields):
            raise ValueError("The CSV is missing columns from the NHGIS 20230403 population tract file.")
        state, gisjoin, published, demonstration = [header.index(field) for field in fields]
        for row in reader:
            if row[state] != "25":
                continue
            identifier = row[gisjoin]
            if not GISJOIN_PATTERN.fullmatch(identifier):
                raise ValueError(f"Invalid Massachusetts NHGIS GISJOIN: {identifier}")
            geoid = identifier[1:3] + identifier[4:7] + identifier[8:]
            if geoid in counts:
                raise ValueError(f"Duplicate NHGIS tract GEOID: {geoid}")
            pair = (int(row[published]), int(row[demonstration]))
            if min(pair) < 0:
                raise ValueError(f"Negative NHGIS population count for tract {geoid}.")
            counts[geoid] = pair
    if len(counts) != 1478:
        raise ValueError(f"Expected 1,478 Massachusetts NHGIS tracts, found {len(counts):,}.")
    return counts


def validate_join(counts, atlas):
    nhgis_only = counts.keys() - atlas.keys()
    atlas_only = atlas.keys() - counts.keys()
    if atlas_only or len(nhgis_only) != 11 or any(counts[geoid] != (0, 0) for geoid in nhgis_only):
        raise ValueError("Expected 11 unmatched zero-population NHGIS tracts and no Atlas-only tracts.")
    for geoid, source in atlas.items():
        published, demonstration = counts[geoid]
        if min(published, demonstration) <= 0:
            raise ValueError(f"The Atlas matched a nonpositive NHGIS population in tract {geoid}.")
        if source.pop2010 != published:
            raise ValueError(f"USDA's tract population does not match the published NHGIS count for {geoid}.")
    return len(nhgis_only)


def effective_cutoff(population):
    return min(FIXED_CUTOFF, SHARE_CUTOFF * population)


def analyze(counts, atlas):
    unmatched_zero = validate_join(counts, atlas)
    totals = Counter(
        both_populations_at_least_1516=0,
        reported_numerator=0,
        feasible_reported_numerator=0,
        infeasible_reported_numerator=0,
        rounding_overshoots_capped=0,
        feasible_numeric_baseline_flags_reproduced=0,
        feasible_numeric_low_access_crossings=0,
        feasible_numeric_combined_crossings=0,
        missing_numerator=0,
        missing_numerator_low_access_stable=0,
        missing_numerator_low_access_unresolved=0,
        missing_numerator_combined_stable=0,
        missing_numerator_combined_unresolved=0,
    )
    cases = []
    for geoid, source in atlas.items():
        published, demonstration = counts[geoid]
        prior = effective_cutoff(published)
        replacement = effective_cutoff(demonstration)
        if prior == replacement == FIXED_CUTOFF:
            totals["both_populations_at_least_1516"] += 1

        numerator = source.beyond_distance
        if numerator is None:
            totals["missing_numerator"] += 1
            # The baseline flag tells us which side of the old cutoff N was on.
            # A new cutoff moving away from that side cannot flip the flag.
            access_stable = (
                (source.low_access and replacement <= prior)
                or (not source.low_access and replacement >= prior)
            )
            combined_stable = access_stable or not source.low_income
            access_status = "stable" if access_stable else "unresolved"
            combined_status = "stable" if combined_stable else "unresolved"
            totals[f"missing_numerator_low_access_{access_status}"] += 1
            totals[f"missing_numerator_combined_{combined_status}"] += 1
        else:
            totals["reported_numerator"] += 1
            limit = min(published, demonstration)
            if numerator > limit + ROUNDING_TOLERANCE:
                totals["infeasible_reported_numerator"] += 1
                continue
            if numerator > limit:
                totals["rounding_overshoots_capped"] += 1
                numerator = Decimal(limit)
            totals["feasible_reported_numerator"] += 1
            original_access = numerator >= prior
            original_combined = original_access and source.low_income
            if original_access != source.low_access or original_combined != source.combined:
                raise ValueError(f"Recomputed baseline flags differ from published USDA flags for {geoid}.")
            totals["feasible_numeric_baseline_flags_reproduced"] += 1
            access_changes = original_access != (numerator >= replacement)
            combined_changes = access_changes and source.low_income
            totals["feasible_numeric_low_access_crossings"] += access_changes
            totals["feasible_numeric_combined_crossings"] += combined_changes
            access_status = "changed" if access_changes else "stable"
            combined_status = "changed" if combined_changes else "stable"

        if geoid in CASE_TRACTS:
            cases.append(
                {
                    "station": CASE_TRACTS[geoid],
                    "tract_geoid_2010": geoid,
                    "numerator_reported": "yes" if source.beyond_distance is not None else "no",
                    "effective_cutoff_published": str(prior),
                    "effective_cutoff_demonstration": str(replacement),
                    "low_access_result": access_status,
                    "low_income_and_low_access_result": combined_status,
                }
            )
    if len(cases) != len(CASE_TRACTS):
        raise ValueError("Both Boston case tracts must be present in the analysis.")

    summary = {
        "source_indicator": "USDA ERS 2019 Large Retailer Access Map (LRAM)",
        "distance": "1 mile urban / 10 miles rural",
        "method": "Fixed-numerator substitution of the NHGIS tract population total",
        "rounding_tolerance_residents": str(ROUNDING_TOLERANCE),
        "massachusetts_nhgis_tracts": len(counts),
        "matched_positive_population_tracts": len(atlas),
        "unmatched_zero_population_tracts": unmatched_zero,
        **totals,
    }
    return summary, sorted(cases, key=lambda item: item["station"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--atlas", required=True, type=Path, help="Official USDA 2019 LRAM XLSX")
    parser.add_argument("--nhgis", required=True, type=Path, help="NHGIS 20230403 tract population CSV")
    parser.add_argument("--output-dir", required=True, type=Path, help="Directory for aggregate results")
    args = parser.parse_args()

    try:
        summary, cases = analyze(read_nhgis(args.nhgis), read_atlas(args.atlas))
    except (OSError, BadZipFile, KeyError, ValueError, ArithmeticError) as error:
        parser.exit(1, f"Data validation failed: {error}\n")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = args.output_dir / "usda_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    cases_path = args.output_dir / "usda_station_cases.csv"
    with cases_path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(cases[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(cases)
    print(f"Wrote {summary_path} and {cases_path}")


if __name__ == "__main__":
    main()
