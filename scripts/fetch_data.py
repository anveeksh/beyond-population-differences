"""Download the documented input releases and check their SHA-256 hashes."""

import argparse
import hashlib
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen
from zipfile import ZipFile


DATASETS = {
    "nhgis_ppdd_20230403_p_tract.zip": (
        "https://assets.nhgis.org/differential-privacy/v20230403/"
        "nhgis_ppdd_20230403_p_tract.zip",
        "269262385e940ab10ca340bd9ba101b6a74b357443f0eb93d9e55b647c5ac638",
    ),
    "usda-ers-2019-fara.xlsx": (
        "https://www.ers.usda.gov/media/5626/2019-large-retailer-access-map-lram-"
        "formerly-known-as-the-food-access-research-atlas-fara-data.xlsx?v=63438",
        "4faf369a75c0cd45e8707bd23c95f48ad055df3a643f59c3223a52490792daa8",
    ),
    "mbta-gtfs-20230401.zip": (
        "https://cdn.mbtace.com/archive/20230401.zip",
        "ec412aaf7cb36ac42fe260d42bead17d4377a06ba15e5923f034d8f4a48040d6",
    ),
    "mbta-gtfs-20100312.zip": (
        "https://cdn.mbtace.com/archive/20100312.zip",
        "18e2cfe084362ca7caee60564e5921c173778186016f902ff6954d0be449b68f",
    ),
    "tl_2010_25025_tract10.zip": (
        "https://www2.census.gov/geo/tiger/TIGER2010/TRACT/2010/tl_2010_25025_tract10.zip",
        "8608be740f58f0915fe83c7a2c1e3249b44b3bfd744ba614de4805f2371ab85e",
    ),
}
NHGIS_ZIP = "nhgis_ppdd_20230403_p_tract.zip"
NHGIS_CSV = "nhgis_ppdd_20230403_p_tract.csv"


def verify_file(path, expected):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"Unexpected SHA-256 for {path}: {actual} (expected {expected})")


def fetch(path, url, expected):
    if path.exists():
        verify_file(path, expected)
        print(f"Verified {path}")
        return

    request = Request(url, headers={"User-Agent": "beyond-population-differences/1.0"})
    with NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
    try:
        with urlopen(request, timeout=90) as source, temporary.open("wb") as output:
            shutil.copyfileobj(source, output)
        verify_file(temporary, expected)
        temporary.replace(path)
        print(f"Downloaded and verified {path}")
    finally:
        temporary.unlink(missing_ok=True)


def extract_nhgis(directory):
    with ZipFile(directory / NHGIS_ZIP) as archive:
        destination = directory / NHGIS_CSV
        member = archive.getinfo(NHGIS_CSV)
        temporary = None
        try:
            with NamedTemporaryFile(dir=directory, delete=False) as output:
                temporary = Path(output.name)
                with archive.open(member) as source:
                    shutil.copyfileobj(source, output)
            temporary.replace(destination)
            print(f"Extracted {destination}")
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw"))
    options = parser.parse_args()
    options.output_dir.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in DATASETS.items():
        fetch(options.output_dir / name, url, expected)
    extract_nhgis(options.output_dir)


if __name__ == "__main__":
    main()
