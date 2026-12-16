
import os
import re
import sys
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from google import genai


# =========================================================
# 1. STREAMLIT CONFIGURATION
# Must be the first Streamlit command
# =========================================================

st.set_page_config(
    page_title="TrafficSense AI Assistant",
    page_icon="🚦",
    layout="centered",
)


# =========================================================
# 2. PROJECT CONFIGURATION
# =========================================================


# =========================================================
# 2. PROJECT CONFIGURATION
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(ENV_FILE, override=True)

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-2.5-flash"
).strip()


# =========================================================
# 3. GOOGLE GEMINI CLIENT
# =========================================================
# =========================================================
# GEMINI CLIENT INITIALIZATION
# =========================================================

client = None
GEMINI_CLIENT_READY = False

try:
    from google import genai

    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if api_key:
        client = genai.Client(api_key=api_key)
        GEMINI_CLIENT_READY = True
        print("Gemini client initialized successfully.")
    else:
        print("GEMINI_API_KEY not found in .env file.")

except Exception as error:
    print("Gemini client initialization failed:", repr(error))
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
# 9. RIDE ASSISTANCE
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

    # -----------------------------------------------------
    # CANCEL RIDE CONVERSATION
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # SELECT VEHICLE
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # ENTER PICKUP LOCATION
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # ENTER DESTINATION
    # -----------------------------------------------------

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

        answer = (
            "## 🛺 Your Ride Summary\n\n"
            f"**Vehicle:** {vehicle.title()}\n\n"
            f"**Pickup:** {pickup}\n\n"
            f"**Destination:** {destination}\n\n"
            "✅ Your ride details have been collected.\n\n"
            "**Note:** This is a ride-assistance demo. "
            "Actual booking, live route calculation and driver "
            "assignment are not connected."
        )

        st.session_state.ride_request = None

        return answer

    # -----------------------------------------------------
    # START A NEW RIDE REQUEST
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
        "For general questions, configure a valid OpenAI API key "
        "in your project's .env file."
    )

# =========================================================
# 12. GOOGLE GEMINI AI RESPONSE
# =========================================================

def get_ai_response(question):

    if not GEMINI_CLIENT_READY or client is None:

        st.session_state.gemini_status = "Not configured"

        return offline_response(question)

    system_instruction = """
You are TrafficSense AI, a helpful mobility and project assistant.

Your responsibilities:

1. Answer traffic and mobility questions.
2. Help users understand ride assistance features.
3. Explain the TrafficSense AI project.
4. Answer general questions politely.
5. Help with Python, Pandas, NumPy, Machine Learning,
   APIs, FastAPI and Streamlit.
6. Explain technical topics in beginner-friendly language.

Important rules:

- Never claim that traffic data is live unless a live data source
  is actually connected.
- Never claim that a ride has actually been booked.
- Never invent route distance, ETA, driver location or fare.
- The ride assistant is a demo unless a booking backend is connected.
- Clearly explain when a feature is not connected.
- Use simple English or Hinglish depending on the user's language.
- Keep answers useful, accurate and reasonably concise.
"""

    saved_location = st.session_state.driver_location.strip()

    system_instruction += (
        "\n\nUSER CONTEXT:\n"
        f"Saved pickup location: {saved_location or 'Not provided'}\n"
        "Use this saved location when relevant. "
        "Do not ask for it again if it is already available."
    )

    # Prepare recent conversation history
    conversation = []

    for message in st.session_state.messages[-12:]:

        role = message["role"].upper()
        content = message["content"]

        conversation.append(
            f"{role}: {content}"
        )

    conversation_text = "\n\n".join(conversation)

    try:
        interaction = client.interactions.create(
            model=GEMINI_MODEL,
            input=conversation_text,
            store=False,
        )

        answer = interaction.output_text or ""


        if answer and answer.strip():

            st.session_state.gemini_status = "Connected"

            return answer

        return "I couldn't generate a response. Please try again."

    except Exception as error:
        print("GEMINI ERROR TYPE:", type(error).__name__)
        print("GEMINI ERROR DETAILS:", repr(error))

        st.session_state.gemini_status = "Error"
        return "Gemini API connection failed. Please check the terminal for details."
    
          


# =========================================================
# 13. MAIN RESPONSE ENGINE
# =========================================================

def get_response(question):

    # 1. Normal conversation
    response = handle_conversation(question)

    if response:
        return response

    # 2. Ride assistance
    response = handle_ride_request(question)

    if response:
        return response

    # 3. Traffic questions
    response = handle_traffic_prediction(question)

    if response:
        return response

    # 4. General offline knowledge
    offline_answer = offline_response(question)

    # If offline engine has a specific answer, use it.
    generic_message = "I am TrafficSense AI Assistant."

    if not offline_answer.startswith(generic_message):
        return offline_answer

    # 5. Natural AI response
    return get_ai_response(question)


# =========================================================
# 14. USER INTERFACE
# =========================================================

st.title("🚦 TrafficSense AI Assistant")

st.caption(
    "Your mobility assistant for traffic information, "
    "ride assistance and AI-powered support."
)


# =========================================================
# 15. SIDEBAR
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

    if st.button("🗑️ Clear Conversation", use_container_width=True):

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

for message in st.session_state.messages:

    with st.chat_message(message["role"]):
        st.markdown(message["content"])


# =========================================================
# 18. CHAT INPUT
# =========================================================

prompt = st.chat_input("Ask TrafficSense AI anything...")

if prompt:

    # Save user message
    st.session_state.messages.append({
        "role": "user",
        "content": prompt,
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
        "content": answer,
    })
