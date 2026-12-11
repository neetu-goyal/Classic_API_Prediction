
import re
import time
import requests

from functools import lru_cache
from threading import Lock


# ==============================================
# API CONFIGURATION
# ==============================================

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
PHOTON_URL = "https://photon.komoot.io/api/"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"

HEADERS = {
    "User-Agent": (
        "TrafficSense-AI/1.0 "
        "(Python Streamlit mobility project)"
    )
}

REQUEST_TIMEOUT = 30


# ==============================================
# GEOCODING RATE LIMIT
# ==============================================

_request_lock = Lock()
_last_geocode_request = 0.0


def _respect_geocoding_limit():

    global _last_geocode_request

    with _request_lock:

        elapsed = time.monotonic() - _last_geocode_request

        if elapsed < 1.1:
            time.sleep(1.1 - elapsed)

        _last_geocode_request = time.monotonic()


# ==============================================
# NORMALIZE LOCATION
# ==============================================

def normalize_location(location):

    if not isinstance(location, str):
        raise ValueError("Location must be text.")

    location = location.strip()

    location = re.sub(r"\s*,\s*", ", ", location)
    location = re.sub(r"\s+", " ", location)

    location = location.strip(" ,")

    if not location:
        raise ValueError("Please enter a valid location.")

    return location


# ==============================================
# JODHPUR-FIRST SEARCH QUERY GENERATOR
# ==============================================

def build_search_queries(location):

    location = normalize_location(location)

    lower = location.lower()

    queries = []

    # If Jodhpur is already specified,
    # preserve the original search first.
    if "jodhpur" in lower:

        queries.append(location)

    else:

        # Default local search context
        queries.append(
            f"{location}, Jodhpur, Rajasthan, India"
        )

        # Preserve original query as fallback
        queries.append(location)

    # Additional Rajasthan and India fallbacks
    if "india" not in lower:

        queries.append(
            f"{location}, Rajasthan, India"
        )

        queries.append(
            f"{location}, India"
        )

    # Landmark-specific variations
    if "mehrangarh" in lower:

        queries.extend([
            "Mehrangarh Fort, Jodhpur, Rajasthan, India",
            "Mehrangarh, Jodhpur, Rajasthan, India",
            "Mehrangarh Fort, Rajasthan, India"
        ])

    # Remove duplicate queries
    return list(dict.fromkeys(queries))


# ==============================================
# NOMINATIM SEARCH
# ==============================================

def search_nominatim(query):

    _respect_geocoding_limit()

    params = {
        "q": query,
        "format": "jsonv2",
        "limit": 5,
        "countrycodes": "in",
        "addressdetails": 1,
        "accept-language": "en",
        "dedupe": 1
    }

    response = requests.get(
        NOMINATIM_URL,
        params=params,
        headers=HEADERS,
        timeout=REQUEST_TIMEOUT
    )

    response.raise_for_status()

    results = response.json()

    if not isinstance(results, list):
        return []

    locations = []

    for item in results:

        try:

            locations.append({

                "latitude": float(item["lat"]),

                "longitude": float(item["lon"]),

                "display_name": item["display_name"],

                "provider": "OpenStreetMap Nominatim"

            })

        except (KeyError, TypeError, ValueError):
            continue

    return locations


# ==============================================
# PHOTON SEARCH - BACKUP
# ==============================================

def search_photon(query):

    params = {
        "q": query,
        "limit": 5,
        "lang": "en"
    }

    response = requests.get(
        PHOTON_URL,
        params=params,
        headers=HEADERS,
        timeout=REQUEST_TIMEOUT
    )

    response.raise_for_status()

    data = response.json()

    features = data.get("features", [])

    locations = []

    for feature in features:

        try:

            properties = feature.get("properties", {})

            geometry = feature.get("geometry", {})

            coordinates = geometry.get("coordinates", [])

            if len(coordinates) < 2:
                continue

            longitude = float(coordinates[0])

            latitude = float(coordinates[1])

            country = str(
                properties.get("country", "")
            ).lower()

            # Restrict results to India when country is provided
            if country and country not in ("india", "in"):
                continue

            address_parts = [

                properties.get("name"),

                properties.get("street"),

                properties.get("district"),

                properties.get("city"),

                properties.get("state"),

                properties.get("postcode"),

                properties.get("country")

            ]

            display_name = ", ".join(
                str(part)
                for part in address_parts
                if part
            )

            if not display_name:
                continue

            locations.append({

                "latitude": latitude,

                "longitude": longitude,

                "display_name": display_name,

                "provider": "OpenStreetMap Photon"

            })

        except (TypeError, ValueError):
            continue

    return locations


# ==============================================
# LOCATION SEARCH - INDIA / JODHPUR PRIORITY
# ==============================================

@lru_cache(maxsize=500)
def geocode_location(location):

    location = normalize_location(location)

    queries = build_search_queries(location)

    last_error = None

    # ==========================================
    # FIRST: NOMINATIM
    # ==========================================

    for query in queries:

        try:

            results = search_nominatim(query)

            if results:

                return results[0]

        except requests.RequestException as error:

            last_error = error

            continue

    # ==========================================
    # SECOND: PHOTON BACKUP
    # ==========================================

    for query in queries:

        try:

            results = search_photon(query)

            if results:

                return results[0]

        except requests.RequestException as error:

            last_error = error

            continue

    # ==========================================
    # FINAL ERROR
    # ==========================================

    if last_error:

        raise ValueError(
            "Location search services are unavailable. "
            f"Details: {last_error}"
        )

    raise ValueError(
        f"Location not found: {location}. "
        "Try entering a complete locality, landmark, "
        "road name or PIN code in Jodhpur."
    )


# ==============================================
# TURN-BY-TURN INSTRUCTION GENERATOR
# ==============================================

def create_turn_instruction(step):

    maneuver = step.get("maneuver", {})

    maneuver_type = maneuver.get("type", "")

    modifier = maneuver.get("modifier", "")

    road_name = step.get("name") or "unnamed road"

    # Arrival
    if maneuver_type == "arrive":

        return "You have arrived at your destination."

    # Starting point
    if maneuver_type == "depart":

        return f"Start towards {road_name}."

    # Roundabout
    if maneuver_type in ("roundabout", "rotary"):

        exit_number = maneuver.get("exit")

        if exit_number:

            return (
                f"Enter the roundabout and take "
                f"exit number {exit_number} onto {road_name}."
            )

        return (
            f"Enter the roundabout and continue towards {road_name}."
        )

    # Turn instructions
    instruction_map = {

        "turn": {

            "left": "Turn left",

            "right": "Turn right",

            "slight left": "Turn slightly left",

            "slight right": "Turn slightly right",

            "sharp left": "Turn sharply left",

            "sharp right": "Turn sharply right",

            "uturn": "Make a U-turn"

        },

        "continue": {

            "straight": "Continue straight",

            "left": "Continue to the left",

            "right": "Continue to the right"

        },

        "new name": {

            "straight": "Continue straight",

            "left": "Continue to the left",

            "right": "Continue to the right"

        },

        "fork": {

            "left": "Keep left at the fork",

            "right": "Keep right at the fork",

            "slight left": "Keep slightly left at the fork",

            "slight right": "Keep slightly right at the fork"

        },

        "merge": {

            "left": "Merge left",

            "right": "Merge right",

            "straight": "Merge ahead"

        },

        "on ramp": {

            "left": "Take the left ramp",

            "right": "Take the right ramp",

            "straight": "Take the ramp ahead"

        },

        "off ramp": {

            "left": "Take the left exit ramp",

            "right": "Take the right exit ramp",

            "straight": "Take the exit ramp ahead"

        },

        "end of road": {

            "left": "At the end of the road, turn left",

            "right": "At the end of the road, turn right"

        }

    }

    action = instruction_map.get(
        maneuver_type, {}
    ).get(
        modifier
    )

    # Fallback instructions
    if not action:

        fallback_map = {

            "continue": "Continue",

            "new name": "Continue",

            "turn": "Turn",

            "fork": "Follow the fork",

            "merge": "Merge",

            "on ramp": "Take the ramp",

            "off ramp": "Take the exit ramp",

            "end of road": "Continue at the end of the road"

        }

        action = fallback_map.get(
            maneuver_type,
            "Continue"
        )

    return f"{action} onto {road_name}."


# ==============================================
# EXTRACT TURN-BY-TURN DIRECTIONS
# ==============================================

def extract_route_directions(route):

    directions = []

    legs = route.get("legs", [])

    for leg_index, leg in enumerate(legs):

        steps = leg.get("steps", [])

        for step in steps:

            maneuver = step.get("maneuver", {})

            instruction = create_turn_instruction(step)

            step_distance = round(
                float(step.get("distance", 0)) / 1000,
                2
            )

            step_duration = round(
                float(step.get("duration", 0)) / 60,
                2
            )

            maneuver_location = maneuver.get(
                "location",
                []
            )

            directions.append({

                "step_number": len(directions) + 1,

                "leg_number": leg_index + 1,

                "instruction": instruction,

                "road_name": (
                    step.get("name") or "Unnamed road"
                ),

                "distance_km": step_distance,

                "duration_min": step_duration,

                "maneuver_type": maneuver.get("type"),

                "modifier": maneuver.get("modifier"),

                "bearing_before": maneuver.get(
                    "bearing_before"
                ),

                "bearing_after": maneuver.get(
                    "bearing_after"
                ),

                "exit": maneuver.get("exit"),

                # OSRM format: [longitude, latitude]
                "location": maneuver_location,

                # Geometry for individual navigation step
                "geometry": step.get("geometry", {}),

                "intersections": step.get(
                    "intersections",
                    []
                )

            })

    return directions


# ==============================================
# COMPLETE ROUTE CALCULATION - OSRM
# ==============================================

def get_route_details(pickup, drop):

    # ==========================================
    # VALIDATE INPUT
    # ==========================================

    pickup = normalize_location(pickup)

    drop = normalize_location(drop)

    if pickup.lower() == drop.lower():

        raise ValueError(
            "Pickup and drop locations cannot be the same."
        )

    # ==========================================
    # GEOCODE PICKUP
    # ==========================================

    pickup_location = geocode_location(pickup)

    # ==========================================
    # GEOCODE DROP
    # ==========================================

    drop_location = geocode_location(drop)

    pickup_lat = pickup_location["latitude"]

    pickup_lon = pickup_location["longitude"]

    drop_lat = drop_location["latitude"]

    drop_lon = drop_location["longitude"]

    # ==========================================
    # OSRM COORDINATES
    # LONGITUDE, LATITUDE
    # ==========================================

    coordinates = (
        f"{pickup_lon},{pickup_lat};"
        f"{drop_lon},{drop_lat}"
    )

    # ==========================================
    # REQUEST COMPLETE DRIVING ROUTE
    # ==========================================

    try:

        response = requests.get(

            f"{OSRM_URL}/{coordinates}",

            params={

                "overview": "full",

                "geometries": "geojson",

                # Enable turn-by-turn navigation
                "steps": "true",

                "alternatives": "false",

                "annotations": "true"

            },

            headers=HEADERS,

            timeout=REQUEST_TIMEOUT

        )

        response.raise_for_status()

        data = response.json()

    except requests.RequestException as error:

        raise ValueError(
            f"Routing service unavailable: {error}"
        )

    except ValueError as error:

        raise ValueError(
            f"Invalid routing service response: {error}"
        )

    # ==========================================
    # VALIDATE ROUTE RESPONSE
    # ==========================================

    if not isinstance(data, dict):

        raise ValueError(
            "Invalid routing service response."
        )

    if data.get("code") != "Ok":

        raise ValueError(
            "No driving route found. "
            f"{data.get('message', '')}"
        )

    routes = data.get("routes", [])

    if not routes:

        raise ValueError(
            "No driving route available."
        )

    route = routes[0]

    # ==========================================
    # TOTAL DISTANCE AND DURATION
    # ==========================================

    distance_km = round(
        float(route.get("distance", 0)) / 1000,
        2
    )

    travel_time_min = round(
        float(route.get("duration", 0)) / 60,
        2
    )

    # ==========================================
    # COMPLETE ROUTE GEOMETRY
    # ==========================================

    geometry = route.get("geometry", {})

    # ==========================================
    # TURN-BY-TURN DIRECTIONS
    # ==========================================

    directions = extract_route_directions(route)

    # ==========================================
    # ROUTE LEG INFORMATION
    # ==========================================

    route_legs = []

    for index, leg in enumerate(route.get("legs", [])):

        route_legs.append({

            "leg_number": index + 1,

            "distance_km": round(
                float(leg.get("distance", 0)) / 1000,
                2
            ),

            "duration_min": round(
                float(leg.get("duration", 0)) / 60,
                2
            ),

            "summary": leg.get("summary", ""),

            "step_count": len(
                leg.get("steps", [])
            )

        })

    # ==========================================
    # FINAL ROUTE RESPONSE
    # ==========================================

    return {

        "pickup": pickup_location["display_name"],

        "drop": drop_location["display_name"],

        "pickup_coordinates": {

            "latitude": pickup_lat,

            "longitude": pickup_lon

        },

        "drop_coordinates": {

            "latitude": drop_lat,

            "longitude": drop_lon

        },

        "distance_km": distance_km,

        "travel_time_min": travel_time_min,

        # Full route for map display
        "geometry": geometry,

        # Turn-by-turn navigation
        "directions": directions,

        "total_steps": len(directions),

        # Route legs
        "legs": route_legs,

        # Traffic
        "traffic_delay_min": None,

        "traffic_level": "Not available",

        # Geocoding provider
        "geocoding_provider": {

            "pickup": pickup_location.get("provider"),

            "drop": drop_location.get("provider")

        },

        "routing_provider": "OSRM",

        "provider": "OpenStreetMap + OSRM",

        # Service limitations
        "note": (
            "Route distance and duration are estimates. "
            "Turn-by-turn directions are generated from "
            "OpenStreetMap road data through OSRM. "
            "Verified live traffic data is not available."
        )

    }
