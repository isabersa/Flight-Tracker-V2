"""Offline lookup of aircraft names from ICAO type codes."""

import json
import re
from pathlib import Path


# Locate the generated aircraft type database.
DATA_FILE = (
    Path(__file__).resolve().parent
    / "data"
    / "aircraft_types"
    / "aircraft_types.json"
)


# Valid ICAO type designator format.
CODE = re.compile(r"[A-Z0-9]{2,4}")


def load_types(path=DATA_FILE):

    """
    Load aircraft type data into memory.

    Returns:
        Dictionary mapping ICAO type codes to
        (manufacturer, full aircraft model name).
    """

    try:

        with open(
            path,
            encoding="utf-8"
        ) as file:

            raw = json.load(file)["types"]

        if not isinstance(raw, dict):
            raise ValueError("Invalid database structure")

        types = {}

        for code, entry in raw.items():

            # Validate the ICAO type designator.
            if not CODE.fullmatch(code):

                raise ValueError(
                    f"Invalid aircraft type code: {code}"
                )

            # Validate the database entry structure.
            if not isinstance(entry, list) or len(entry) != 3:

                raise ValueError(
                    f"Invalid database entry: {code}"
                )

            maker, model, source = entry

            # Validate manufacturer and model names.
            if (
                not isinstance(maker, str)
                or not isinstance(model, str)
                or not maker.strip()
                or not model.strip()
            ):

                raise ValueError(
                    f"Invalid aircraft name: {code}"
                )

            maker = maker.strip()
            model = model.strip()

            full_name = f"{maker} {model}"

            types[code] = (
                maker,
                full_name
            )

        if not types:

            raise ValueError(
                "Aircraft type database is empty"
            )

        return types


    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError
    ) as error:

        raise RuntimeError(

            f"Aircraft type data unusable ({path}). "
            "Run: python scripts/build_aircraft_types.py"

        ) from error


# Load the database once when the module is imported.
TYPES = load_types()


def identify(code):

    """
    Identify an aircraft by its ICAO type designator.

    Returns:
        (manufacturer, full aircraft model name)

    Returns (None, None) when identification
    is unavailable.
    """

    if not isinstance(code, str):

        return None, None

    code = code.strip().upper()

    if not CODE.fullmatch(code):

        return None, None

    return TYPES.get(
        code,
        (None, None)
    )


# Standalone offline test.
if __name__ == "__main__":

    print(f"Loaded {len(TYPES)} aircraft types.\n")

    test_codes = [
        "B738",
        "B38M",
        "A359",
        "A21N",
        "DH8D",
        "E295",
        "C172",
        "GLF6",
        "EC35",
        " dh8d ",
        "ZZZZ",
        None
    ]

    for code in test_codes:

        manufacturer, model = identify(code)

        print(
            f"{str(code):<10} | "
            f"{model or 'Unknown aircraft type'}"
        )