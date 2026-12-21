
import os
import logging

from pathlib import Path
from dotenv import load_dotenv

from google import genai
from google.genai import errors



# PROJECT CONFIGURATION


# Project root directory
BASE_DIR = Path(__file__).resolve().parents[1]

# Load .env from project root
ENV_PATH = BASE_DIR / ".env"

load_dotenv(dotenv_path=ENV_PATH, override=True)

logging.basicConfig(level=logging.ERROR)

# Gemini API Configuration
API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-2.5-flash"
)

# Initialize Gemini Client
if (
    not API_KEY
    or "your_" in API_KEY.lower()
    or API_KEY == "your_gemini_api_key"
):

    client = None

else:

    client = genai.Client(api_key=API_KEY)



# AI RESPONSE GENERATOR


def generate_response(messages, route_context=None):

    # Check API configuration
    if client is None:

        return (
            "Gemini API key is missing or invalid. "
            "Please configure GEMINI_API_KEY in your .env file."
        )

    try:

        # ======================================
        # SYSTEM INSTRUCTIONS
        # ======================================

        system_prompt = """
        You are TrafficSense AI, an intelligent traffic
        and mobility assistant.

        Your responsibilities:

        1. Help users with traffic-related questions.
        2. Explain routes and road distances.
        3. Help users understand estimated travel time.
        4. Explain ride fare calculations.
        5. Suggest useful travel information.
        6. Answer general mobility-related questions.

        Important rules:

        - Never claim to have live traffic data.
        - Never invent live driver locations.
        - Clearly identify estimated information.
        - Give simple and helpful answers.
        - Respond in the language used by the user.
        """

        conversation = system_prompt

        # ======================================
        # ADD CURRENT ROUTE INFORMATION
        # ======================================

        if route_context:

            route_information = f"""

            Current route information:

            Pickup:
            {route_context.get('pickup', 'Unknown')}

            Drop:
            {route_context.get('drop', 'Unknown')}

            Distance:
            {route_context.get('distance_km', 'Unknown')} km

            Estimated travel time:
            {route_context.get('travel_time_min', 'Unknown')} minutes

            Traffic delay:
            {route_context.get('traffic_delay_min', 'Not available')}

            Traffic level:
            {route_context.get('traffic_level', 'Not available')}

            Note:
            This route information comes from OSRM.
            It does not provide verified live traffic data.
            """

            conversation += route_information

        # ======================================
        # CHECK USER MESSAGE
        # ======================================

        if not any(
            message.get("role") == "user"
            and isinstance(message.get("content"), str)
            and message.get("content").strip()
            for message in messages
        ):

            return "Please enter a question."

        # ======================================
        # PREPARE GEMINI CONVERSATION HISTORY
        # ======================================

        gemini_history = []

        for message in messages:

            role = message.get("role")
            content = message.get("content")

            if role in ("user", "assistant") and isinstance(content, str):

                gemini_history.append({

                    "role": "user" if role == "user" else "model",

                    "parts": [
                        {"text": content}
                    ]

                })

        # ======================================
        # GEMINI API REQUEST
        # ======================================

        response = client.models.generate_content(

            model=MODEL,

            contents=gemini_history,

            config={

                "system_instruction": conversation,

                "temperature": 0.7,

                "max_output_tokens": 700

            }

        )

        # ======================================
        # EXTRACT AI RESPONSE
        # ======================================

        answer = response.text

        if not answer:

            return "Sorry, I could not generate a response."

        return answer.strip()

    
    # GEMINI API ERROR HANDLING
    

    except errors.APIError as error:

        logging.error(
            "Gemini API request failed: %s",
            error
        )

        return (
            "Gemini AI service error. Please check your API key, "
            "API access and model availability."
        )

    # GENERAL ERROR HANDLING
   
    except Exception:

        logging.exception(
            "Unexpected AI assistant error"
        )

        return (
            "Something went wrong while generating the response. "
            "Please try again."
        )
