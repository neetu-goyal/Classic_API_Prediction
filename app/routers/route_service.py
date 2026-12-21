
import time
import requests

from functools import lru_cache
from threading import Lock


# =========================================================
# API CONFIGURATION
# =========================================================

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
PHOTON_URL = "https://photon.komoot.io/api/"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"

REQUEST_TIMEOUT = 30

HEADERS = {
    "User-Agent": "TrafficSense-AI/1.0 (route planning application)",
    "Accept": "application/json"
}

# Approximate Rajasthan bounding box
# west, south, east, north
RAJASTHAN_BOUNDS = {
    "west": 68.0,
    "south": 23.0,
    "east": 78.5,
    "north": 30.5
}

_nominatim_lock = Lock()
_last_request_time = 0


# =========================================================
# BASIC HELPERS
# =========================================================

def safe_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def normalize_location(value):
    return " ".join(str(value or "").split()).strip()


def is_valid_coordinates(lat, lon):
    return (
        -90 <= lat <= 90
        and -180 <= lon <= 180
        and not (lat == 0 and lon == 0)
    )


def is_inside_rajasthan(lat, lon):
    return (
        RAJASTHAN_BOUNDS["west"] <= lon <= RAJASTHAN_BOUNDS["east"]
        and RAJASTHAN_BOUNDS["south"] <= lat <= RAJASTHAN_BOUNDS["north"]
    )


def is_rajasthan_state(state):
    state = str(state or "").strip().lower()

    return state in [
        "rajasthan",
        "राजस्थान"
    ]


def _throttle_nominatim():
    global _last_request_time

    with _nominatim_lock:
        elapsed = time.time() - _last_request_time

        if elapsed < 1.1:
            time.sleep(1.1 - elapsed)

        _last_request_time = time.time()


def _is_rajasthan_result(lat, lon, state):
    """
    Prefer results explicitly identified as Rajasthan.
    If state information is missing, use approximate coordinates.
    """

    if state:
        return is_rajasthan_state(state)

    return is_inside_rajasthan(lat, lon)


# =========================================================
# LOCATION FORMATTING
# =========================================================

def _format_location(item, provider):
    address = item.get("address", {})

    lat = safe_float(item.get("lat"))
    lon = safe_float(item.get("lon"))

    state = address.get("state", "")
    country = address.get("country", "")

    return {
        "name": item.get("display_name", ""),
        "lat": lat,
        "lon": lon,
        "state": state,
        "country": country,
        "provider": provider
    }


# =========================================================
# NOMINATIM SEARCH
# =========================================================

def search_nominatim(query, limit=10):

    _throttle_nominatim()

    # Rajasthan is added as search context.
    search_query = f"{query}, Rajasthan, India"

    response = requests.get(
        NOMINATIM_URL,
        params={
            "q": search_query,
            "format": "jsonv2",
            "limit": limit,
            "addressdetails": 1,
            "countrycodes": "in",
            "viewbox": "68.0,30.5,78.5,23.0",
            "bounded": 0,
            "accept-language": "en"
        },
        headers=HEADERS,
        timeout=REQUEST_TIMEOUT
    )

    response.raise_for_status()

    results = []

    for item in response.json():

        location = _format_location(item, "Nominatim")

        lat = location["lat"]
        lon = location["lon"]

        if not is_valid_coordinates(lat, lon):
            continue

        country = location["country"].lower()

        if country and country not in ["india", "भारत"]:
            continue

        if not _is_rajasthan_result(
            lat,
            lon,
            location["state"]
        ):
            continue

        results.append(location)

    return results


# =========================================================
# PHOTON SEARCH
# =========================================================

def search_photon(query, limit=10):

    search_query = f"{query}, Rajasthan, India"

    response = requests.get(
        PHOTON_URL,
        params={
            "q": search_query,
            "limit": limit,
            "lang": "en",
            "lat": 26.5,
            "lon": 73.8
        },
        headers=HEADERS,
        timeout=REQUEST_TIMEOUT
    )

    response.raise_for_status()

    results = []

    for feature in response.json().get("features", []):

        properties = feature.get("properties", {})
        coordinates = feature.get("geometry", {}).get("coordinates", [])

        if len(coordinates) < 2:
            continue

        lon = safe_float(coordinates[0])
        lat = safe_float(coordinates[1])

        if not is_valid_coordinates(lat, lon):
            continue

        country = str(
            properties.get("country", "")
        ).strip().lower()

        if country and country not in ["india", "भारत"]:
            continue

        state = properties.get("state", "")

        if not _is_rajasthan_result(lat, lon, state):
            continue

        name = properties.get("name", query)

        parts = [
            name,
            properties.get("street"),
            properties.get("district"),
            properties.get("city"),
            properties.get("state"),
            properties.get("country")
        ]

        display_name = ", ".join(
            str(part).strip()
            for part in parts
            if part and str(part).strip()
        )

        results.append({
            "name": display_name,
            "lat": lat,
            "lon": lon,
            "state": state,
            "country": properties.get("country", ""),
            "provider": "Photon"
        })

    return results


# =========================================================
# LOCATION SEARCH OPTIONS
# =========================================================

def search_location_options(location):
    """
    Return up to five Rajasthan location suggestions.
    """

    query = normalize_location(location)

    if len(query) < 3:
        return []

    results = []

    # First: Nominatim
    try:
        results.extend(
            search_nominatim(query, limit=10)
        )

    except requests.RequestException:
        pass

    # Second: Photon fallback
    if len(results) < 5:

        try:
            photon_results = search_photon(
                query,
                limit=10
            )

            existing = {
                (round(item["lat"], 5), round(item["lon"], 5))
                for item in results
            }

            for item in photon_results:

                key = (
                    round(item["lat"], 5),
                    round(item["lon"], 5)
                )

                if key not in existing:
                    results.append(item)
                    existing.add(key)

        except requests.RequestException:
            pass

    # Remove duplicate results
    unique_results = []
    seen = set()

    for item in results:

        key = (
            round(item["lat"], 5),
            round(item["lon"], 5)
        )

        if key not in seen:
            unique_results.append(item)
            seen.add(key)

        if len(unique_results) >= 5:
            break

    return unique_results


# =========================================================
# GEOCODING
# =========================================================

@lru_cache(maxsize=500)
def geocode_location(location):

    query = normalize_location(location)

    if not query:
        raise ValueError("Please enter a location.")

    results = search_location_options(query)

    if not results:
        raise ValueError(
            f"Location not found: {query}"
        )

    # Remove generic location words.
    ignored_words = {
        "rajasthan", "india", "jodhpur",
        "jaipur", "udaipur", "city"
    }

    query_words = set(query.lower().split()) - ignored_words

    # If only a city name is entered, use the first result.
    if not query_words:
        return results[0]

    # Score results according to the actual searched name.
    scored_results = []

    for item in results:

        result_name = item.get("name", "").lower()

        matched_words = [
            word for word in query_words
            if word in result_name
        ]

        score = len(matched_words)

        scored_results.append((score, item))

    scored_results.sort(
        key=lambda x: x[0],
        reverse=True
    )

    best_score, best_result = scored_results[0]

    # Do not silently select an unrelated location.
    if best_score == 0:
        raise ValueError(
            f"Exact matching location not found for '{query}'. "
            "Please select the correct location from suggestions."
        )

    return best_result



# =========================================================
# ROUTE CALCULATION
# =========================================================

def get_route_details(pickup, drop):
    """
    Calculate route distance, duration and geometry.
    No turn-by-turn directions are generated.
    """

    try:

        # Resolve pickup
        if isinstance(pickup, dict):
            pickup_data = pickup
        else:
            pickup_data = geocode_location(
                normalize_location(pickup)
            )

        # Resolve drop
        if isinstance(drop, dict):
            drop_data = drop
        else:
            drop_data = geocode_location(
                normalize_location(drop)
            )

        pickup_lat = safe_float(pickup_data.get("lat"))
        pickup_lon = safe_float(pickup_data.get("lon"))

        drop_lat = safe_float(drop_data.get("lat"))
        drop_lon = safe_float(drop_data.get("lon"))

        if not is_valid_coordinates(pickup_lat, pickup_lon):
            raise ValueError("Invalid pickup coordinates.")

        if not is_valid_coordinates(drop_lat, drop_lon):
            raise ValueError("Invalid drop coordinates.")

        coordinates = (
            f"{pickup_lon},{pickup_lat};"
            f"{drop_lon},{drop_lat}"
        )

        response = requests.get(
            f"{OSRM_URL}/{coordinates}",
            params={
                "overview": "full",
                "geometries": "geojson",
                "steps": "false",
                "alternatives": "true"
            },
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        if data.get("code") != "Ok" or not data.get("routes"):

            return {
                "success": False,
                "message": (
                    "No drivable route could be found "
                    "between these locations."
                )
            }

        routes = data["routes"]

        primary = routes[0]

        alternatives = []

        for index, route in enumerate(routes[1:], start=2):

            alternatives.append({
                "route_number": index,
                "distance_km": round(
                    safe_float(route.get("distance")) / 1000,
                    2
                ),
                "duration_min": round(
                    safe_float(route.get("duration")) / 60,
                    1
                ),
                "geometry": route.get("geometry", {})
            })

        distance_km = (
            safe_float(primary.get("distance")) / 1000
        )

        duration_min = (
            safe_float(primary.get("duration")) / 60
        )

        return {
            "success": True,
            "message": "Route calculated successfully.",

            "pickup": pickup_data.get("name", ""),
            "drop": drop_data.get("name", ""),

            "pickup_location": pickup_data,
            "drop_location": drop_data,

            "pickup_coordinates": [
                pickup_lon,
                pickup_lat
            ],

            "drop_coordinates": [
                drop_lon,
                drop_lat
            ],

            "distance_km": round(distance_km, 2),
            "duration_min": round(duration_min, 1),

            "distance_text": f"{distance_km:.2f} km",
            "duration_text": f"{duration_min:.0f} min",

            "geometry": primary.get("geometry", {}),

            "alternatives": alternatives,

            "route_provider": "OpenStreetMap + OSRM",

            "traffic_data_available": False,

            "traffic_note": (
                "This is a route-based duration estimate, "
                "not verified live traffic."
            )
        }

    except ValueError as error:

        return {
            "success": False,
            "message": str(error)
        }

    except requests.Timeout:

        return {
            "success": False,
            "message": (
                "Routing service timed out. Please try again."
            )
        }

    except requests.RequestException as error:

        return {
            "success": False,
            "message": f"Routing service error: {error}"
        }

    except Exception as error:

        return {
            "success": False,
            "message": f"Unexpected error: {error}"
        }
