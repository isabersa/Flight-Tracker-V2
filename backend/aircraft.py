from aircraft_types import identify
from api_client import ADSBClient
from airlines import airline_details
from routes import lookup_route


def normalize_aircraft(raw):

    # Exclude airport ground vehicles.
    if raw.get("t") == "GND" or raw.get("category") in ("C1", "C2"):
        return None

    # Aircraft must have an identifier.
    icao = raw.get("hex")

    if not icao:
        return None

    # Aircraft must have valid coordinates.
    latitude = raw.get("lat")
    longitude = raw.get("lon")

    if not isinstance(latitude, (int, float)):
        return None

    if not isinstance(longitude, (int, float)):
        return None

    if not (-90 <= latitude <= 90):
        return None

    if not (-180 <= longitude <= 180):
        return None


    # Clean aircraft identification.
    original_callsign = (raw.get("flight") or "").strip()
    registration = (raw.get("r") or "").strip()

    # Identify the operator using the original ADS-B callsign.
    airline = airline_details(original_callsign)

    # Fall back to registration or ICAO address for display.
    callsign = original_callsign or registration or icao.upper()


    # Identify the aircraft manufacturer and model.
    aircraft_type = raw.get("t")

    manufacturer, model = identify(aircraft_type)


    # Determine aircraft ground status.
    altitude = raw.get("alt_baro")

    on_ground = altitude == "ground"

    if not isinstance(altitude, (int, float)):
        altitude = None


    # Direction of movement.
    track = raw.get("track")

    # Aircraft nose direction.
    heading = raw.get("true_heading")


    # Determine position freshness.
    position_age = raw.get("seen_pos")

    is_stale = (
        position_age is None
        or position_age > 30
    )


    # Construct normalized aircraft data.
    plane = {

        "icao": icao,

        "callsign": callsign,

        "registration": registration or None,

        "aircraft_type": aircraft_type,

        "aircraft_manufacturer": manufacturer,

        "aircraft_model": model,

        "airline_icao": airline["airline_icao"],

        "airline_name": airline["airline_name"],

        "airline_logo": airline["airline_logo"],

        "latitude": latitude,

        "longitude": longitude,

        "altitude_ft": altitude,

        "ground_speed_kt": raw.get("gs"),

        "vertical_rate_fpm": raw.get("baro_rate"),

        "mach": raw.get("mach"),

        "track_deg": track,

        "heading_deg": heading,

        "distance_nm": raw.get("dst"),

        "bearing_deg": raw.get("dir"),

        "on_ground": on_ground,

        "position_age_s": position_age,

        "is_stale": is_stale,

        "squawk": raw.get("squawk"),

        "emergency": raw.get("emergency")
    }


    # Identify the estimated flight route.
    # Only use an original ADS-B callsign.
    # Never use a fallback registration or ICAO address.
    plane["route"] = (
        lookup_route(plane)
        if original_callsign
        and not on_ground
        and altitude is not None
        else None
    )


    return plane


def process_aircraft(raw_aircraft, include_ground=False):

    aircraft = []

    for raw in raw_aircraft:

        plane = normalize_aircraft(raw)

        if plane is None:
            continue

        # Exclude aircraft that are not airborne.
        if not include_ground:

            if (
                plane["on_ground"]
                or plane["altitude_ft"] is None
            ):
                continue

        aircraft.append(plane)


    # Sort by distance from the tracking centre.
    aircraft.sort(

        key=lambda plane: (

            plane["distance_nm"]

            if plane["distance_nm"] is not None

            else float("inf")
        )
    )

    return aircraft


# Standalone live test.
if __name__ == "__main__":

    import json

    client = ADSBClient()

    try:

        data = client.fetch_aircraft()

        raw_aircraft = data["ac"]

        aircraft = process_aircraft(
            raw_aircraft,
            include_ground=False
        )

        print(f"Raw tracked objects: {len(raw_aircraft)}")

        print(f"Filtered aircraft: {len(aircraft)}")

        print("\nAircraft data:\n")

        for plane in aircraft:

            print(json.dumps(plane, indent=4))

    finally:

        client.close()