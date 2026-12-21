
import os
import re
import sys
from pathlib import Path

import time

import streamlit as st
from dotenv import load_dotenv

from google import genai
from google.genai import types

# =====================================================
# 1. PROJECT ROOT CONFIGURATION
# =====================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# =====================================================
# 2. ENVIRONMENT CONFIGURATION
# =====================================================

ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(ENV_FILE, override=True)

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash"
).strip()

# =====================================================
# 3. TRAFFIC TOOLS IMPORT
# =====================================================

from traffic_assistant.traffic_tools import TRAFFIC_TOOLS

# Existing TrafficSense backend services (shared with the main dashboard)
from app.services.booking_service import (
    calculate_fare as backend_calculate_fare,
    create_booking,
    estimate_driver_arrival,
)

from app.services.booking_storage import (
    save_booking,
    get_booking_history,
    cancel_booking,
)


from app.routers.route_service import get_route_details

# =====================================================
# 4. STREAMLIT PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="TrafficSense AI Assistant",
    page_icon="🚦",
    layout="centered",
)

# =====================================================
# GEMINI CLIENT INITIALIZATION
# =====================================================

client = None
GEMINI_CLIENT_READY = False

try:

    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if api_key:

        client = genai.Client(api_key=api_key)

        GEMINI_CLIENT_READY = True

        print("Gemini client initialized successfully.")

    else:

        print("GEMINI_API_KEY not found in .env file.")

except Exception as error:

    print("Gemini initialization failed:", repr(error))

    client = None
    GEMINI_CLIENT_READY = False



# =========================================================
# 4. PROJECT DATA
# =========================================================

FARE_RATES = {
    "bike": {"base": 30, "per_km": 12, "per_min": 0.50},
    "auto": {"base": 40, "per_km": 16, "per_min": 0.70},
    "mini car": {"base": 60, "per_km": 19, "per_min": 0.80},
    "sedan": {"base": 80, "per_km": 23, "per_min": 1.00},
    "suv": {"base": 120, "per_km": 30, "per_min": 1.20},
}

RAJASTHAN_CITIES = [
    "jodhpur",
    "jaipur",
    "udaipur",
    "kota",
    "ajmer",
    "bikaner",
    "alwar",
    "bharatpur",
    "barmer",
    "pali",
]

RAJASTHAN_PLACES = {
    "paota": "Paota, Jodhpur",
    "aiims jodhpur": "AIIMS Jodhpur",
    "aiims": "AIIMS Jodhpur",
    "mandore": "Mandore, Jodhpur",
    "sardarpura": "Sardarpura, Jodhpur",
    "ratanada": "Ratanada, Jodhpur",
    "jodhpur railway station": "Railway Station, Jodhpur",
    "railway station": "Railway Station, Jodhpur",
    "jodhpur bus stand": "Bus Stand, Jodhpur",
    "bus stand": "Bus Stand, Jodhpur",
    "ghantaghar": "Ghantaghar, Jodhpur",
    "clock tower": "Ghantaghar, Jodhpur",
    "high court": "High Court, Jodhpur",
    "mbm university": "MBM University, Jodhpur",
    "mbm": "MBM University, Jodhpur",
    "sangariya": "Sangariya, Jodhpur",
    "pal road": "Pal Road, Jodhpur",
    "shastri nagar": "Shastri Nagar, Jodhpur",
    "chopasni": "Chopasni, Jodhpur",
    "basni": "Basni, Jodhpur",
    "soorsagar": "Soorsagar, Jodhpur",
    "jhalamand": "Jhalamand, Jodhpur",
}


# =========================================================
# 5. SESSION STATE
# =========================================================

def initialize_session():

    defaults = {
        "messages": [],
        "driver_location": "",
        "ride_request": None,
        "gemini_status": "Not tested",
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


initialize_session()


# =========================================================
# 6. LOCATION DETECTION
# =========================================================

def identify_rajasthan_location(message):

    q = message.lower().strip()

    # Check longer place names before shorter names.
    places = sorted(
        RAJASTHAN_PLACES.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    )

    for place, full_name in places:

        pattern = r"\b" + re.escape(place) + r"\b"

        if re.search(pattern, q):
            return full_name

    # A city name alone is not treated as a specific pickup point.
    if q in RAJASTHAN_CITIES:
        return None

    for city in sorted(RAJASTHAN_CITIES, key=len, reverse=True):

        if re.search(r"\b" + re.escape(city) + r"\b", q):
            return city.title()

    return None


# =========================================================
# 7. FARE CALCULATION
# =========================================================

def calculate_fare(vehicle, distance_km, duration_min=0):

    vehicle = vehicle.lower().strip()

    if vehicle not in FARE_RATES:
        return None

    if distance_km <= 0 or duration_min < 0:
        return None

    rate = FARE_RATES[vehicle]

    fare = (
        rate["base"]
        + distance_km * rate["per_km"]
        + duration_min * rate["per_min"]
    )

    return round(fare, 2)


def fare_rates_response():

    return (
        "## 💰 TrafficSense Demo Fare Rates\n\n"
        "| Vehicle | Base Fare | Per KM | Per Minute |\n"
        "|---|---:|---:|---:|\n"
        "| Bike | ₹30 | ₹12 | ₹0.50 |\n"
        "| Auto | ₹40 | ₹16 | ₹0.70 |\n"
        "| Mini Car | ₹60 | ₹19 | ₹0.80 |\n"
        "| Sedan | ₹80 | ₹23 | ₹1.00 |\n"
        "| SUV | ₹120 | ₹30 | ₹1.20 |\n\n"
        "These are configured project demo rates, not official "
        "operator prices. The estimate does not include a live route."
    )


# =========================================================
# 8. NORMAL CONVERSATION
# =========================================================

def handle_conversation(question):

    q = question.lower().strip()

    if q in [
        "hi", "hello", "hey", "hii",
        "good morning", "good afternoon",
        "good evening", "namaste",
    ]:

        return (
            "Hello! 👋 Welcome to TrafficSense AI.\n\n"
            "I can help you with:\n"
            "- 🚦 Traffic prediction information\n"
            "- 🛺 Ride assistance\n"
            "- 📍 Pickup and destination locations\n"
            "- 💰 Fare information\n"
            "- 🤖 AI and technical project questions\n\n"
            "How can I help you today?"
        )

    if any(word in q for word in ["thank you", "thanks", "thanku"]):
        return "You're welcome! 😊 Have a safe journey."

    if q in ["bye", "goodbye", "exit"]:
        return "Goodbye! 👋 Have a safe journey."

    if q in ["help", "what can you do", "menu"]:

        return (
            "## 🤖 TrafficSense AI Assistant\n\n"
            "I can help you with:\n\n"
            "1. Traffic prediction information\n"
            "2. Ride assistance\n"
            "3. Pickup and destination support\n"
            "4. Project demo fare rates\n"
            "5. Python, AI and Machine Learning questions\n\n"
            "Try asking: **I want to book a ride.**"
        )

    return None


# =========================================================
# 9. BOOKING HISTORY
# =========================================================

def handle_booking_history(question):
    """Display bookings saved by the shared TrafficSense JSON storage."""
    q = question.lower().strip()
    history_phrases = [
        "show booking history",
        "booking history",
        "show my bookings",
        "my bookings",
        "past bookings",
        "previous rides",
        "ride history",
    ]

    if not any(phrase in q for phrase in history_phrases):
        return None

    try:
        bookings = get_booking_history()
    except Exception as error:
        print("BOOKING HISTORY ERROR:", repr(error))
        return "I couldn't load booking history from the shared booking storage. Please check the terminal."

    if not bookings:
        return (
            "## 📋 Booking History\n\n"
            "There are currently no saved bookings.\n\n"
            "You can create a demo booking by saying **I want to book a ride**."
        )

    lines = ["## 📋 Your Booking History", ""]
    for index, booking in enumerate(reversed(bookings), start=1):
        fare_value = booking.get("fare", "Not available")
        if isinstance(fare_value, dict):
            fare_value = fare_value.get("total_fare", "Not available")
        fare_text = (
            f"₹{float(fare_value):.2f}"
            if isinstance(fare_value, (int, float))
            else str(fare_value)
        )
        lines.extend([
            f"### {index}. Booking {booking.get('booking_id', 'N/A')}",
            f"- **Status:** {booking.get('booking_status', 'Unknown')}",
            f"- **Vehicle:** {booking.get('vehicle', 'N/A')}",
            f"- **Pickup:** {booking.get('pickup', 'N/A')}",
            f"- **Destination:** {booking.get('drop', 'N/A')}",
            f"- **Fare:** {fare_text}",
            f"- **Payment:** {booking.get('payment_method', 'N/A')} ({booking.get('payment_status', 'N/A')})",
            f"- **Created:** {booking.get('created_at', 'N/A')}",
            "",
        ])

    return "\n".join(lines)


# =========================================================
# 10. CANCEL SAVED BOOKING
# =========================================================

def handle_saved_booking_cancellation(question):
    q = question.lower().strip()
    if not any(term in q for term in ["cancel booking", "cancel my booking", "cancel ride"]):
        return None

    match = re.search(
        r"(?:booking|ride)\s*(?:id)?\s*[:#-]?\s*([A-Z0-9]{6,12})\b",
        question,
        flags=re.IGNORECASE,
    )
    if not match:
        return "Please provide the Booking ID to cancel. Example: **Cancel booking A1B2C3D4**."

    booking_id = match.group(1).upper()
    try:
        cancelled = cancel_booking(booking_id)
    except Exception as error:
        print("BOOKING CANCELLATION ERROR:", repr(error))
        return "I couldn't update the booking. Please check the terminal."

    if cancelled:
        return f"✅ Demo booking **{booking_id}** has been cancelled in the shared booking history."
    return f"I couldn't cancel booking **{booking_id}**. Check that the ID exists and its status is Confirmed."


# =========================================================
# 11. RIDE ASSISTANCE
# =========================================================

def handle_ride_request(question):

    q = question.lower().strip()
    ride = st.session_state.ride_request

    vehicle_options = {
        "mini car": "mini car",
        "motorcycle": "bike",
        "bike": "bike",
        "auto": "auto",
        "sedan": "sedan",
        "suv": "suv",
    }

    
    # CANCEL RIDE CONVERSATION

    cancel_words = [
        "cancel",
        "cancel ride",
        "cancel booking",
        "stop booking",
    ]

    if any(word in q for word in cancel_words):

        if ride:
            st.session_state.ride_request = None
            return "Your ride request conversation has been cancelled. 👍"

    
    # SELECT VEHICLE

    if ride and ride.get("step") == "vehicle":

        selected_vehicle = None

        for option, vehicle in vehicle_options.items():

            if re.search(r"\b" + re.escape(option) + r"\b", q):
                selected_vehicle = vehicle
                break

        if not selected_vehicle:

            return (
                "Please select one vehicle:\n\n"
                "- 🏍️ Bike\n"
                "- 🛺 Auto\n"
                "- 🚗 Mini Car\n"
                "- 🚘 Sedan\n"
                "- 🚙 SUV"
            )

        ride["vehicle"] = selected_vehicle

        saved_pickup = st.session_state.driver_location.strip()

        if saved_pickup:
            ride["pickup"] = saved_pickup
            ride["step"] = "destination"

            return (
                f"✅ Vehicle selected: **{selected_vehicle.title()}**\n\n"
                f"📍 Saved pickup: **{saved_pickup}**\n\n"
                "Where would you like to go?"
            )

        ride["step"] = "pickup"

        return (
            f"✅ Vehicle selected: **{selected_vehicle.title()}**\n\n"
            "Please enter your pickup location.\n\n"
            "Example: Paota, Jodhpur"
        )

    
    # ENTER PICKUP LOCATION

    if ride and ride.get("step") == "pickup":

        pickup = identify_rajasthan_location(question)

        if not pickup:

            return (
                "I couldn't identify that pickup location.\n\n"
                "Please enter a supported location, for example:\n"
                "- Paota, Jodhpur\n"
                "- AIIMS Jodhpur\n"
                "- Sardarpura, Jodhpur\n"
                "- Ratanada, Jodhpur"
            )

        ride["pickup"] = pickup
        ride["step"] = "destination"

        return (
            f"✅ Pickup location saved: **{pickup}**\n\n"
            "Now enter your destination."
        )


    # ENTER DESTINATION
    
    if ride and ride.get("step") == "destination":

        destination = identify_rajasthan_location(question)

        if not destination:

            return (
                "Please enter a supported destination.\n\n"
                "For example: AIIMS Jodhpur, Paota or Sardarpura."
            )

        ride["destination"] = destination

        vehicle = ride.get("vehicle", "Not selected")
        pickup = ride.get("pickup", "Not provided")

        # Calculate a route using the project's existing OSM + OSRM service.
        route = get_route_details(pickup, destination)

        if not route or not route.get("success"):
            message = (route or {}).get("message", "Route calculation failed.")
            return (
                "I couldn't calculate a route, so no booking was saved.\n\n"
                f"**Reason:** {message}\n\n"
                "Please check the pickup and destination and try again."
            )

        vehicle_name = vehicle.title()
        distance_km = float(route.get("distance_km", 0))
        duration_min = float(route.get("duration_min", 0))

        try:
            fare_details = backend_calculate_fare(
                vehicle_name,
                distance_km,
                duration_min,
            )
            driver_eta = estimate_driver_arrival(vehicle_name)

            # Fare is stored as a numeric total so existing dashboard revenue
            # analytics can continue summing the `fare` field.
            booking = create_booking(
                pickup=pickup,
                drop=destination,
                vehicle=vehicle_name,
                fare=fare_details["total_fare"],
                payment_method="Cash",
            )
            booking["route_distance_km"] = distance_km
            booking["route_duration_min"] = duration_min
            booking["fare_breakdown"] = fare_details
            booking["estimated_driver_arrival_min"] = driver_eta
            booking["route_provider"] = route.get("route_provider", "OpenStreetMap + OSRM")
            save_booking(booking)

        except Exception as error:
            print("RIDE BOOKING ERROR:", repr(error))
            return (
                "The route was calculated, but I couldn't save the booking.\n\n"
                "Please check the terminal and booking storage permissions."
            )

        answer = (
            "## 🛺 Demo Booking Created Successfully\n\n"
            f"**Booking ID:** `{booking['booking_id']}`\n\n"
            f"**Vehicle:** {vehicle_name}\n\n"
            f"**Pickup:** {pickup}\n\n"
            f"**Destination:** {destination}\n\n"
            f"**Route distance:** {distance_km:.2f} km\n\n"
            f"**Estimated route duration:** {duration_min:.1f} minutes\n\n"
            f"**Base fare:** ₹{fare_details['base_fare']:.2f}\n\n"
            f"**Distance charge:** ₹{fare_details['distance_charge']:.2f}\n\n"
            f"**Time charge:** ₹{fare_details['time_charge']:.2f}\n\n"
            f"**Estimated fare:** ₹{fare_details['total_fare']:.2f}\n\n"
            f"**Demo driver arrival estimate:** {driver_eta} minutes\n\n"
            "**Status:** Saved to booking history\n\n"
            "This is a locally saved demo booking. No real driver is assigned, "
            "payment is not processed, and the route duration is not live-traffic data.\n\n"
            "Type **Show booking history** to view saved rides."
        )

        st.session_state.ride_request = None
        return answer

    
    # START A NEW RIDE REQUEST

    booking_words = [
        "book a ride",
        "book ride",
        "book a cab",
        "book cab",
        "book a bike",
        "book auto",
        "need a ride",
        "want a ride",
        "request a ride",
        "ride booking",
        "book my ride",
        "i want to go",
    ]

    is_booking = any(word in q for word in booking_words)

    if not is_booking:
        return None

    selected_vehicle = None

    for option, vehicle in vehicle_options.items():

        if re.search(r"\b" + re.escape(option) + r"\b", q):
            selected_vehicle = vehicle
            break

    pickup = identify_rajasthan_location(question)

    st.session_state.ride_request = {
        "vehicle": selected_vehicle,
        "pickup": pickup,
        "destination": None,
        "step": None,
    }

    ride = st.session_state.ride_request

    if not selected_vehicle:

        ride["step"] = "vehicle"

        return (
            "🛺 Sure! Let's arrange your ride.\n\n"
            "Which vehicle would you like?\n\n"
            "- 🏍️ Bike\n"
            "- 🛺 Auto\n"
            "- 🚗 Mini Car\n"
            "- 🚘 Sedan\n"
            "- 🚙 SUV"
        )

    if not pickup:

        saved_pickup = st.session_state.driver_location.strip()

        if saved_pickup:
            ride["pickup"] = saved_pickup
            ride["step"] = "destination"

            return (
                f"✅ Vehicle: **{selected_vehicle.title()}**\n\n"
                f"📍 Saved pickup: **{saved_pickup}**\n\n"
                "Where would you like to go?"
            )

        ride["step"] = "pickup"

        return (
            f"✅ Vehicle: **{selected_vehicle.title()}**\n\n"
            "Please enter your pickup location."
        )

    ride["step"] = "destination"

    return (
        f"✅ Vehicle: **{selected_vehicle.title()}**\n\n"
        f"📍 Pickup: **{pickup}**\n\n"
        "Please enter your destination."
    )


# =========================================================
# 10. TRAFFIC INFORMATION
# =========================================================

def handle_traffic_prediction(question):

    q = question.lower().strip()

    traffic_words = [
        "traffic prediction",
        "predict traffic",
        "traffic forecast",
        "junction traffic",
        "vehicle count prediction",
        "traffic congestion",
    ]

    if any(word in q for word in traffic_words):

        return (
            "## 🚦 Traffic Prediction\n\n"
            "TrafficSense uses historical traffic data for its "
            "traffic prediction workflow.\n\n"
            "The current project model is based on historical "
            "observations from four junctions.\n\n"
            "⚠️ This is not a live traffic feed. Current road "
            "conditions cannot be confirmed without a connected "
            "live traffic data source."
        )

    if "live traffic" in q or "traffic right now" in q:

        return (
            "I don't currently have a connected live traffic feed. "
            "I can explain historical traffic predictions, but I "
            "cannot confirm current road congestion."
        )

    if "historical traffic" in q:

        return (
            "Historical traffic data contains previously recorded "
            "vehicle counts over different dates and times. "
            "TrafficSense uses these observations to identify "
            "patterns and train its prediction model."
        )

    if "vehicle count" in q:

        return (
            "Vehicle count means the number of vehicles recorded "
            "at a particular location during a specific time period. "
            "It helps us understand traffic volume and congestion."
        )

    if "congestion" in q or "stuck in traffic" in q:

        return (
            "🚦 Traffic congestion occurs when the number of vehicles "
            "on a road becomes high compared with its capacity.\n\n"
            "Common reasons include high vehicle volume, road work, "
            "accidents and peak-hour travel.\n\n"
            "For current road conditions, use a verified live "
            "navigation service."
        )

    return None


# =========================================================
# 11. OFFLINE RESPONSE ENGINE
# =========================================================

def offline_response(question):

    q = question.lower().strip()

    # Saved location
    if any(term in q for term in [
        "my location", "my pickup", "saved location"
    ]):

        saved = st.session_state.driver_location

        if saved:
            return f"📍 Your saved pickup location is **{saved}**."

        return (
            "You have not saved a pickup location yet. "
            "Enter one in the sidebar and click Save Location."
        )

    # Location questions
    if "where is" in q or "location of" in q:

        location = identify_rajasthan_location(question)

        if location:
            return (
                f"You mentioned **{location}**. "
                "This location is included in the current "
                "TrafficSense supported-location list."
            )

        return (
            "I can recognize supported locations such as Paota, "
            "AIIMS Jodhpur, Sardarpura, Ratanada and Mandore. "
            "Please enter a specific area."
        )

    # Fare information
    if any(term in q for term in [
        "fare rate", "vehicle rates", "show fare"
    ]):
        return fare_rates_response()

    if "how do you calculate" in q and "fare" in q:

        return (
            "## 💰 Fare Calculation Formula\n\n"
            "Fare = Base Fare + (Distance × Per KM Rate) "
            "+ (Duration × Per Minute Rate)\n\n"
            "For example, Bike uses ₹30 base fare, ₹12 per KM "
            "and ₹0.50 per minute."
        )

    distance_match = re.search(r"(\d+(?:\.\d+)?)\s*km", q)

    if distance_match and "bike" in q and "fare" in q:

        distance = float(distance_match.group(1))

        if distance <= 0:
            return "Please provide a distance greater than zero."

        fare = calculate_fare("bike", distance)

        return (
            f"🏍️ Bike Fare Estimate for {distance:g} KM\n\n"
            f"Base fare: ₹30\n"
            f"Distance charge: ₹{distance * 12:.2f}\n"
            "Duration charge: Not included\n\n"
            f"**Estimated fare: ₹{fare:.2f}**\n\n"
            "This is a project demo estimate, not an official fare."
        )

    if "bike fare" in q:

        return (
            "🏍️ Bike Demo Fare:\n\n"
            "- Base fare: ₹30\n"
            "- Per kilometre: ₹12\n"
            "- Per minute: ₹0.50\n\n"
            "The final estimate depends on distance and duration."
        )

    if "auto fare" in q:

        return (
            "🛺 Auto Demo Fare:\n\n"
            "- Base fare: ₹40\n"
            "- Per kilometre: ₹16\n"
            "- Per minute: ₹0.70\n\n"
            "The final estimate depends on distance and duration."
        )

    # Project questions
    if "what is trafficsense" in q or "this project" in q:

        return (
            "🚦 TrafficSense AI is a smart mobility project.\n\n"
            "Its features include:\n"
            "- Traffic data analysis\n"
            "- Machine Learning-based traffic prediction\n"
            "- Ride assistance\n"
            "- Location support\n"
            "- Fare estimation\n"
            "- Streamlit dashboard\n\n"
            "The project combines data analysis, prediction "
            "and mobility assistance."
        )

    # Technical questions
    if "what is python" in q or q == "python":

        return (
            "🐍 Python is a programming language used for "
            "data analysis, automation, web development "
            "and Machine Learning."
        )

    if "pandas" in q:

        return (
            "🐼 Pandas is a Python library used for data "
            "manipulation and analysis. It provides DataFrames "
            "to read, clean, filter and analyse datasets."
        )

    if "what is an api" in q or q == "api":

        return (
            "🔌 API stands for Application Programming Interface. "
            "It allows two software applications to communicate. "
            "For example, a frontend can send a request to a "
            "FastAPI backend and receive prediction results."
        )

    if "machine learning" in q or "what is ml" in q:

        return (
            "🤖 Machine Learning is a part of Artificial Intelligence. "
            "It allows computers to learn patterns from data and "
            "make predictions or decisions."
        )

    # Emergency support
    if any(word in q for word in [
        "emergency", "accident", "ambulance"
    ]):

        return (
            "🚨 If someone is in immediate danger in India, "
            "call emergency number **112**.\n\n"
            "Move to a safe location if possible and contact "
            "local emergency services."
        )

    # Weather and parking
    if "weather" in q:

        return (
            "Live weather data is not connected to TrafficSense. "
            "Please check a trusted weather service for current "
            "conditions and forecasts."
        )

    if "parking" in q:

        return (
            "Parking information is not currently connected "
            "to TrafficSense. Please check local parking signs "
            "and authorised parking facilities."
        )

    # General offline fallback
    return (
        "I am TrafficSense AI Assistant. 😊\n\n"
        "I can help you with:\n"
        "- Traffic prediction information\n"
        "- Ride assistance\n"
        "- Pickup and destination locations\n"
        "- Fare information\n"
        "- Python, Pandas, AI and Machine Learning\n\n"
        "For general AI questions, please check your Gemini API "
        "configuration in the project's .env file."
    )



# =========================================================
# 12. GOOGLE GEMINI AI RESPONSE
# =========================================================

def get_ai_response(question):


    

    # -----------------------------------------------------
    # CHECK GEMINI CLIENT
    # -----------------------------------------------------

    if not GEMINI_CLIENT_READY or client is None:

        st.session_state.gemini_status = "Not Connected"

        return offline_response(question)

    # -----------------------------------------------------
    # SYSTEM INSTRUCTIONS
    # -----------------------------------------------------

    system_instruction = """
    You are TrafficSense AI, an intelligent mobility copilot.

    Your responsibilities:

    1. Explain traffic prediction and historical traffic patterns.
    2. Assist users with ride planning.
    3. Explain pickup and destination locations.
    4. Help users understand vehicle fare calculations.
    5. Explain TrafficSense AI project features.
    6. Answer Python, Pandas, NumPy, Machine Learning,
       FastAPI and Streamlit questions.

    IMPORTANT RULES:

    - Never claim historical traffic data is live traffic.
    - Never invent vehicle counts or prediction results.
    - Never invent route distances or arrival times.
    - Never claim that a ride has been booked unless the
      actual booking backend confirms it.
    - Never invent booking details.
    - Explain unavailable features honestly.
    - Use simple English or Hinglish according to the user.
    - Give professional, helpful and concise responses.
    """

    saved_location = (
        st.session_state.driver_location.strip()
    )

    system_instruction += f"""

    USER CONTEXT:

    Saved pickup location:
    {saved_location or "Not provided"}

    Use this information when relevant.
    Do not ask for information that is already available.
    """

    # -----------------------------------------------------
    # CONVERSATION HISTORY
    # -----------------------------------------------------

    conversation = []

    for message in st.session_state.get("messages", [])[-12:]:

        role = message.get("role")

        content = message.get("content", "")

        if role not in ["user", "assistant"]:
            continue

        if not content or not content.strip():
            continue

        gemini_role = (
            "model" if role == "assistant" else "user"
        )

        conversation.append({
            "role": gemini_role,
            "parts": [
                {"text": content}
            ]
        })

    # -----------------------------------------------------
    # ADD CURRENT QUESTION IF NOT ALREADY PRESENT
    # -----------------------------------------------------

    if not conversation or conversation[-1]["role"] != "user":

        conversation.append({
            "role": "user",
            "parts": [
                {"text": question}
            ]
        })


    
    # GEMINI API REQUEST WITH RETRY

    response = None

    for attempt in range(2):

        try:

            response = client.models.generate_content(

                model=GEMINI_MODEL,

                contents=conversation,

                config=types.GenerateContentConfig(

                    system_instruction=system_instruction,

                    temperature=0.7,

                    max_output_tokens=1200,
                )
            )

            break

        except Exception as error:

            error_name = type(error).__name__

            error_message = str(error).lower()

            print("GEMINI ERROR TYPE:", error_name)
            print("GEMINI ERROR DETAILS:", repr(error))

            # 503 SERVER ERROR
            if "503" in error_message or "unavailable" in error_message:

                if attempt < 1:

                    print("Gemini temporary 503 error. Retrying once...")

                    time.sleep(1)

                    continue

                st.session_state.gemini_status = "Error"

                return (
                    "Gemini server is currently busy. "
                    "Please try again after a few moments."
                )

            # API KEY ERROR
            elif (
                "unauthorized" in error_message
                or "api key" in error_message
                or "permission denied" in error_message
            ):

                st.session_state.gemini_status = "Authentication failed"

                return "Gemini authentication failed. Please check your API key."

            # QUOTA ERROR
            elif "quota" in error_message or "429" in error_message:

                st.session_state.gemini_status = "Quota or rate limit issue"

                return "Gemini API quota or rate limit reached. Please try again later."

            # OTHER ERRORS
            else:

                st.session_state.gemini_status = "Error"

                return "Gemini API request failed. Please check the terminal."

    # PROCESS SUCCESSFUL RESPONSE

    if response is not None:

        try:
            answer = response.text or ""
        except Exception as error:
            print("GEMINI RESPONSE PARSE ERROR:", repr(error))
            answer = ""

        if answer.strip():

            st.session_state.gemini_status = "Connected"

            return answer.strip()

    st.session_state.gemini_status = "Error"

    return "I couldn't generate a response. Please try asking in a different way."

        

# =========================================================
# 13. MAIN RESPONSE ENGINE
# =========================================================


def get_response(question):

    start = time.perf_counter()

    try:
        if not isinstance(question, str) or not question.strip():
            return "Please enter a question so I can help you."

        question = question.strip()
        normalized_question = re.sub(r"[^a-z0-9 ]", "", question.lower())
        normalized_question = " ".join(normalized_question.split())

        capability_questions = {
            "what can you do",
            "what are your capabilities",
            "what do you do",
            "how can you help me",
            "tell me your capabilities",
        }

        if normalized_question in capability_questions:
            return (
                "## 🚦 TrafficSense AI Assistant\n\n"
                "I can help you with these features:\n\n"
                "1. **Traffic information:** Explain historical traffic patterns.\n"
                "2. **Traffic prediction:** Explain the prediction workflow. "
                "Actual model output is available only when the prediction service is connected.\n"
                "3. **Ride assistance:** Collect vehicle, pickup and destination details. "
                "This chat flow does not itself confirm a booking.\n"
                "4. **Fare estimation:** Explain configured Bike, Auto, Mini Car, Sedan and SUV demo rates.\n"
                "5. **Booking information:** Explain booking analytics when the booking tool/backend is connected.\n"
                "6. **AI knowledge:** Answer Python, Pandas, Machine Learning, Data Science, FastAPI and Streamlit questions.\n\n"
                "**Try:** `I want to book a ride`, `Show bike fare for 10 km`, "
                "or `Explain Machine Learning`."
            )

        # 1. Normal conversation
        t = time.perf_counter()
        response = handle_conversation(question)
        print(f"Conversation Handler: {time.perf_counter() - t:.3f}s")
        if response:
            return response

        # 2. Saved booking history
        t = time.perf_counter()
        response = handle_booking_history(question)
        print(f"Booking History Handler: {time.perf_counter() - t:.3f}s")
        if response:
            return response

        # 3. Cancel an existing saved booking by Booking ID
        t = time.perf_counter()
        response = handle_saved_booking_cancellation(question)
        print(f"Booking Cancellation Handler: {time.perf_counter() - t:.3f}s")
        if response:
            return response

        # 4. Ride assistance
        t = time.perf_counter()
        response = handle_ride_request(question)
        print(f"Ride Handler: {time.perf_counter() - t:.3f}s")
        if response:
            return response

        # 3. Traffic information
        t = time.perf_counter()
        response = handle_traffic_prediction(question)
        print(f"Traffic Handler: {time.perf_counter() - t:.3f}s")
        if response:
            return response

        # 4. Offline knowledge
        t = time.perf_counter()
        offline_answer = offline_response(question)
        print(f"Offline Handler: {time.perf_counter() - t:.3f}s")

        generic_message = "I am TrafficSense AI Assistant."
        if not offline_answer.startswith(generic_message):
            return offline_answer

        # 5. Gemini fallback for questions not handled locally
        t = time.perf_counter()
        answer = get_ai_response(question)
        print(f"Gemini API: {time.perf_counter() - t:.3f}s")
        return answer

    finally:
        print(f"Total Response Time: {time.perf_counter() - start:.3f}s")


# =========================================================
# 14. MAIN DASHBOARD UI
# =========================================================

st.title("🚦 TrafficSense AI Assistant")

st.caption(
    "Your mobility assistant for traffic information, "
    "ride assistance and AI-powered support."
)


# =========================================================
# 15. SIDEBAR SETTINGS
# =========================================================

with st.sidebar:

    st.header("⚙️ Assistant Settings")

    st.markdown("### 📍 Saved Pickup Location")

    location_input = st.text_input(
        "Enter your pickup location",
        value=st.session_state.driver_location,
        placeholder="Example: Paota, Jodhpur",
        key="pickup_location_input",
    )

    if st.button("Save Location", use_container_width=True):

        location = identify_rajasthan_location(location_input)

        if location:

            st.session_state.driver_location = location

            st.success(f"Saved: {location}")

        else:

            st.warning(
                "Please enter a supported location, "
                "such as Paota or AIIMS Jodhpur."
            )

    st.divider()

    st.markdown("### 🤖 Gemini AI Status")

    if not GEMINI_CLIENT_READY:

        st.warning("Gemini key not configured")

        st.caption("Offline assistance is available.")

    elif st.session_state.gemini_status == "Connected":

        st.success("Gemini API request successful")

        st.caption(f"Model: {GEMINI_MODEL}")

    elif st.session_state.gemini_status == "Authentication failed":

        st.error("Gemini authentication failed")

    elif st.session_state.gemini_status == "Quota or rate limit issue":

        st.warning("Gemini API quota or rate limit issue")

    else:

        st.info("Gemini client initialized")

        st.caption(
            "Authentication will be checked when an AI response is requested."
        )

        st.caption(f"Model: {GEMINI_MODEL}")

    st.divider()

    st.markdown("### 🚦 Traffic Data")

    st.info("Historical traffic data")

    st.caption("Live traffic is not connected in this demo.")

    st.divider()

    if st.button(
        "🗑️ Clear Conversation",
        use_container_width=True
    ):

        st.session_state.messages = []

        st.session_state.ride_request = None

        st.rerun()


# =========================================================
# 16. WELCOME MESSAGE
# =========================================================

if not st.session_state.messages:

    st.markdown(
        """
        ### 👋 Welcome to TrafficSense AI!

        I can help you with:

        - 🚦 Traffic prediction and congestion information
        - 🛺 Ride assistance and vehicle selection
        - 📍 Pickup and destination locations
        - 💰 Project fare-rate information
        - 🤖 General questions and technical project support

        **Try asking:**

        `I want to book a ride`

        `Tell me about traffic prediction`

        `What can you do?`

        `Explain Machine Learning`
        """
    )


# =========================================================
# 17. DISPLAY CHAT HISTORY
# =========================================================

for message in st.session_state.messages[-4:]:

    with st.chat_message(message["role"]):

        st.markdown(message["content"])


# =========================================================
# 18. CHAT INPUT
# =========================================================

prompt = st.chat_input(
    "Ask TrafficSense AI anything..."
)

if prompt:

    # Save user message
    st.session_state.messages.append({
        "role": "user",
        "content": prompt,
    })

    with st.chat_message("user"):

        st.markdown(prompt)

    # Generate response
    with st.chat_message("assistant"):

        with st.spinner("TrafficSense AI is thinking..."):

            answer = get_response(prompt)

        st.markdown(answer)

    # Save assistant response
    st.session_state.messages.append({
        "role": "assistant",
        "content": answer,
    })
