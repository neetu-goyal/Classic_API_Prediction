
import streamlit as st

from traffic_assistant.ai_service import generate_response


def render_traffic_assistant():

    st.subheader("AI Traffic Assistant")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    if "route_context" not in st.session_state:
        st.session_state.route_context = None

    if st.button("New Chat"):
        st.session_state.chat_history = []
        st.rerun()

    for message in st.session_state.chat_history:

        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input("Ask anything about traffic or routes...")

    if prompt:

        st.session_state.chat_history.append({
            "role": "user",
            "content": prompt
        })

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):

            with st.spinner("AI is thinking..."):

                answer = generate_response(
                    st.session_state.chat_history,
                    st.session_state.route_context
                )

                st.markdown(answer)

        st.session_state.chat_history.append({
            "role": "assistant",
            "content": answer
        })
