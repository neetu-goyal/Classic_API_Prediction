
import time
import requests

from functools import lru_cache
from threading import Lock


NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"

HEADERS = {
    "User-Agent": "TrafficMobilityAI/1.0 (Python Streamlit project)"
}

_request_lock = Lock()
_last_geocode_request = 0.0


def _respect_geocoding_limit():

    global _last_geocode_request

    with _request_lock:

        elapsed = time.monotonic() - _last_geocode_request

        if elapsed < 1.1:
            time.sleep(1.1 - elapsed)

        _last_geocode_request = time.monotonic()


@lru_cache(maxsize=500)
def geocode_location(location):

    _respect_geocoding_limit()

    params = {
        "q": f"{location}, India",
        "format": "jsonv2",
        "limit": 1,
        "countrycodes": "in"
    }

    try:

        response = requests.get(
            NOMINATIM_URL,
            params=params,
            headers=HEADERS,
            timeout=20
        )

        response.raise_for_status()

        results = response.json()

    except requests.RequestException as error:

        raise ValueError(
            f"Location search service unavailable: {error}"
        )

    if not results:

        raise ValueError(
            f"Location not found: {location}. "
            "Please enter a more specific location with city or PIN code."
        )

    return {
        "latitude": float(results[0]["lat"]),
        "longitude": float(results[0]["lon"]),
        "display_name": results[0]["display_name"]
    }


def get_route_details(pickup, drop):

    if not pickup or not pickup.strip():
        raise ValueError("Pickup location is required.")

    if not drop or not drop.strip():
        raise ValueError("Drop location is required.")

    # Convert addresses into coordinates

    pickup_location = geocode_location(pickup.strip())
    drop_location = geocode_location(drop.strip())

    pickup_lat = pickup_location["latitude"]
    pickup_lon = pickup_location["longitude"]

    drop_lat = drop_location["latitude"]
    drop_lon = drop_location["longitude"]

    # OSRM requires longitude,latitude order

    coordinates = (
        f"{pickup_lon},{pickup_lat};"
        f"{drop_lon},{drop_lat}"
    )

    try:

        response = requests.get(
            f"{OSRM_URL}/{coordinates}",
            params={
                "overview": "false",
                "steps": "false",
                "alternatives": "false"
            },
            headers=HEADERS,
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

    except requests.RequestException as error:

        raise ValueError(
            f"Routing service unavailable: {error}"
        )

    if data.get("code") != "Ok" or not data.get("routes"):

        raise ValueError(
            "Road route not found. Please try more specific locations."
        )

    route = data["routes"][0]

    distance_km = route["distance"] / 1000
    duration_min = route["duration"] / 60

    travel_minutes = max(1, round(duration_min))

    return {
        "pickup": pickup_location["display_name"],
        "drop": drop_location["display_name"],

        "distance_km": round(distance_km, 2),

        "travel_time_min": travel_minutes,
        "normal_time_min": travel_minutes,

        # OSRM public route does not provide live traffic.
        "traffic_delay_min": None,
        "traffic_level": "Live traffic unavailable",

        "route_name": "OpenStreetMap OSRM driving route",

        "pickup_lat": pickup_lat,
        "pickup_lon": pickup_lon,

        "drop_lat": drop_lat,
        "drop_lon": drop_lon
    }
