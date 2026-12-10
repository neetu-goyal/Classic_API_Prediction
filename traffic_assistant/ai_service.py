
import os
import logging

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError

load_dotenv()

logging.basicConfig(level=logging.ERROR)

API_KEY = os.getenv("OPENAI_API_KEY")
MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

client = OpenAI(api_key=API_KEY) if API_KEY else None


def generate_response(messages, route_context=None):

    if not API_KEY or client is None:
        return (
            "OPENAI_API_KEY missing hai. "
            "Apni project ki .env file check karein."
        )

    if not isinstance(messages, list) or not messages:
        return "Please pehle apna question enter karein."

    context = route_context or "Abhi route calculate nahi hua hai."

    instructions = f"""
You are an intelligent Traffic and Mobility AI Assistant.

Help users with:
1. Indian road routes
2. Traffic information
3. Travel time
4. Distance
5. Ride fare estimation
6. Vehicle selection
7. Traffic prediction

Reply in simple Hinglish or English.

Important rules:
- Never invent live traffic information.
- Never invent driver GPS location.
- Never claim payment is completed.
- Never claim an actual ride is booked.
- Clearly identify estimates and demo information.

Current route information:
{context}
"""

    try:

        response = client.responses.create(
            model=MODEL,
            instructions=instructions,
            input=messages[-12:],
            max_output_tokens=700
        )

        answer = response.output_text

        if answer and answer.strip():
            return answer.strip()

        return "AI se response nahi mila. Please dobara try karein."

    except OpenAIError as error:

        logging.error("OpenAI API error: %s", error)

        return (
            "OpenAI API mein problem aa rahi hai. "
            "API key, model aur account settings check karein."
        )

    except Exception:

        logging.exception("Unexpected AI assistant error")

        return (
            "Something went wrong. "
            "Please thodi der baad dobara try karein."
        )
