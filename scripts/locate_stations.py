"""Match MBTA station points to the 2010 Suffolk County Census tracts."""

import argparse
import csv
import io
from pathlib import Path
from zipfile import ZipFile

import shapefile
from pyproj import Transformer
from shapely.geometry import Point, shape


STATIONS = {
    "place-fenwy": ("Fenway", ("70186", "70187")),
    "place-nubn": ("Nubian", ("64", "64000")),
}
TO_NAD83 = Transformer.from_crs(4326, 4269, always_xy=True)


def read_gtfs(archive_path, stop_ids):
    with ZipFile(archive_path) as archive, archive.open("stops.txt") as stops:
        rows = csv.DictReader(io.TextIOWrapper(stops, encoding="utf-8-sig"))
        selected = [row for row in rows if row["stop_id"] in stop_ids]
    if {row["stop_id"] for row in selected} != set(stop_ids) or len(selected) != len(stop_ids):
        raise ValueError(f"Missing or duplicate stops in {archive_path}")
    return {row["stop_id"]: row for row in selected}


def find_tract(stop, tracts):
    longitude = float(stop["stop_lon"])
    latitude = float(stop["stop_lat"])
    point = Point(*TO_NAD83.transform(longitude, latitude))
    matches = [record for record, geometry in tracts if geometry.contains(point)]
    if len(matches) != 1:
        raise ValueError(f"Expected one tract interior for {stop['stop_id']}")
    record = matches[0]
    return record["GEOID10"], record["NAME10"]


def locate(gtfs, historic_gtfs, tiger):
    with shapefile.Reader(str(tiger)) as source:
        tracts = [
            (row.record.as_dict(), shape(row.shape))
            for row in source.iterShapeRecords()
        ]
    recent = read_gtfs(gtfs, STATIONS)
    historic = read_gtfs(
        historic_gtfs, [stop_id for _, child_ids in STATIONS.values() for stop_id in child_ids]
    )
    for parent_id, (name, child_ids) in STATIONS.items():
        station = recent[parent_id]
        if station["location_type"] != "1":
            raise ValueError(f"Expected a GTFS parent station for {parent_id}")
        geoid, tract = find_tract(station, tracts)
        historic_codes = {find_tract(historic[stop_id], tracts)[0] for stop_id in child_ids}
        yield {
            "station": name,
            "mbta_parent_stop_id": parent_id,
            "census_tract_2010": tract,
            "geoid_2010": geoid,
            "historic_boarding_points_match": str(historic_codes == {geoid}).lower(),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gtfs", required=True, type=Path)
    parser.add_argument("--historic-gtfs", required=True, type=Path)
    parser.add_argument("--tiger", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    options = parser.parse_args()
    rows = list(locate(options.gtfs, options.historic_gtfs, options.tiger))
    options.output_dir.mkdir(parents=True, exist_ok=True)
    output = options.output_dir / "station_tracts.csv"
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
