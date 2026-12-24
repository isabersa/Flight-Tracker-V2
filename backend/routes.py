"""Local route identification and geographical validation."""

import json
import logging
import math

from functools import lru_cache
from pathlib import Path


LOGGER = logging.getLogger(__name__)


# Local route database.
DATA_FILE = (

    Path(__file__).resolve().parent

    / "data"

    / "routes"

    / "routes.json"
)


HUB = "CYYZ"


# Route validation thresholds.
EARTH_RADIUS_NM = 3440.065

MAX_HUB_DISTANCE_NM = 60.0

MIN_HUB_DISTANCE_NM = 2.0

MAX_DIRECTION_ERROR_DEG = 75.0

MAX_POSITION_AGE_S = 30.0

MIN_GROUND_SPEED_KT = 70.0


# Load the route database once.
@lru_cache(maxsize=1)
def load_route_database():

    try:

        with DATA_FILE.open(

            "r",

            encoding="utf-8"

        ) as file:

            data = json.load(file)


        if (

            not isinstance(data, dict)

            or not isinstance(data.get("airports"), dict)

            or not isinstance(data.get("routes"), dict)

            or data.get("hub") != HUB

        ):

            raise ValueError("Invalid route database")


        return data


    except (OSError, ValueError) as error:

        LOGGER.warning(

            "Unable to load route database: %s",

            error
        )


        # A missing route database must not stop
        # the aircraft tracker from working.
        return {

            "airports": {},

            "routes": {}
        }


# Validate finite numerical values.
def valid_number(value):

    return (

        isinstance(value, (int, float))

        and not isinstance(value, bool)

        and math.isfinite(value)
    )


# Calculate the great-circle distance between two
# geographical coordinates in nautical miles.
def distance_nm(lat1, lon1, lat2, lon2):

    phi1 = math.radians(lat1)

    phi2 = math.radians(lat2)


    delta_phi = math.radians(lat2 - lat1)

    delta_lambda = math.radians(lon2 - lon1)


    a = (

        math.sin(delta_phi / 2) ** 2

        + math.cos(phi1)

        * math.cos(phi2)

        * math.sin(delta_lambda / 2) ** 2
    )


    a = max(0.0, min(1.0, a))


    c = 2 * math.atan2(

        math.sqrt(a),

        math.sqrt(1 - a)
    )


    return EARTH_RADIUS_NM * c


# Calculate the initial geographical bearing.
def bearing_deg(lat1, lon1, lat2, lon2):

    phi1 = math.radians(lat1)

    phi2 = math.radians(lat2)


    delta_lambda = math.radians(lon2 - lon1)


    y = (

        math.sin(delta_lambda)

        * math.cos(phi2)
    )


    x = (

        math.cos(phi1) * math.sin(phi2)

        - math.sin(phi1)

        * math.cos(phi2)

        * math.cos(delta_lambda)
    )


    return (

        math.degrees(math.atan2(y, x)) + 360

    ) % 360


# Calculate the shortest difference between two angles.
def angular_difference(angle1, angle2):

    return abs(

        (angle1 - angle2 + 180) % 360 - 180
    )


# Return an estimated route for a normalized aircraft.
def lookup_route(plane):

    callsign = (

        plane.get("callsign") or ""

    ).strip().upper()


    if not callsign:

        return None


    # Reject ground aircraft and stale positions.
    if plane.get("on_ground") or plane.get("is_stale"):

        return None


    # Retrieve aircraft position and movement.
    latitude = plane.get("latitude")

    longitude = plane.get("longitude")

    track = plane.get("track_deg")

    speed = plane.get("ground_speed_kt")

    age = plane.get("position_age_s")


    # All values are needed to validate the route.
    if not all(

        valid_number(value)

        for value in (

            latitude,

            longitude,

            track,

            speed,

            age
        )

    ):

        return None


    # Validate geographical coordinates.
    if not (

        -90 <= latitude <= 90

        and -180 <= longitude <= 180

    ):

        return None


    if not 0 <= track < 360:

        return None


    if not 0 <= age <= MAX_POSITION_AGE_S:

        return None


    if speed < MIN_GROUND_SPEED_KT:

        return None


    # Retrieve the known route from our local database.
    database = load_route_database()

    routes = database["routes"]

    airports = database["airports"]


    route = routes.get(callsign)


    if not route or len(route) != 2:

        return None


    origin, destination = route


    # Only accept Toronto Pearson arrivals/departures.
    if origin == destination or HUB not in route:

        return None


    origin_airport = airports.get(origin)

    destination_airport = airports.get(destination)

    hub_airport = airports.get(HUB)


    if not all((

        origin_airport,

        destination_airport,

        hub_airport

    )):

        return None


    hub_latitude = hub_airport["latitude"]

    hub_longitude = hub_airport["longitude"]


    # Calculate distance from Toronto Pearson.
    hub_distance = distance_nm(

        latitude,

        longitude,

        hub_latitude,

        hub_longitude
    )


    if not (

        MIN_HUB_DISTANCE_NM

        <= hub_distance

        <= MAX_HUB_DISTANCE_NM

    ):

        return None


    # Bearing from the aircraft toward YYZ.
    toward_hub = bearing_deg(

        latitude,

        longitude,

        hub_latitude,

        hub_longitude
    )


    # Estimated YYZ arrival.
    if destination == HUB:

        direction = "arrival"

        expected_track = toward_hub


    # Estimated YYZ departure.
    else:

        direction = "departure"

        expected_track = (toward_hub + 180) % 360


    # Reject aircraft moving in an inconsistent direction.
    direction_error = angular_difference(

        track,

        expected_track
    )


    if direction_error > MAX_DIRECTION_ERROR_DEG:

        return None


    # Return an estimated route.
    return {

        "origin": {

            "icao": origin,

            "code": origin_airport["code"],

            "city": origin_airport["city"]
        },


        "destination": {

            "icao": destination,

            "code": destination_airport["code"],

            "city": destination_airport["city"]
        },


        "direction": direction,

        "source": "vrs_standing_data",

        "estimated": True
    }