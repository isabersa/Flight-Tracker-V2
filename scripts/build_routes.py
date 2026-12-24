"""Build a local YYZ route database from VRS standing data."""

import csv
import io
import json
import re
import tarfile
import urllib.request

from pathlib import Path


# Same pinned source used for our aircraft and airline databases.
COMMIT = "a914e9a64f4881777fecaaa0e14657683ac0f255"

URL = (
    "https://codeload.github.com/"
    f"vradarserver/standing-data/tar.gz/{COMMIT}"
)


OUTPUT = (

    Path(__file__).resolve().parent.parent

    / "backend"

    / "data"

    / "routes"

    / "routes.json"
)


# Toronto Pearson International Airport.
HUB = "CYYZ"


CALLSIGN = re.compile(r"[A-Z]{3}\d[A-Z0-9]{0,4}")

AIRPORT = re.compile(r"[A-Z0-9]{4}")


# Read CSV records from a specific VRS dataset.
def rows(tar, section):

    for member in tar.getmembers():

        if (

            not member.isfile()

            or f"/{section}/schema-01/" not in member.name

            or not member.name.endswith(".csv")

        ):

            continue


        with tar.extractfile(member) as stream:

            reader = csv.DictReader(

                io.TextIOWrapper(

                    stream,

                    encoding="utf-8-sig",

                    newline=""
                )
            )


            for row in reader:

                yield {

                    key.strip().lower(): (value or "").strip()

                    for key, value in row.items()

                    if key is not None
                }


# Retrieve the first available field.
def first(row, *keys):

    return next(

        (
            row.get(key, "")

            for key in keys

            if row.get(key)
        ),

        ""
    )


# Read airport identification and coordinates.
def read_airports(tar):

    airports = {}


    for row in rows(tar, "airports"):

        icao = first(

            row,

            "icao",

            "icao_code"

        ).upper()


        if not AIRPORT.fullmatch(icao):

            continue


        try:

            latitude = float(

                first(row, "latitude", "lat")
            )


            longitude = float(

                first(

                    row,

                    "longitude",

                    "lon",

                    "lng",

                    "long"
                )
            )


        except ValueError:

            continue


        if not (

            -90 <= latitude <= 90

            and -180 <= longitude <= 180

        ):

            continue


        iata = first(

            row,

            "iata",

            "iata_code"

        ).upper()


        name = first(

            row,

            "name",

            "airportname"
        )


        city = first(

            row,

            "municipality",

            "city",

            "location"

        ) or name or icao


        airports[icao] = {

            "code":

                iata

                if re.fullmatch(r"[A-Z]{3}", iata)

                else icao,


            "city": city,

            "latitude": latitude,

            "longitude": longitude
        }


    if HUB not in airports:

        raise RuntimeError(

            "CYYZ airport metadata not found. "
            "Check the source schema."
        )


    return airports


# Read and validate known flight routes.
def read_routes(tar, airports):

    known = {}


    for row in rows(tar, "routes"):


        callsign = first(

            row,

            "callsign"

        ).upper()


        if not CALLSIGN.fullmatch(callsign):

            continue


        codes = tuple(

            first(

                row,

                "airportcodes",

                "airport_codes"

            ).upper().split("-")
        )


        # Reject invalid airport sequences.
        if (

            len(codes) < 2

            or not all(

                AIRPORT.fullmatch(code)

                for code in codes
            )

        ):

            codes = None


        # Keep only unambiguous callsign mappings.
        if callsign not in known:

            known[callsign] = codes


        elif known[callsign] != codes:

            known[callsign] = None


    if not known:

        raise RuntimeError(

            "No callsign records found. "
            "Check the source schema."
        )


    selected = {}


    for callsign, codes in known.items():


        # Reject unknown and multi-leg routes.
        if not codes or len(codes) != 2:

            continue


        origin, destination = codes


        # Origin and destination must differ.
        if origin == destination:

            continue


        # Only accept flights involving YYZ.
        if HUB not in codes:

            continue


        # Both airports must exist in our airport database.
        if (

            origin not in airports

            or destination not in airports

        ):

            continue


        selected[callsign] = list(codes)


    return selected


def main():

    print("Downloading VRS standing data...")

    print(f"Source commit: {COMMIT}")


    with urllib.request.urlopen(

        URL,

        timeout=120

    ) as response:

        archive = io.BytesIO(response.read())


    print("Processing airport and route records...")


    with tarfile.open(

        fileobj=archive,

        mode="r:gz"

    ) as tar:


        airports = read_airports(tar)

        routes = read_routes(tar, airports)


    if not routes:

        raise RuntimeError(

            "No usable YYZ routes found."
        )


    # Retain only airports used by our YYZ routes.
    used = {

        code

        for pair in routes.values()

        for code in pair
    }


    database = {

        "source_commit": COMMIT,

        "hub": HUB,

        "airports": {

            code: airports[code]

            for code in used
        },

        "routes": routes
    }


    OUTPUT.parent.mkdir(

        parents=True,

        exist_ok=True
    )


    OUTPUT.write_text(

        json.dumps(

            database,

            ensure_ascii=False,

            sort_keys=True,

            separators=(",", ":")
        ) + "\n",

        encoding="utf-8"
    )


    print("\nDatabase generation completed.")

    print(f"YYZ callsigns: {len(routes)}")

    print(f"Airports: {len(used)}")


    # Compare against aircraft seen in our previous live test.
    print("\nSample route lookups:")


    for callsign in (

        "ACA894",

        "FLE2623",

        "POE2632",

        "FLE411",

        "TSC273"

    ):

        route = routes.get(callsign)


        result = (

            " -> ".join(

                airports[code]["code"]

                for code in route
            )

            if route

            else "Unknown"
        )


        print(f"{callsign:10} | {result}")


    print(f"\nOutput: {OUTPUT}")

    print(

        f"File size: "

        f"{OUTPUT.stat().st_size / 1024:.1f} KB"
    )


if __name__ == "__main__":

    main()