"""Offline airline identification and local logo discovery."""

import json
import re

from pathlib import Path
from functools import lru_cache


ROOT = Path(__file__).resolve().parent.parent

DATABASE_PATH = (
    ROOT / "backend" / "data" / "airlines" / "airlines.json"
)

LOGO_DIR = (
    ROOT / "frontend" / "assets" / "airlines"
)


# Valid ICAO operator designator.
ICAO_PATTERN = re.compile(r"^[A-Z]{3}$")


# Require a three-letter prefix followed by a flight number.
CALLSIGN_PATTERN = re.compile(r"^([A-Z]{3})[0-9][A-Z0-9]{0,4}$")


# Logo format preference.
LOGO_EXTENSIONS = (
    ".svg",
    ".png",
    ".webp",
    ".jpg",
    ".jpeg"
)


def load_airlines(path=DATABASE_PATH):
    """Load and validate the generated airline database."""

    path = Path(path)

    try:

        with path.open(
            "r",
            encoding="utf-8"
        ) as file:

            database = json.load(file)

    except (OSError, ValueError) as error:

        raise RuntimeError(
            f"Unable to load airline database: {path}"
        ) from error


    if not isinstance(database, dict):

        raise RuntimeError(
            "Invalid airline database structure."
        )


    airlines = database.get("airlines")


    if not isinstance(airlines, dict) or not airlines:

        raise RuntimeError(
            "Airline database is empty or invalid."
        )


    result = {}


    for code, entry in airlines.items():

        if (

            not isinstance(code, str)

            or not ICAO_PATTERN.fullmatch(code)

            or not isinstance(entry, list)

            or len(entry) != 2

        ):

            raise RuntimeError(
                f"Invalid airline database entry: {code}"
            )


        name, source = entry


        if (

            not isinstance(name, str)

            or not name.strip()

            or source not in ("vrs", "override")

        ):

            raise RuntimeError(
                f"Invalid airline information: {code}"
            )


        result[code] = name.strip()


    return result


# Load the database once.
AIRLINES = load_airlines()


def identify_airline(callsign):
    """Return the probable ICAO operator code and name."""

    if not isinstance(callsign, str):

        return None, None


    callsign = callsign.strip().upper()


    match = CALLSIGN_PATTERN.fullmatch(callsign)


    if match is None:

        return None, None


    code = match.group(1)

    name = AIRLINES.get(code)


    if name is None:

        return None, None


    return code, name


@lru_cache(maxsize=1024)
def find_logo(code):
    """Return the URL of an available local airline logo."""

    if (

        not isinstance(code, str)

        or not ICAO_PATTERN.fullmatch(code)

    ):

        return None


    for extension in LOGO_EXTENSIONS:

        filename = f"{code}{extension}"

        path = LOGO_DIR / filename


        if path.is_file():

            return f"/static/assets/airlines/{filename}"


    return None


def airline_details(callsign):
    """Return normalized airline identification information."""

    code, name = identify_airline(callsign)


    return {

        "airline_icao": code,
        "airline_name": name,
        "airline_logo": find_logo(code)

    }


# Standalone offline verification.
if __name__ == "__main__":

    print(f"Loaded {len(AIRLINES)} airline operators.")

    print()

    examples = [

        "ACA769",
        "ROU2065",
        "POE2947",
        "JZA238",
        "WJA123",
        "QTR768",
        "UAL456",
        "RPA3466",
        "ETD141",
        "C-FABC",
        "N123AB",
        "ZZZ123",

        None

    ]


    for callsign in examples:

        print(
            f"{str(callsign):<10} | "
            f"{airline_details(callsign)}"
        )