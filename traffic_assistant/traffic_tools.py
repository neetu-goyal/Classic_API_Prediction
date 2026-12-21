
import math
from langchain_core.tools import tool

from app.services.prediction_service import predict_traffic
from app.services.booking_service import calculate_fare
from app.services.booking_storage import get_booking_history


# ==============================================
# 1. ACTUAL HISTORICAL TRAFFIC PREDICTION TOOL
# ==============================================

@tool
def get_traffic_information(
    junction: int,
    target_datetime: str
) -> str:
    """
    Get actual historical ML-based traffic prediction.

    Args:
        junction: Junction number from 1 to 4.
        target_datetime: Date and time in YYYY-MM-DD HH:MM:SS format.
    """

    try:
        if junction not in [1, 2, 3, 4]:
            return "Please select a valid junction between 1 and 4."

        result = predict_traffic(
            junction=junction,
            target_datetime=target_datetime
        )

        return (
            "Historical Traffic Prediction\n\n"
            f"Junction: {result['junction']}\n"
            f"Predicted Vehicles: {result['predicted_vehicles']}\n"
            f"Rolling Mean: {result['rolling_mean']}\n"
            f"Traffic Level: {result['traffic_level']}\n"
            f"Recommendation: {result['traffic_recommendation']}\n"
            f"Data Type: {result['data_type']}\n"
            f"Last Training Data: {result['last_training_data']}\n\n"
            "Note: This is a historical-data-based ML estimate, "
            "not live traffic information."
        )

    except Exception as error:
        return f"Traffic prediction failed: {str(error)}"


# ==============================================
# 2. ROUTE INFORMATION TOOL
# ==============================================

@tool
def get_route_information(
    pickup: str,
    destination: str
) -> str:
    """
    Get route information between pickup and destination.

    Args:
        pickup: Starting location.
        destination: Destination location.
    """

    if not pickup.strip() or not destination.strip():
        return "Please provide valid pickup and destination locations."

    return (
        f"Route requested: {pickup} to {destination}\n"
        "Route service integration is pending.\n"
        "Distance and duration have not been calculated."
    )


# ==============================================
# 3. ACTUAL BACKEND FARE ESTIMATION TOOL
# ==============================================

@tool
def estimate_ride_fare(
    vehicle: str,
    distance_km: float,
    duration_minutes: float
) -> str:
    """
    Estimate ride fare using the project's booking service.

    Args:
        vehicle: Bike, Auto, Mini Car, Sedan or SUV.
        distance_km: Route distance in kilometers.
        duration_minutes: Estimated journey duration in minutes.
    """

    try:
        allowed_vehicles = [
            "Bike", "Auto", "Mini Car", "Sedan", "SUV"
        ]

        matched_vehicle = next(
            (
                item for item in allowed_vehicles
                if item.lower() == vehicle.strip().lower()
            ),
            None
        )

        if matched_vehicle is None:
            return (
                "Unsupported vehicle. Choose Bike, Auto, "
                "Mini Car, Sedan or SUV."
            )

        if not math.isfinite(distance_km):
            return "Distance must be a valid number."

        if not math.isfinite(duration_minutes):
            return "Duration must be a valid number."

        if distance_km <= 0 or duration_minutes < 0:
            return "Distance must be positive and duration cannot be negative."

        result = calculate_fare(
            vehicle=matched_vehicle,
            distance=distance_km,
            duration=duration_minutes
        )

        return (
            "Ride Fare Estimate\n\n"
            f"Vehicle: {matched_vehicle}\n"
            f"Distance: {distance_km:.2f} km\n"
            f"Duration: {duration_minutes:.1f} minutes\n"
            f"Base Fare: ₹{result['base_fare']:.2f}\n"
            f"Distance Charge: ₹{result['distance_charge']:.2f}\n"
            f"Time Charge: ₹{result['time_charge']:.2f}\n"
            f"Total Estimated Fare: ₹{result['total_fare']:.2f}\n\n"
            "Note: This is a project estimate, not a confirmed booking price."
        )

    except Exception as error:
        return f"Fare calculation failed: {str(error)}"


# ==============================================
# 4. BOOKING HISTORY TOOL
# ==============================================

@tool
def get_booking_information() -> str:
    """
    Retrieve actual saved booking history and booking statistics.
    """

    try:
        bookings = get_booking_history()

        if not bookings:
            return "No booking records found."

        total = len(bookings)

        confirmed = sum(
            1 for booking in bookings
            if booking.get("booking_status") == "Confirmed"
        )

        cancelled = sum(
            1 for booking in bookings
            if booking.get("booking_status") == "Cancelled"
        )

        completed = sum(
            1 for booking in bookings
            if booking.get("booking_status") == "Completed"
        )

        recent = bookings[-5:][::-1]

        response = (
            "Booking History Summary\n\n"
            f"Total Bookings: {total}\n"
            f"Confirmed: {confirmed}\n"
            f"Cancelled: {cancelled}\n"
            f"Completed: {completed}\n\n"
            "Recent Bookings:\n"
        )

        for booking in recent:

            response += (
                f"\nBooking ID: {booking.get('booking_id', 'Unknown')}\n"
                f"Pickup: {booking.get('pickup', 'Unknown')}\n"
                f"Drop: {booking.get('drop', 'Unknown')}\n"
                f"Vehicle: {booking.get('vehicle', 'Unknown')}\n"
                f"Status: {booking.get('booking_status', 'Unknown')}\n"
            )

        return response

    except Exception as error:
        return f"Booking history retrieval failed: {str(error)}"


# ==============================================
# 5. TRAFFIC CONCEPT EXPLANATION TOOL
# ==============================================

@tool
def explain_traffic_concept(question: str) -> str:
    """
    Explain traffic prediction and machine learning concepts.

    Args:
        question: The concept or question to explain.
    """

    return (
        "Explain the following traffic or machine learning concept "
        "in simple language:\n"
        f"{question}"
    )


# ==============================================
# REGISTER ALL TRAFFIC TOOLS
# ==============================================

TRAFFIC_TOOLS = [
    get_traffic_information,
    get_route_information,
    estimate_ride_fare,
    get_booking_information,
    explain_traffic_concept,
]
