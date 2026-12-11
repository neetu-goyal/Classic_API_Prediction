import os
import logging

from pathlib import Path

from dotenv import load_dotenv


from openai import OpenAI, OpenAIError


# Project root directory
BASE_DIR = Path(__file__).resolve().parents[1]

# Load .env from project root
ENV_PATH = BASE_DIR / ".env"

load_dotenv(dotenv_path=ENV_PATH, override=True)

logging.basicConfig(level=logging.ERROR)

API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

MODEL = os.getenv(
    "OPENAI_MODEL",
    "gpt-4.1-mini"
)

# Check placeholder key
if (
    not API_KEY
    or "your_" in API_KEY.lower()
    or API_KEY == "sk-your_api_key_here"
):
    client = None
else:
    client = OpenAI(api_key=API_KEY)

load_dotenv()

logging.basicConfig(level=logging.ERROR)

API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

MODEL = os.getenv(
    "OPENAI_MODEL",
    "gpt-4.1-mini"
)

# Ignore placeholder API keys

if (
    not API_KEY
    or API_KEY == "sk-your_api_key_here"
    or "your_" in API_KEY.lower()
):
    client = None

else:
    client = OpenAI(api_key=API_KEY)


# ==============================================
# AI RESPONSE GENERATOR
# ==============================================

def generate_response(messages, route_context=None):

    # Check API configuration

    if client is None:

        return (
            "OpenAI API key is missing or invalid. "
            "Please configure OPENAI_API_KEY in your .env file."
        )

    try:

        # System instructions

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

        conversation = [
            {
                "role": "system",
                "content": system_prompt
            }
        ]

        # Add current route information

        if route_context:

            route_information = f"""
            Current route information:

            Pickup: {route_context.get('pickup', 'Unknown')}

            Drop: {route_context.get('drop', 'Unknown')}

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

            conversation.append({
                "role": "system",
                "content": route_information
            })

        # Add chat history

        for message in messages:

            role = message.get("role")
            content = message.get("content")

            if role in ("user", "assistant") and isinstance(content, str):

                conversation.append({
                    "role": role,
                    "content": content
                })

        # Check conversation

        if len(conversation) <= 1:

            return "Please enter a question."

        # OpenAI API request

        response = client.chat.completions.create(
            model=MODEL,
            messages=conversation,
            temperature=0.7,
            max_tokens=700
        )

        answer = response.choices[0].message.content

        if not answer:

            return "Sorry, I could not generate a response."

        return answer.strip()

    except OpenAIError as error:

        logging.error(
            "OpenAI API request failed: %s",
            error
        )

        return (
            "AI service error. Please check your API key, "
            "API access and account billing."
        )

    except Exception:

        logging.exception(
            "Unexpected AI assistant error"
        )

        return (
            "Something went wrong while generating the response. "
            "Please try again."
        )
