
import os
import re
import sys
from pathlib import Path
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv

# =========================================================
# PROJECT CONFIGURATION
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

AI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

# =========================================================
# OPENAI CLIENT - OPTIONAL
# =========================================================

client = None
AI_AVAILABLE = False

try:
    from openai import OpenAI

    api_key = os.getenv("OPENAI_API_KEY", "").strip()

    if api_key and "your_" not in api_key.lower():
        client = OpenAI(api_key=api_key)
        AI_AVAILABLE = True

except Exception:
    client = None
    AI_AVAILABLE = False


# =========================================================
# PROJECT DATA
# =========================================================

FARE_RATES = {
    "bike": {"base": 30, "per_km": 12, "per_min": 0.5},
    "auto": {"base": 40, "per_km": 16, "per_min": 0.7},
    "mini car": {"base": 60, "per_km": 19, "per_min": 0.8},
    "sedan": {"base": 80, "per_km": 23, "per_min": 1},
    "suv": {"base": 120, "per_km": 30, "per_min": 1.2},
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
    "aiims": "AIIMS Jodhpur",
    "aiims jodhpur": "AIIMS Jodhpur",
    "mandore": "Mandore, Jodhpur",
    "sardarpura": "Sardarpura, Jodhpur",
    "ratanada": "Ratanada, Jodhpur",
    "railway station": "Railway Station, Jodhpur",
    "jodhpur railway station": "Railway Station, Jodhpur",
    "bus stand": "Bus Stand, Jodhpur",
    "jodhpur bus stand": "Bus Stand, Jodhpur",
    "ghantaghar": "Ghantaghar, Jodhpur",
    "clock tower": "Ghantaghar, Jodhpur",
    "high court": "High Court, Jodhpur",
    "mbm": "MBM University, Jodhpur",
    "mbm university": "MBM University, Jodhpur",
    "sangariya": "Sangariya, Jodhpur",
    "pal road": "Pal Road, Jodhpur",
    "shastri nagar": "Shastri Nagar, Jodhpur",
    "chopasni": "Chopasni, Jodhpur",
    "basni": "Basni, Jodhpur",
    "soorsagar": "Soorsagar, Jodhpur",
    "jhalamand": "Jhalamand, Jodhpur",
}


# =========================================================
# SESSION STATE
# =========================================================

def initialize_session():

    defaults = {
        "messages": [],
        "driver_location": "",
        "traffic_status": "Historical data",
        "ride_request": None,
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


initialize_session()


# =========================================================
# LOCATION DETECTION
# =========================================================

def identify_rajasthan_location(message):

    q = message.lower().strip()

    # Specific locations first
    places = sorted(
        RAJASTHAN_PLACES.items(),
        key=lambda item: len(item[0]),
        reverse=True
    )

    for place, full_name in places:

        pattern = r"\b" + re.escape(place) + r"\b"

        if re.search(pattern, q):
            return full_name

    # City-only input is not a specific destination
    if q in RAJASTHAN_CITIES:
        return None

    # Detect city in a longer sentence
    for city in sorted(RAJASTHAN_CITIES, key=len, reverse=True):

        if re.search(r"\b" + re.escape(city) + r"\b", q):
            return city.title()

    return None


# =========================================================
# FARE ESTIMATION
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


# =========================================================
# CONVERSATION HANDLER
# =========================================================

def handle_conversation(question):

    q = question.lower().strip()

    greetings = [
        "hi", "hello", "hey", "hii",
        "good morning", "good afternoon",
        "good evening", "namaste"
    ]

    if q in greetings:

        return (
            "Hello! 👋 Welcome to TrafficSense AI.\n\n"
            "I can help you with:\n"
            "🚦 Traffic prediction\n"
            "🛺 Ride assistance\n"
            "📍 Location support\n"
            "💰 Fare estimation\n"
            "🤖 AI and project-related questions\n\n"
            "How can I help you today?"
        )

    if any(word in q for word in ["thank you", "thanks", "thanku"]):
        return "You're welcome! 😊 Let me know if you need any more help."

    if q in ["bye", "goodbye", "exit"]:
        return "Goodbye! 👋 Have a safe journey."

    if q in ["help", "what can you do", "menu"]:

        return (
            "I can assist you with:\n\n"
            "1. 🚦 Traffic-related questions\n"
            "2. 🛺 Ride assistance\n"
            "3. 📍 Pickup and destination support\n"
            "4. 💰 Fare estimation\n"
            "5. 🤖 General questions and project support\n\n"
            "Try asking: 'I want to book a bike ride.'"
        )

    return None


# =========================================================
# RIDE BOOKING CONVERSATION
# =========================================================

def handle_ride_request(question):

    q = question.lower().strip()

    ride = st.session_state.ride_request

    cancel_words = [
        "cancel", "stop booking", "cancel ride",
        "cancel booking", "no booking"
    ]

    if any(word in q for word in cancel_words):

        if ride:
            st.session_state.ride_request = None
            return "Your ride request has been cancelled. 👍"

    vehicle_options = {
        "bike": "bike",
        "motorcycle": "bike",
        "auto": "auto",
        "mini": "mini car",
        "mini car": "mini car",
        "sedan": "sedan",
        "suv": "suv",
    }

    # -----------------------------------------------------
    # EXISTING RIDE: VEHICLE SELECTION
    # -----------------------------------------------------

    if ride and ride.get("step") == "vehicle":

        selected_vehicle = None

        for option, vehicle in vehicle_options.items():

            if re.search(r"\b" + re.escape(option) + r"\b", q):
                selected_vehicle = vehicle
                break

        if not selected_vehicle:

            return (
                "Please select a vehicle:\n\n"
                "🏍️ Bike\n"
                "🛺 Auto\n"
                "🚗 Mini Car\n"
                "🚘 Sedan\n"
                "🚙 SUV"
            )

        ride["vehicle"] = selected_vehicle

        saved_pickup = st.session_state.driver_location.strip()

        if saved_pickup:
            ride["pickup"] = saved_pickup
            ride["step"] = "destination"

            return (
                f"✅ Vehicle selected: {selected_vehicle.title()}\n\n"
                f"📍 Saved pickup location: {saved_pickup}\n\n"
                "🎯 Where would you like to go?"
            )

        ride["step"] = "pickup"

        return (
            f"✅ Vehicle selected: {selected_vehicle.title()}\n\n"
            "📍 Please enter your pickup location.\n\n"
            "Example: Paota, Jodhpur"
        )

    # -----------------------------------------------------
    # EXISTING RIDE: PICKUP LOCATION
    # -----------------------------------------------------

    if ride and ride.get("step") == "pickup":

        pickup = identify_rajasthan_location(question)

        if not pickup:

            return (
                "I couldn't identify that pickup location.\n\n"
                "Please enter a specific location, such as:\n"
                "• Paota, Jodhpur\n"
                "• AIIMS Jodhpur\n"
                "• Sardarpura, Jodhpur\n"
                "• Ratanada, Jodhpur"
            )

        ride["pickup"] = pickup
        ride["step"] = "destination"

        return (
            f"✅ Pickup location saved: {pickup}\n\n"
            "🎯 Now enter your destination."
        )

    # -----------------------------------------------------
    # EXISTING RIDE: DESTINATION
    # -----------------------------------------------------

    if ride and ride.get("step") == "destination":

        destination = identify_rajasthan_location(question)

        if not destination:

            return (
                "Please enter a specific destination.\n\n"
                "For example:\n"
                "• Paota, Jodhpur\n"
                "• AIIMS Jodhpur\n"
                "• Sardarpura, Jodhpur\n"
                "• Ratanada, Jodhpur"
            )

        ride["destination"] = destination
        ride["step"] = "complete"

        vehicle = ride.get("vehicle", "Not selected")
        pickup = ride.get("pickup", "Not provided")

        summary = (
            "## 🛺 Your Ride Summary\n\n"
            f"🏍️ **Vehicle:** {vehicle.title()}\n\n"
            f"📍 **Pickup:** {pickup}\n\n"
            f"🎯 **Destination:** {destination}\n\n"
            "✅ Your ride details have been collected.\n\n"
            "**Note:** This is a ride assistance demo. "
            "Actual booking, route calculation and driver assignment "
            "are not connected yet."
        )

        st.session_state.ride_request = None

        return summary

    # -----------------------------------------------------
    # NEW RIDE REQUEST
    # -----------------------------------------------------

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

    pickup = None
    destination = identify_rajasthan_location(question)

    st.session_state.ride_request = {
        "vehicle": selected_vehicle,
        "pickup": pickup,
        "destination": None,
        "step": "vehicle" if not selected_vehicle else (
            "pickup" if not pickup else "destination"
        ),
    }

    ride = st.session_state.ride_request

    if not selected_vehicle:

        return (
            "🛺 Sure! Let's arrange your ride.\n\n"
            "Which vehicle would you like?\n\n"
            "🏍️ Bike\n"
            "🛺 Auto\n"
            "🚗 Mini Car\n"
            "🚘 Sedan\n"
            "🚙 SUV"
        )

    if not pickup:

        saved_pickup = st.session_state.driver_location.strip()

        if saved_pickup:
            ride["pickup"] = saved_pickup
            ride["step"] = "destination"

            return (
                f"✅ Vehicle: {selected_vehicle.title()}\n\n"
                f"📍 Saved pickup: {saved_pickup}\n\n"
                "🎯 Where would you like to go?"
            )

        ride["step"] = "pickup"

        return (
            f"✅ Vehicle: {selected_vehicle.title()}\n\n"
            "📍 Please enter your pickup location."
        )

    ride["step"] = "destination"

    return (
        f"✅ Vehicle: {selected_vehicle.title()}\n\n"
        f"📍 Pickup: {pickup}\n\n"
        "🎯 Please enter your destination."
    )


# =========================================================
# TRAFFIC INFORMATION
# =========================================================

def handle_traffic_prediction(question):

    q = question.lower()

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
            "🚦 **Traffic Prediction Information**\n\n"
            "TrafficSense AI uses a historical traffic dataset "
            "for prediction.\n\n"
            "The current model is based on historical observations "
            "from four junctions.\n\n"
            "⚠️ This is not a live traffic feed. "
            "For current road conditions, a live traffic data source "
            "must be connected.\n\n"
            "You can use the Traffic Prediction dashboard to view "
            "the model's predictions."
        )

    if "live traffic" in q or "traffic right now" in q:

        return (
            "I don't currently have a connected live traffic feed. "
            "I can explain historical traffic predictions, but I "
            "cannot confirm current road congestion."
        )

    return None


# =========================================================
# AI ASSISTANT
# =========================================================

# =========================================================
# OFFLINE AI RESPONSE ENGINE
# =========================================================

def offline_response(question):

    q = question.lower().strip()

    # -----------------------------------------------------
    # GENERAL CONVERSATION
    # -----------------------------------------------------

    if q in ["hi", "hello", "hey", "hii"]:
        return (
            "Hello! 👋 Welcome to TrafficSense AI.\n\n"
            "I am your offline mobility assistant. "
            "I can help with ride assistance, traffic information, "
            "fare estimates, locations and technical questions.\n\n"
            "How can I help you today? 😊"
        )

    if "how are you" in q:
        return "I am doing great! 😊 Ready to help you with your journey."

    if "what can you do" in q:
        return (
            "🚦 I am TrafficSense AI Assistant.\n\n"
            "I can help you with:\n"
            "🛺 Ride assistance\n"
            "📍 Pickup and destination locations\n"
            "🚦 Traffic prediction information\n"
            "💰 Fare rate information\n"
            "🤖 AI, Python and Machine Learning questions\n"
            "🆘 Travel problem assistance"
        )

    if "help me with my journey" in q:
        return (
            "Of course! 😊 I can help you plan your journey.\n\n"
            "Please tell me your pickup location and destination. "
            "You can also start by saying: 'I want to book a ride'."
        )

    if "thank" in q:
        return "You're most welcome! 😊 Have a safe journey."

    # -----------------------------------------------------
    # LOCATION QUESTIONS
    # -----------------------------------------------------

    if "where is" in q or "location of" in q:

        location = identify_rajasthan_location(question)

        if location:
            return (
                f"📍 You mentioned **{location}**.\n\n"
                "This location is supported by the current "
                "TrafficSense location list. For exact directions, "
                "the route service needs to be connected."
            )

        return (
            "I can recognize supported locations in Jodhpur, "
            "including Paota, AIIMS, Sardarpura, Ratanada "
            "and Mandore.\n\n"
            "Please enter a specific area."
        )

    if "support" in q and any(
        place in q for place in ["aiims", "paota", "jodhpur"]
    ):
        return (
            "Yes! 📍 TrafficSense supports several predefined "
            "Jodhpur locations, including AIIMS Jodhpur, Paota, "
            "Sardarpura, Ratanada and Railway Station."
        )

    if "my pickup" in q or "my location" in q or "saved location" in q:

        saved = st.session_state.driver_location

        if saved:
            return f"📍 Your saved pickup location is **{saved}**."

        return (
            "You have not saved a pickup location yet. "
            "Enter one in the sidebar and click Save Location."
        )

    if "go to jodhpur" in q or q == "jodhpur":
        return (
            "Jodhpur is supported! 📍\n\n"
            "Please enter a specific area or landmark, "
            "such as Paota, AIIMS Jodhpur or Sardarpura."
        )

    # -----------------------------------------------------
    # TRAFFIC QUESTIONS
    # -----------------------------------------------------

    if "live traffic" in q or "traffic available" in q:
        return (
            "🚦 Live traffic data is not currently connected.\n\n"
            "TrafficSense uses historical traffic observations "
            "for its prediction project. It cannot confirm "
            "real-time road conditions."
        )

    if "predict traffic" in q or "traffic prediction" in q:
        return (
            "🚦 Traffic Prediction\n\n"
            "TrafficSense uses historical traffic data to estimate "
            "vehicle counts at selected junctions.\n\n"
            "The current dataset contains observations for four "
            "junctions. These predictions are based on historical "
            "patterns, not live traffic."
        )

    if "congestion" in q or "stuck in traffic" in q:
        return (
            "🚦 Traffic congestion happens when the number of "
            "vehicles on a road becomes high compared with its capacity.\n\n"
            "Possible reasons include:\n"
            "• High vehicle volume\n"
            "• Road construction\n"
            "• Accidents\n"
            "• Peak-hour travel\n\n"
            "If you are driving, stay patient and follow traffic rules. "
            "Use a verified navigation service for current road conditions."
        )

    if "historical traffic" in q:
        return (
            "📊 Historical traffic data contains previously recorded "
            "vehicle counts over different dates and times.\n\n"
            "TrafficSense uses historical observations to identify "
            "patterns and train its traffic prediction model."
        )

    if "vehicle count" in q:
        return (
            "🚗 Vehicle count means the number of vehicles recorded "
            "at a particular location during a specific time period.\n\n"
            "It helps understand traffic volume and congestion patterns."
        )

    if "junction 1" in q:
        return (
            "📍 Junction 1 is one of the four junctions represented "
            "in the current historical traffic dataset.\n\n"
            "The model can use its historical vehicle observations "
            "to estimate traffic counts. This is not a live sensor feed."
        )

    # -----------------------------------------------------
    # FARE QUESTIONS
    # -----------------------------------------------------

    if "fare rate" in q or "vehicle rates" in q or "show fare" in q:

        return (
            "💰 TrafficSense Demo Fare Rates\n\n"
            "| Vehicle | Base Fare | Per KM | Per Minute |\n"
            "|---|---:|---:|---:|\n"
            "| Bike | ₹30 | ₹12 | ₹0.50 |\n"
            "| Auto | ₹40 | ₹16 | ₹0.70 |\n"
            "| Mini Car | ₹60 | ₹19 | ₹0.80 |\n"
            "| Sedan | ₹80 | ₹23 | ₹1.00 |\n"
            "| SUV | ₹120 | ₹30 | ₹1.20 |\n\n"
            "These are configured project demo rates, not official fares."
        )

    if "bike fare" in q:
        return (
            "🏍️ Bike Demo Fare:\n\n"
            "• Base fare: ₹30\n"
            "• Per kilometre: ₹12\n"
            "• Per minute: ₹0.50\n\n"
            "Final estimate depends on distance and journey duration."
        )

    if "auto fare" in q:
        return (
            "🛺 Auto Demo Fare:\n\n"
            "• Base fare: ₹40\n"
            "• Per kilometre: ₹16\n"
            "• Per minute: ₹0.70\n\n"
            "Final estimate depends on distance and journey duration."
        )

    if "how do you calculate" in q and "fare" in q:
        return (
            "💰 Fare Calculation Formula:\n\n"
            "Fare = Base Fare + (Distance × Per KM Rate) "
            "+ (Duration × Per Minute Rate)\n\n"
            "For example, Bike fare uses ₹30 base, ₹12 per KM "
            "and ₹0.50 per minute."
        )

    distance_match = re.search(
        r"(\d+(?:\.\d+)?)\s*km",
        q
    )

    if distance_match and "bike" in q and "fare" in q:

        distance = float(distance_match.group(1))

        fare = calculate_fare("bike", distance, 0)

        return (
            f"🏍️ Bike Fare Estimate for {distance:g} KM\n\n"
            f"Base fare: ₹30\n"
            f"Distance charge: ₹{distance * 12:.2f}\n"
            f"Duration charge: Not included\n\n"
            f"**Estimated minimum fare: ₹{fare:.2f}**\n\n"
            "Actual project estimate may increase when journey "
            "duration is included. This is not an official operator fare."
        )

    # -----------------------------------------------------
    # AI AND TECHNICAL QUESTIONS
    # -----------------------------------------------------

    if "what is trafficsense" in q or "this project" in q:

        return (
            "🚦 TrafficSense AI is a smart mobility project.\n\n"
            "Its main purpose is to combine:\n"
            "• Traffic data analysis\n"
            "• Machine Learning-based traffic prediction\n"
            "• Ride assistance\n"
            "• Location support\n"
            "• Fare estimation\n"
            "• Interactive Streamlit dashboard\n\n"
            "The project aims to make mobility information easier to access."
        )

    if "machine learning model" in q or "which model" in q:
        return (
            "🤖 TrafficSense includes a Machine Learning-based "
            "traffic prediction workflow.\n\n"
            "The exact model name should be checked from the "
            "trained model and prediction service in your project."
        )

    if "what is python" in q or q == "python":
        return (
            "🐍 Python is a programming language used for data "
            "analysis, automation, web applications and Machine Learning.\n\n"
            "TrafficSense uses Python for its backend, data processing "
            "and prediction workflow."
        )

    if "pandas" in q:
        return (
            "🐼 Pandas is a Python library used for data manipulation "
            "and analysis.\n\n"
            "It provides DataFrames to read, clean, filter and analyse "
            "datasets such as CSV files."
        )

    if "what is an api" in q or q == "api":
        return (
            "🔌 API stands for Application Programming Interface.\n\n"
            "An API allows two software applications to communicate "
            "with each other.\n\n"
            "For example, a frontend can send a request to a FastAPI "
            "backend and receive prediction results."
        )

    if "ai and machine learning" in q or "difference between ai" in q:
        return (
            "🤖 Artificial Intelligence (AI) is the broader field "
            "of creating systems that perform intelligent tasks.\n\n"
            "Machine Learning (ML) is a part of AI in which systems "
            "learn patterns from data.\n\n"
            "Example: A traffic prediction model learns from historical "
            "vehicle counts to estimate future counts."
        )

    if "how does ai help" in q and "traffic" in q:
        return (
            "AI can help traffic systems by analysing large amounts "
            "of traffic data, identifying patterns and supporting "
            "vehicle-count predictions.\n\n"
            "It can support better traffic planning, but prediction "
            "accuracy depends on data quality and model performance."
        )

    # -----------------------------------------------------
    # HUMAN PROBLEMS AND SUPPORT
    # -----------------------------------------------------

    if "cannot find" in q or "can't find" in q:
        return (
            "📍 No problem! Try entering a nearby landmark or a "
            "well-known area such as Paota, AIIMS Jodhpur, "
            "Sardarpura or Ratanada.\n\n"
            "You can also save your pickup location in the sidebar."
        )

    if "incorrect" in q and "ride" in q:
        return (
            "🛺 Please check your selected vehicle, pickup location "
            "and destination.\n\n"
            "This demo does not create a real booking. You can clear "
            "the conversation and start the ride request again."
        )

    if "cancel" in q and "ride" in q:
        return (
            "You can cancel an active demo ride conversation by "
            "typing **cancel**.\n\n"
            "No actual driver or ride booking is connected."
        )

    if "break down" in q or "vehicle breakdown" in q:
        return (
            "🚗 If your vehicle breaks down:\n\n"
            "1. Move to a safe location if possible.\n"
            "2. Switch on hazard lights.\n"
            "3. Stay away from moving traffic.\n"
            "4. Contact roadside assistance.\n"
            "5. Call emergency services if anyone is in danger."
        )

    if "emergency" in q or "accident" in q or "ambulance" in q:
        return (
            "🚨 For an immediate emergency in India, call **112**.\n\n"
            "If there is an accident, move to safety if possible "
            "and contact emergency services. Do not put yourself "
            "in danger."
        )

    # -----------------------------------------------------
    # WEATHER AND PARKING
    # -----------------------------------------------------

    if "weather" in q:
        return (
            "🌤️ Live weather data is not connected to TrafficSense.\n\n"
            "Please check a trusted weather service for current "
            "conditions and forecasts."
        )

    if "parking" in q:
        return (
            "🅿️ Parking information is not currently connected "
            "to TrafficSense.\n\n"
            "Please check local parking signs and authorised "
            "parking facilities."
        )

    # -----------------------------------------------------
    # DEFAULT RESPONSE
    # -----------------------------------------------------

    return (
        "I am TrafficSense AI Assistant. 😊\n\n"
        "I can help you with:\n"
        "🚦 Traffic prediction\n"
        "🛺 Ride assistance\n"
        "📍 Locations\n"
        "💰 Fare information\n"
        "🤖 Python, Pandas, AI and Machine Learning\n"
        "🆘 Travel-related problems\n\n"
        "Please try asking a question related to these topics."
    )


def get_ai_response(question):

    if not AI_AVAILABLE or client is None:

        return (
            "I can help with TrafficSense features and ride assistance. "
            "For general AI conversations, please configure a valid "
            "OPENAI_API_KEY in your .env file.\n\n"
            "You can still ask me about ride booking, locations, "
            "fare rates and historical traffic prediction."
        )

    system_instruction = """
You are TrafficSense AI, a helpful mobility and project assistant.

Your responsibilities:
1. Answer traffic and mobility questions.
2. Help users understand ride assistance features.
3. Explain the TrafficSense AI project in simple language.
4. Answer general human questions politely.
5. Help with Python, Pandas, Machine Learning, APIs and Streamlit.
6. Explain technical topics in beginner-friendly language.

Important rules:
- Never claim that traffic data is live unless a live data source is connected.
- Never claim that a ride has actually been booked.
- Never invent route distance, ETA, driver location or fare.
- The ride assistant is a demo unless a booking backend is connected.
- Be clear when a feature is not connected.
- Use simple English or Hinglish depending on the user's language.
- Keep answers useful and reasonably concise.
"""

    history = []

    # Keep recent conversation context
    for message in st.session_state.messages[-10:]:

        history.append({
            "role": message["role"],
            "content": message["content"]
        })

    try:

        response = client.responses.create(
            model=AI_MODEL,
            instructions=system_instruction,
            input=history,
            max_output_tokens=700,
        )

        answer = response.output_text

        if answer:
            return answer

        return "I couldn't generate a response. Please try again."

    except Exception as error:

        print("OpenAI API Error:", error)

        return (
            "I'm having trouble connecting to the AI service right now. "
            "Please check your API key and internet connection, "
            "or try again later."
        )


# =========================================================
# MAIN RESPONSE ENGINE
# =========================================================

def get_response(question):

    # 1. Normal conversation
    response = handle_conversation(question)

    if response:
        return response

    # 2. Ride conversation
    response = handle_ride_request(question)

    if response:
        return response

    # 3. Traffic-related questions
    response = handle_traffic_prediction(question)

    if response:
        return response

    # 4. Saved pickup location
    q = question.lower().strip()

    if "my location" in q or "my pickup" in q:

        saved = st.session_state.driver_location

        if saved:
            return f"📍 Your saved pickup location is: {saved}"

        return (
            "You haven't saved a pickup location yet. "
            "You can enter one in the sidebar."
        )

    # 5. Fare rate information
    if "fare rate" in q or "vehicle rates" in q:

        return (
            "💰 **Estimated Project Fare Rates**\n\n"
            "| Vehicle | Base | Per KM | Per Minute |\n"
            "|---|---:|---:|---:|\n"
            "| Bike | ₹30 | ₹12 | ₹0.50 |\n"
            "| Auto | ₹40 | ₹16 | ₹0.70 |\n"
            "| Mini Car | ₹60 | ₹19 | ₹0.80 |\n"
            "| Sedan | ₹80 | ₹23 | ₹1.00 |\n"
            "| SUV | ₹120 | ₹30 | ₹1.20 |\n\n"
            "These are configured demo rates, not official operator prices."
        )

    # 6. Emergency support
    if any(word in q for word in ["emergency", "accident", "ambulance"]):

        return (
            "🚨 If someone is in immediate danger in India, "
            "call emergency number **112**.\n\n"
            "For medical emergencies, seek immediate help from "
            "local emergency services."
        )

    # 7. Natural AI response
    return get_ai_response(question)


# =========================================================
# STREAMLIT USER INTERFACE
# =========================================================

st.set_page_config(
    page_title="TrafficSense AI Assistant",
    page_icon="🚦",
    layout="centered",
)

st.title("🚦 TrafficSense AI Assistant")

st.caption(
    "Your mobility assistant for traffic information, "
    "ride assistance and AI-powered support."
)

# ---------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------

with st.sidebar:

    st.header("⚙️ Assistant Settings")

    st.markdown("### 📍 Saved Pickup Location")

    location_input = st.text_input(
        "Enter your pickup location",
        value=st.session_state.driver_location,
        placeholder="Example: Paota, Jodhpur",
    )

    if st.button("Save Location", use_container_width=True):

        location = identify_rajasthan_location(location_input)

        if location:

            st.session_state.driver_location = location
            st.success(f"Saved: {location}")

        else:

            st.warning(
                "Please enter a specific supported location, "
                "such as Paota or AIIMS Jodhpur."
            )

    st.divider()

    st.markdown("### 🤖 AI Status")

    if AI_AVAILABLE:
        st.success("AI API configured")
        st.caption(f"Model: {AI_MODEL}")
    else:
        st.warning("AI API not configured")
        st.caption("Rule-based assistance is available.")

    st.divider()

    st.markdown("### 🚦 Traffic Data")

    st.info("Historical traffic data")

    st.caption(
        "Live traffic is not connected in this demo."
    )

    st.divider()

    if st.button("🗑️ Clear Conversation", use_container_width=True):

        st.session_state.messages = []
        st.session_state.ride_request = None

        st.rerun()


# ---------------------------------------------------------
# WELCOME MESSAGE
# ---------------------------------------------------------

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
        """
    )


# ---------------------------------------------------------
# DISPLAY CHAT HISTORY
# ---------------------------------------------------------

for message in st.session_state.messages:

    with st.chat_message(message["role"]):
        st.markdown(message["content"])


# ---------------------------------------------------------
# CHAT INPUT
# ---------------------------------------------------------

prompt = st.chat_input(
    "Ask TrafficSense AI anything..."
)

if prompt:

    # Display user message
    st.session_state.messages.append({
        "role": "user",
        "content": prompt
    })

    with st.chat_message("user"):
        st.markdown(prompt)

    # Generate assistant response
    with st.chat_message("assistant"):

        with st.spinner("TrafficSense AI is thinking..."):

            answer = get_response(prompt)

        st.markdown(answer)

    # Save assistant response
    st.session_state.messages.append({
        "role": "assistant",
        "content": answer
    })
