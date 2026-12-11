
import streamlit as st

from mobility_components import render_mobility_components
from traffic_assistant.assistant import render_traffic_assistant


# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="TrafficSense AI | Smart Mobility",
    page_icon="🚦",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==========================================
# MAIN DASHBOARD
# ==========================================

def main():

    st.title("🚦 TrafficSense AI")
    st.caption(
        "AI-Powered Traffic Prediction, Route Planning "
        "and Smart Mobility Assistant"
    )

    # Sidebar
    with st.sidebar:

        st.title("🚗 TrafficSense AI")

        st.markdown("---")

        st.subheader("Navigation")

        st.markdown(
            """
            - 🚕 Mobility & Ride Booking
            - 🗺️ Route Planning
            - 📊 Traffic Prediction
            - 🤖 AI Traffic Assistant
            """
        )

        st.markdown("---")

        st.caption("Smart Mobility Platform")
        st.caption("Powered by Machine Learning and AI")

    # Dashboard tabs
    tab1, tab2 = st.tabs([
        "🚕 Mobility & Ride Booking",
        "🤖 AI Traffic Assistant"
    ])

    # Mobility section
    with tab1:

        render_mobility_components()

    # AI Assistant section
    with tab2:

        render_traffic_assistant()


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":
    main()
