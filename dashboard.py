
import streamlit as st

from mobility_components import render_mobility_components
from traffic_assistant.assistant import render_traffic_assistant


st.set_page_config(
    page_title="Smart Traffic & Mobility AI",
    page_icon="🚗",
    layout="wide"
)


def main():

    st.title("🚗 Smart Traffic & Mobility AI")
    st.caption(
        "AI-powered Traffic Prediction, Route Planning and Ride Booking"
    )

    st.sidebar.title("Navigation")
    st.sidebar.info(
        "Smart Mobility Dashboard\n\n"
        "• Route Planning\n"
        "• Traffic Information\n"
        "• Ride Fare Estimation\n"
        "• Booking History\n"
        "• AI Traffic Assistant"
    )

    tab1, tab2 = st.tabs([
        "🚕 Mobility & Ride Booking",
        "🤖 AI Traffic Assistant"
    ])

    with tab1:
        render_mobility_components()

    with tab2:
        render_traffic_assistant()


if __name__ == "__main__":
    main()
