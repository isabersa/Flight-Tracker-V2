"""Build an offline ICAO airline database from VRS Standing Data."""

import csv
import io
import json
import re
import tarfile
import urllib.request

from collections import Counter
from pathlib import Path


# Use the same pinned source as our aircraft type database.
COMMIT = "a914e9a64f4881777fecaaa0e14657683ac0f255"

URL = (
    "https://codeload.github.com/"
    f"vradarserver/standing-data/tar.gz/{COMMIT}"
)

ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = ROOT / "backend" / "data" / "airlines"

OUTPUT = DATA_DIR / "airlines.json"

OVERRIDES = DATA_DIR / "overrides.csv"

ICAO_PATTERN = re.compile(r"^[A-Z]{3}$")


def valid_code(code):

    return bool(ICAO_PATTERN.fullmatch(code))


def choose_name(names):
    """Resolve duplicate operator records deterministically."""

    counts = Counter(names)

    return min(
        counts,
        key=lambda name: (-counts[name], len(name), name)
    )


def download_airlines():

    print("Downloading VRS standing data...")
    print(f"Source commit: {COMMIT}")

    with urllib.request.urlopen(URL, timeout=60) as response:

        archive = io.BytesIO(response.read())

    records = {}
    matched_files = 0
    discovered_headers = set()

    print("Processing airline records...")

    with tarfile.open(fileobj=archive, mode="r:gz") as tar:

        for member in tar.getmembers():

            if not member.isfile():
                continue

            path = member.name.lower()

            if not path.endswith(".csv"):
                continue

            # Restrict extraction to operator/airline datasets.
            if not any(
                part in ("operator", "airline", "operators", "airlines")
                for part in path.split("/")
            ):
                continue

            if "/schema-01/" not in path:
                continue

            extracted = tar.extractfile(member)

            if extracted is None:
                continue

            text = extracted.read().decode("utf-8-sig")

            reader = csv.DictReader(io.StringIO(text))

            if not reader.fieldnames:
                continue

            headers = {
                field.strip().lower(): field
                for field in reader.fieldnames
            }

            discovered_headers.add(tuple(headers))

            # Support common upstream column naming conventions.
            code_field = next(
                (
                    headers[key]
                    for key in (
                        "icao",
                        "icao code",
                        "icaocode"
                    )
                    if key in headers
                ),
                None
            )

            name_field = next(
                (
                    headers[key]
                    for key in (
                        "name",
                        "operator",
                        "operatorname",
                        "airline",
                        "airlinename"
                    )
                    if key in headers
                ),
                None
            )

            if not code_field or not name_field:
                continue

            matched_files += 1

            for row in reader:

                code = (
                    row.get(code_field) or ""
                ).strip().upper()

                name = (
                    row.get(name_field) or ""
                ).strip()

                if valid_code(code) and name:

                    records.setdefault(code, []).append(name)

    print(f"Matched source files: {matched_files}")

    # Prevent silently generating an incomplete database.
    if len(records) < 1000:

        raise RuntimeError(
            f"Only {len(records)} operator codes found. "
            "Check the upstream dataset schema. "
            f"Discovered headers: {sorted(discovered_headers)}"
        )

    print(f"Found {len(records)} unique operator codes.")

    return records


def apply_overrides(airlines):

    count = 0
    seen = set()

    with OVERRIDES.open(
        newline="",
        encoding="utf-8-sig"
    ) as file:

        for row in csv.DictReader(file):

            code = row["icao"].strip().upper()
            name = row["name"].strip()

            if not valid_code(code) or not name:

                raise ValueError(
                    f"Invalid airline override: {row}"
                )

            if code in seen:

                raise ValueError(
                    f"Duplicate airline override: {code}"
                )

            seen.add(code)

            airlines[code] = [name, "override"]

            count += 1

    return count


def main():

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    records = download_airlines()

    airlines = {

        code: [choose_name(names), "vrs"]

        for code, names in records.items()
    }

    override_count = apply_overrides(airlines)

    print(f"Applied {override_count} airline overrides.")

    database = {

        "source_commit": COMMIT,

        "airlines": airlines
    }

    # Write to a temporary file first to protect an existing database.
    temporary = OUTPUT.with_suffix(".tmp")

    with temporary.open(
        "w",
        encoding="utf-8",
        newline="\n"
    ) as file:

        json.dump(
            database,
            file,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False
        )

    temporary.replace(OUTPUT)

    print("\nDatabase generation completed.")

    print(f"Total operators: {len(airlines)}")

    print(f"Overrides applied: {override_count}")

    print(f"Output: {OUTPUT}")

    print(f"File size: {OUTPUT.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":

    main()