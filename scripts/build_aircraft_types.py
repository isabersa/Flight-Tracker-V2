"""Build aircraft_types.json from pinned VRS standing data."""

import csv
import io
import json
import re
import tarfile
import urllib.request

from collections import Counter
from pathlib import Path


# Change this commit to update the database.
COMMIT = "a914e9a64f4881777fecaaa0e14657683ac0f255"

URL = (
    "https://codeload.github.com/"
    f"vradarserver/standing-data/tar.gz/{COMMIT}"
)

DATA_DIR = (
    Path(__file__).resolve().parent.parent
    / "backend"
    / "data"
    / "aircraft_types"
)


# Valid ICAO type designator format.
CODE = re.compile(r"[A-Z0-9]{2,4}")


# Business and VIP conversions that should
# not represent the entire aircraft type.
VIP = re.compile(
    r"BBJ|ACJ|Prestige|Elegance",
    re.IGNORECASE
)


def choose(rows):

    """Select one representative manufacturer and model."""

    rows = [
        row for row in rows
        if not VIP.search(row[1])
    ] or rows

    counts = Counter(
        maker for maker, _ in rows
    )

    maker = min(
        counts,
        key=lambda name: (-counts[name], name)
    )

    model = min(
        (m for mk, m in rows if mk == maker),
        key=lambda m: (len(m), m)
    )

    return maker, model


def download_rows():

    """Download and extract aircraft type records."""

    print("Downloading VRS standing data...")
    print(f"Source commit: {COMMIT}")

    with urllib.request.urlopen(
        URL,
        timeout=120
    ) as response:

        archive = io.BytesIO(response.read())

    print("Processing aircraft type records...")

    rows = {}

    with tarfile.open(
        fileobj=archive,
        mode="r:gz"
    ) as tar:

        for member in tar:

            if not member.isfile():
                continue

            if (
                "/model-type/schema-01/" not in member.name
                or not member.name.endswith(".csv")
            ):
                continue

            extracted = tar.extractfile(member)

            if extracted is None:
                continue

            with extracted:
                text = extracted.read().decode("utf-8-sig")

            for row in csv.DictReader(io.StringIO(text)):

                code = row["ICAO"].strip().upper()
                maker = row["Manufacturer"].strip()
                model = row["Model"].strip()

                if (
                    CODE.fullmatch(code)
                    and maker
                    and model
                ):

                    rows.setdefault(
                        code, []
                    ).append((maker, model))

    # Detect unexpected changes to the source data.
    if len(rows) < 2000:

        raise RuntimeError(
            f"Only {len(rows)} codes found. "
            "Has the source format changed?"
        )

    print(f"Found {len(rows)} unique source aircraft types.")

    return rows


def apply_overrides(types):

    """Apply preferred aircraft display names."""

    override_file = DATA_DIR / "overrides.csv"

    seen = set()

    with open(
        override_file,
        newline="",
        encoding="utf-8-sig"
    ) as file:

        for row in csv.DictReader(file):

            code = row["code"].strip().upper()
            maker = row["manufacturer"].strip()
            model = row["model"].strip()

            if not CODE.fullmatch(code):

                raise ValueError(
                    f"Invalid override code: {code}"
                )

            if not maker or not model:

                raise ValueError(
                    f"Missing manufacturer or model: {code}"
                )

            if code in seen:

                raise ValueError(
                    f"Duplicate override: {code}"
                )

            seen.add(code)

            types[code] = [
                maker,
                model,
                "override"
            ]

    return len(seen)


def main():

    # Build the initial aircraft type dictionary.
    types = {

        code: [*choose(rows), "vrs"]

        for code, rows in download_rows().items()
    }


    # Apply our preferred aircraft names.
    override_count = apply_overrides(types)

    print(f"Applied {override_count} aircraft overrides.")


    # Define the generated database location.
    output = DATA_DIR / "aircraft_types.json"

    temporary = DATA_DIR / "aircraft_types.json.tmp"


    # Write to a temporary file first.
    # Replace the database only after a successful write.
    try:

        with open(
            temporary,
            "w",
            encoding="utf-8",
            newline="\n"
        ) as file:

            json.dump(
                {
                    "source_commit": COMMIT,
                    "types": types
                },
                file,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False
            )

        temporary.replace(output)

    finally:

        temporary.unlink(missing_ok=True)


    print("\nDatabase generation completed.")
    print(f"Total aircraft types: {len(types)}")
    print(f"Overrides applied: {override_count}")
    print(f"Output: {output}")
    print(f"File size: {output.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":

    main()