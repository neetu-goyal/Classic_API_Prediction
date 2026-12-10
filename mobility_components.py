
import streamlit as st
from urllib.parse import quote

from app.routers.route_service import get_route_details

from app.services.booking_service import (
    calculate_fare,
    estimate_driver_arrival,
    create_booking
)


# ==============================================
# SAFE NUMBER CONVERSION
# ==============================================

def safe_float(value, default=0.0):

    try:
        if value is None or value == "":
            return default

        return float(value)

    except (ValueError, TypeError):
        return default


# ==============================================
# MAIN MOBILITY COMPONENT
# ==============================================

def render_mobility_components():

    st.header("🚗 Smart Mobility & Ride Booking")

    # SESSION STATE

    if "route_result" not in st.session_state:
        st.session_state.route_result = None

    if "route_context" not in st.session_state:
        st.session_state.route_context = None

    if "booking_history" not in st.session_state:
        st.session_state.booking_history = []

    # TABS

    route_tab, booking_tab, history_tab = st.tabs([
        "🗺️ Route Planner",
        "🚕 Ride Booking",
        "📋 Booking History"
    ])

    # ==============================================
    # TAB 1: ROUTE PLANNER
    # ==============================================

    with route_tab:

        st.subheader("Find Your Route")

        st.caption(
            "Search locations across India using "
            "OpenStreetMap and OSRM."
        )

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

            if not pickup.strip() or not drop.strip():

                st.warning(
                    "Please enter both pickup and drop locations."
                )

            else:

                st.session_state.route_result = None
                st.session_state.route_context = None

                with st.spinner(
                    "Finding locations and calculating route..."
                ):

                    try:

                        result = get_route_details(
                            pickup.strip(),
                            drop.strip()
                        )

                        if not result:

                            st.error(
                                "Route could not be calculated."
                            )

                        else:

                            st.session_state.route_result = result
                            st.session_state.route_context = result

                            st.success(
                                "Route calculated successfully!"
                            )

                    except Exception as error:

                        st.error(f"Route Error: {error}")

        # DISPLAY ROUTE

        result = st.session_state.route_result

        if result:

            st.divider()

            st.subheader("📍 Route Information")

            # SAFE VALUES

            distance = safe_float(
                result.get("distance_km")
            )

            travel_time = safe_float(
                result.get("travel_time_min")
            )

            normal_time = safe_float(
                result.get("normal_time_min"),
                travel_time
            )

            traffic_delay = safe_float(
                result.get("traffic_delay_min")
            )

            traffic_level = (
                result.get("traffic_level")
                or "Not available"
            )

            # METRICS

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Road Distance",
                f"{distance:.2f} km"
            )

            col2.metric(
                "Estimated Travel Time",
                f"{travel_time:.0f} min"
            )

            col3.metric(
                "Estimated Traffic Delay",
                f"{traffic_delay:.0f} min"
            )

            st.divider()

            # ROUTE DETAILS

            st.write(
                "**Pickup:**",
                result.get("pickup") or "Not available"
            )

            st.write(
                "**Drop:**",
                result.get("drop") or "Not available"
            )

            st.write(
                "**Traffic Level:**",
                traffic_level
            )

            st.write(
                "**Normal Travel Time:**",
                f"{normal_time:.0f} minutes"
            )

            # TRAFFIC INFORMATION

            st.info(
                "OSRM provides road distance and estimated route "
                "duration. Traffic delay and traffic level are "
                "estimates, not verified live traffic data."
            )

            st.caption(
                "Map data © OpenStreetMap contributors."
            )

            # OPENSTREETMAP LINK

            pickup_text = result.get("pickup") or ""
            drop_text = result.get("drop") or ""

            osm_query = quote(
                f"{pickup_text} to {drop_text}"
            )

            osm_url = (
                "https://www.openstreetmap.org/search?"
                f"query={osm_query}"
            )

            st.link_button(
                "Open in OpenStreetMap",
                osm_url,
                use_container_width=True
            )

    # ==============================================
    # TAB 2: RIDE BOOKING
    # ==============================================

    with booking_tab:

        st.subheader("🚕 Book Your Ride")

        result = st.session_state.route_result

        if not result:

            st.info(
                "First calculate your pickup and drop route."
            )

        else:

            # SAFE VALUES

            distance = safe_float(
                result.get("distance_km")
            )

            travel_time = safe_float(
                result.get("travel_time_min")
            )

            st.write(
                "**Pickup:**",
                result.get("pickup") or "Not available"
            )

            st.write(
                "**Drop:**",
                result.get("drop") or "Not available"
            )

            st.write(
                "**Distance:**",
                f"{distance:.2f} km"
            )

            st.write(
                "**Estimated Travel Time:**",
                f"{travel_time:.0f} minutes"
            )

            st.divider()

            # VEHICLE SELECTION

            vehicle = st.selectbox(
                "Select Vehicle",
                [
                    "Bike",
                    "Auto",
                    "Mini Car",
                    "Sedan",
                    "SUV"
                ]
            )

            # PAYMENT SELECTION

            payment_method = st.selectbox(
                "Select Payment Method",
                [
                    "Cash",
                    "UPI",
                    "Debit/Credit Card"
                ]
            )

            # FARE CALCULATION

            try:

                fare = calculate_fare(
                    vehicle,
                    distance,
                    travel_time
                )

                st.divider()

                st.subheader("💰 Fare Breakdown")

                col1, col2 = st.columns(2)

                with col1:

                    st.write(
                        f"Base Fare: ₹{fare['base_fare']:.2f}"
                    )

                    st.write(
                        f"Distance Charge: "
                        f"₹{fare['distance_charge']:.2f}"
                    )

                    st.write(
                        f"Time Charge: "
                        f"₹{fare['time_charge']:.2f}"
                    )

                with col2:

                    st.metric(
                        "Estimated Total Fare",
                        f"₹{fare['total_fare']:.2f}"
                    )

                # DRIVER ETA

                driver_eta = estimate_driver_arrival(
                    vehicle
                )

                st.info(
                    f"🚘 Estimated driver arrival: "
                    f"{driver_eta} minutes"
                )

                st.caption(
                    "This is a demo estimate. Live driver GPS "
                    "tracking is not connected."
                )

                # PAYMENT STATUS

                st.warning(
                    "Demo booking only. Actual UPI/card payment "
                    "gateway is not connected."
                )

                # CREATE BOOKING

                if st.button(
                    "Create Demo Booking",
                    use_container_width=True
                ):

                    booking = create_booking(
                        pickup=result.get("pickup") or "",
                        drop=result.get("drop") or "",
                        vehicle=vehicle,
                        fare=fare["total_fare"],
                        payment_method=payment_method
                    )

                    st.session_state.booking_history.append(
                        booking
                    )

                    st.success(
                        "Booking created successfully!"
                    )

                    st.write(
                        "**Booking ID:**",
                        booking["booking_id"]
                    )

                    st.write(
                        "**Vehicle:**",
                        booking["vehicle"]
                    )

                    st.write(
                        "**Payment Method:**",
                        booking["payment_method"]
                    )

                    st.write(
                        "**Payment Status:**",
                        booking["payment_status"]
                    )

            except Exception as error:

                st.error(
                    f"Fare or Booking Error: {error}"
                )

    # ==============================================
    # TAB 3: BOOKING HISTORY
    # ==============================================

    with history_tab:

        st.subheader("📋 Booking History")

        history = st.session_state.booking_history

        if history:

            st.dataframe(
                history,
                use_container_width=True,
                hide_index=True
            )

            total_bookings = len(history)

            total_revenue = sum(
                safe_float(item.get("fare"))
                for item in history
            )

            col1, col2 = st.columns(2)

            col1.metric(
                "Total Bookings",
                total_bookings
            )

            col2.metric(
                "Total Booking Value",
                f"₹{total_revenue:.2f}"
            )

        else:

            st.info(
                "No bookings available yet."
            )
