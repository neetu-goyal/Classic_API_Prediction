
import streamlit as st

from traffic_assistant.ai_service import generate_response


# ==========================================
# TRAFFIC ASSISTANT
# ==========================================

def render_traffic_assistant():

    st.subheader("🤖 TrafficSense AI Assistant")

    st.caption(
        "Ask questions about traffic, routes, ride fares, "
        "travel planning and mobility."
    )

    # Initialize chat history
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Initialize route context
    if "route_context" not in st.session_state:
        st.session_state.route_context = None

    # New chat button
    col1, col2 = st.columns([4, 1])

    with col2:

        if st.button("🗑️ New Chat", use_container_width=True):
            
            st.session_state.chat_history = []
            st.session_state.route_context = None
            st.rerun()

    st.markdown("---")

    # Welcome message
    if not st.session_state.chat_history:

        with st.chat_message("assistant"):

            st.markdown(
                """
                Hello! 👋 I'm **TrafficSense AI**.

                I can help you with:

                - 🚦 Traffic information and predictions
                - 🗺️ Route planning and estimated travel time
                - 🚕 Ride fare estimation
                - 📍 Pickup and drop information
                - 🚗 General mobility questions
                - 🛠️ Help with TrafficSense project features

                **How can I help you today?**
                """
            )

    # Display previous messages
    for message in st.session_state.chat_history:

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

    # User input
    prompt = st.chat_input(
        "Ask TrafficSense AI anything..."
    )

    if prompt:

        # Save user message
        st.session_state.chat_history.append({
            "role": "user",
            "content": prompt
        })

        with st.chat_message("user"):

            st.markdown(prompt)

        # Generate assistant response
        with st.chat_message("assistant"):

            with st.spinner("Thinking..."):

                answer = generate_response(
                    messages=st.session_state.chat_history,
                    route_context=st.session_state.route_context
                )

                st.markdown(answer)

        # Save assistant response
        st.session_state.chat_history.append({
            "role": "assistant",
            "content": answer
        })
