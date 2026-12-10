
import streamlit as st

from urllib.parse import urlencode

from app.routers.route_service import get_route_details

from app.services.booking_service import (
    calculate_fare,
    estimate_driver_arrival,
    create_booking
)


def render_mobility_components():

    st.header("Smart Mobility & Ride Booking")

    if "route_result" not in st.session_state:
        st.session_state.route_result = None

    if "booking_history" not in st.session_state:
        st.session_state.booking_history = []

    route_tab, booking_tab, history_tab = st.tabs([
        "Route Planner",
        "Ride Booking",
        "Booking History"
    ])

    # ROUTE PLANNER

    with route_tab:

        st.subheader("Find Your Route")

        with st.form("route_search_form"):

            pickup = st.text_input(
                "Pickup Location",
                placeholder="Example: Poata, Jodhpur, Rajasthan"
            )

            drop = st.text_input(
                "Drop Location",
                placeholder="Example: AIIMS, Jodhpur, Rajasthan"
            )

            search_route = st.form_submit_button(
                "Calculate Route",
                use_container_width=True
            )

        if search_route:

            st.session_state.route_result = None

            if not pickup.strip() or not drop.strip():

                st.warning("Enter pickup and drop location.")

            else:

                with st.spinner("Calculating route..."):

                    try:

                        result = get_route_details(pickup, drop)

                        st.session_state.route_result = result

                    except Exception as error:

                        st.error(f"Route Error: {error}")

        result = st.session_state.route_result

        if result:

            st.divider()

            st.subheader("Route Information")

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Distance",
                f"{result['distance_km']} km"
            )

            col2.metric(
                "Travel Time",
                f"{result['travel_time_min']} min"
            )

            col3.metric(
                "Traffic Delay",
                f"{result['traffic_delay_min']} min"
            )

            st.write("Pickup:", result["pickup"])
            st.write("Drop:", result["drop"])

            st.write(
                "Traffic Level:",
                result["traffic_level"]
            )

            st.write(
                "Normal Travel Time:",
                result["normal_time_min"],
                "minutes"
            )

            map_query = urlencode({
                "api": "1",
                "origin": result["pickup"],
                "destination": result["drop"],
                "travelmode": "driving"
            })

            map_url = (
                "https://www.google.com/maps/dir/?"
                + map_query
            )

            st.link_button(
                "Open Route in Google Maps",
                map_url
            )

    # RIDE BOOKING

    with booking_tab:

        st.subheader("Book Your Ride")

        result = st.session_state.route_result

        if not result:

            st.info(
                "First calculate your route in Route Planner."
            )

        else:

            st.write("Pickup:", result["pickup"])
            st.write("Drop:", result["drop"])

            vehicle = st.selectbox(
                "Select Vehicle",
                ["Bike", "Auto", "Mini Car", "Sedan", "SUV"]
            )

            payment_method = st.selectbox(
                "Payment Method",
                ["Cash", "UPI", "Debit/Credit Card"]
            )

            fare = calculate_fare(
                vehicle,
                result["distance_km"],
                result["travel_time_min"]
            )

            st.divider()

            st.subheader("Fare Breakdown")

            st.write(
                f"Base Fare: ₹{fare['base_fare']:.2f}"
            )

            st.write(
                f"Distance Charge: ₹{fare['distance_charge']:.2f}"
            )

            st.write(
                f"Time Charge: ₹{fare['time_charge']:.2f}"
            )

            st.metric(
                "Estimated Total Fare",
                f"₹{fare['total_fare']:.2f}"
            )

            driver_eta = estimate_driver_arrival(vehicle)

            st.caption(
                f"Demo driver arrival estimate: {driver_eta} minutes. "
                "Actual driver GPS is not connected."
            )

            st.warning(
                "Demo booking only. Real payment is not connected."
            )

            if st.button(
                "Create Demo Booking",
                use_container_width=True
            ):

                booking = create_booking(
                    pickup=result["pickup"],
                    drop=result["drop"],
                    vehicle=vehicle,
                    fare=fare["total_fare"],
                    payment_method=payment_method
                )

                st.session_state.booking_history.append(booking)

                st.success("Demo booking created!")

                st.write(
                    "Booking ID:",
                    booking["booking_id"]
                )

                st.write(
                    "Payment Status:",
                    booking["payment_status"]
                )

    # BOOKING HISTORY

    with history_tab:

        st.subheader("Booking History")

        history = st.session_state.booking_history

        if history:

            st.dataframe(
                history,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info("No bookings available.")
