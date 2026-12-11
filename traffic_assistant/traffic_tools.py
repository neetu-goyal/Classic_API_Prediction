
from typing import Optional

from langchain_core.tools import tool


@tool
def get_traffic_information(topic: str) -> str:
    """
    Get information about traffic prediction, traffic analytics,
    vehicle counts, traffic patterns and congestion.

    Args:
        topic: The traffic information the user wants to understand.
    """

    return (
        f"Traffic information requested: {topic}\n"
        "The traffic data integration is not connected yet. "
        "Do not assume or invent traffic values. "
        "Please use the existing dashboard for verified results."
    )


@tool
def get_route_information(
    pickup: str,
    destination: str
) -> str:
    """
    Get route information between a pickup and destination.

    Args:
        pickup: Starting location.
        destination: Destination location.
    """

    return (
        f"Route requested: {pickup} to {destination}\n"
        "The route service integration is pending. "
        "No distance or travel time has been calculated yet."
    )


@tool
def estimate_ride_fare(
    vehicle: str,
    distance_km: float,
    duration_minutes: float
) -> str:
    """
    Estimate ride fare using the project's configured vehicle rates.

    Args:
        vehicle: Bike, Auto, Mini Car, Sedan or SUV.
        distance_km: Route distance in kilometers.
        duration_minutes: Estimated journey duration in minutes.
    """

    rates = {
        "bike": {"base": 30, "per_km": 12, "per_min": 0.5},
        "auto": {"base": 40, "per_km": 16, "per_min": 0.7},
        "mini car": {"base": 60, "per_km": 19, "per_min": 0.8},
        "sedan": {"base": 80, "per_km": 23, "per_min": 1},
        "suv": {"base": 120, "per_km": 30, "per_min": 1.2},
    }

    vehicle_key = vehicle.strip().lower()

    if vehicle_key not in rates:
        return "Unsupported vehicle. Choose Bike, Auto, Mini Car, Sedan or SUV."

    if distance_km < 0 or duration_minutes < 0:
        return "Distance and duration cannot be negative."

    rate = rates[vehicle_key]

    fare = (
        rate["base"]
        + distance_km * rate["per_km"]
        + duration_minutes * rate["per_min"]
    )

    return (
        f"Vehicle: {vehicle.title()}\n"
        f"Distance: {distance_km:.2f} km\n"
        f"Duration: {duration_minutes:.1f} minutes\n"
        f"Estimated fare: ₹{fare:.2f}\n"
        "This is a project estimate, not a confirmed booking price."
    )


@tool
def explain_traffic_concept(question: str) -> str:
    """
    Explain traffic prediction and machine learning concepts.

    Args:
        question: The concept or question to explain.
    """

    return (
        f"Explain this traffic or machine learning concept "
        f"in simple language: {question}"
    )


TRAFFIC_TOOLS = [
    get_traffic_information,
    get_route_information,
    estimate_ride_fare,
    explain_traffic_concept,
]
