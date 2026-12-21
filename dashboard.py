
import streamlit as st
import pandas as pd
import plotly.express as px


from datetime import datetime

from app.services.receipt_service import generate_booking_receipt

from app.services.booking_storage import (
    save_booking,
    get_booking_history,
    cancel_booking,
    complete_booking
)

from app.services.booking_service import (
    calculate_fare,
    create_booking,
    estimate_driver_arrival
)

from api_client import (
    check_api_health,
    get_dataset_overview,
    get_junction_analytics,
    get_hourly_analytics,
    get_traffic_prediction
)

from map_component import render_route_map

from app.routers.route_service import (
    get_route_details,
    search_location_options
)


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="TrafficSense AI",
    page_icon="🚦",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =========================================================
# CUSTOM CSS
# =========================================================

st.markdown("""
<style>

.main {
    background-color: #f7f9fc;
}

.block-container {
    padding-top: 1.5rem;
    padding-bottom: 2rem;
}

[data-testid="stSidebar"] {
    background-color: #111827;
}

[data-testid="stSidebar"] * {
    color: white;
}

.metric-card {
    background: white;
    padding: 18px;
    border-radius: 12px;
    border: 1px solid #e5e7eb;
    box-shadow: 0 2px 8px rgba(0,0,0,0.04);
}

.section-heading {
    font-size: 23px;
    font-weight: 700;
    color: #172554;
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def extract_data(response):

    if isinstance(response, dict):
        return response.get("data", response)

    return response


def show_metric(label, value):

    st.metric(
        label=label,
        value=value
    )


def safe_number(value, default=0.0):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def get_booking_fare(booking):
    fare = booking.get("fare", {})
    if isinstance(fare, dict):
        return fare
    if isinstance(fare, (int, float, str)):
        return {"total_fare": safe_number(fare)}
    return {}


def get_total_fare(booking):
    return safe_number(get_booking_fare(booking).get("total_fare", 0))


def location_signature(location):
    if not isinstance(location, dict):
        return None
    return (
        safe_number(location.get("lat")),
        safe_number(location.get("lon"))
    )


# =========================================================
# HEADER
# =========================================================

def render_header():

    st.title("🚦 TrafficSense AI")

    st.caption(
        "AI-Powered Traffic Prediction, Traffic Analytics "
        "and Smart Mobility Platform"
    )

    st.divider()


# =========================================================
# API STATUS
# =========================================================

def render_api_status():

    try:

        health = check_api_health()

        if isinstance(health, dict) and health.get("success"):

            st.sidebar.success("API Connected")

        else:

            st.sidebar.error("API Connection Issue")

    except Exception:

        st.sidebar.error("API Offline")


# =========================================================
# TRAFFIC OVERVIEW
# =========================================================

def render_traffic_overview():

    st.header("📊 Traffic Overview")

    try:

        response = get_dataset_overview()
        overview = extract_data(response)

        if not isinstance(overview, dict):

            st.error("Invalid overview API response.")
            return

        col1, col2, col3 = st.columns(3)

        with col1:

            show_metric(
                "Total Records",
                overview.get("total_records", 0)
            )

        with col2:

            show_metric(
                "Total Junctions",
                overview.get("total_junctions", 0)
            )

        with col3:

            show_metric(
                "Total Vehicles",
                overview.get("total_vehicles", 0)
            )

        col4, col5, col6 = st.columns(3)

        with col4:

            show_metric(
                "Average Vehicles",
                round(
                    float(overview.get("average_vehicles", 0)),
                    2
                )
            )

        with col5:

            show_metric(
                "Maximum Vehicles",
                overview.get("maximum_vehicles", 0)
            )

        with col6:

            show_metric(
                "Minimum Vehicles",
                overview.get("minimum_vehicles", 0)
            )

    except Exception as e:

        st.error(f"Unable to load traffic overview: {e}")

    st.divider()

    st.subheader("Junction-wise Traffic Analytics")

    try:

        response = get_junction_analytics()
        junction_data = extract_data(response)

        if isinstance(junction_data, list):

            df = pd.DataFrame(junction_data)

        elif isinstance(junction_data, dict):

            df = pd.DataFrame(junction_data)

        else:

            df = pd.DataFrame()

        if not df.empty:

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )

            if "Junction" in df.columns and "mean" in df.columns:

                fig = px.bar(
                    df,
                    x="Junction",
                    y="mean",
                    title="Average Vehicles by Junction",
                    labels={
                        "Junction": "Junction",
                        "mean": "Average Vehicles"
                    }
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

        else:

            st.info("No junction analytics available.")

    except Exception as e:

        st.error(f"Junction analytics error: {e}")

    st.divider()

    st.subheader("Hourly Traffic Pattern")

    try:

        response = get_hourly_analytics()
        hourly_data = extract_data(response)

        if isinstance(hourly_data, list):

            hourly_df = pd.DataFrame(hourly_data)

        elif isinstance(hourly_data, dict):

            hourly_df = pd.DataFrame(hourly_data)

        else:

            hourly_df = pd.DataFrame()

        if not hourly_df.empty:

            st.dataframe(
                hourly_df,
                use_container_width=True,
                hide_index=True
            )

            if (
                "Hour" in hourly_df.columns
                and "Vehicles" in hourly_df.columns
            ):

                fig = px.line(
                    hourly_df,
                    x="Hour",
                    y="Vehicles",
                    markers=True,
                    title="Hourly Vehicle Trend"
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

        else:

            st.info("No hourly traffic data available.")

    except Exception as e:

        st.error(f"Hourly analytics error: {e}")


# =========================================================
# TRAFFIC PREDICTION
# =========================================================

def render_traffic_prediction():

    st.header("🤖 AI Traffic Prediction")

    st.write(
        "Generate historical-data-based traffic predictions "
        "for supported junctions."
    )

    col1, col2 = st.columns(2)

    with col1:

        junction = st.selectbox(
            "Select Junction",
            [1, 2, 3, 4]
        )

    with col2:

        target_date = st.date_input(
            "Select Date",
            value=datetime.now().date()
        )

        target_time = st.time_input(
            "Select Time",
            value=datetime.now().time().replace(
                second=0,
                microsecond=0
            )
        )

    if st.button(
        "Generate Traffic Prediction",
        type="primary"
    ):

        target_datetime = datetime.combine(
            target_date,
            target_time
        )

        try:

            response = get_traffic_prediction(
                junction,
                target_datetime
            )

            data = extract_data(response)

            if not isinstance(data, dict):

                st.error("Invalid prediction response.")
                return

            if (
                isinstance(response, dict)
                and response.get("success") is False
            ):

                st.error(
                    response.get(
                        "message",
                        "Prediction failed."
                    )
                )
                return

            predicted = float(
                data.get("predicted_vehicles", 0)
            )

            rolling_mean = float(
                data.get("rolling_mean", 0)
            )

            traffic_level = data.get(
                "traffic_level",
                "Unknown"
            )

            st.divider()

            st.subheader("Prediction Result")

            c1, c2, c3 = st.columns(3)

            with c1:

                st.metric(
                    "Predicted Vehicles",
                    round(predicted, 2)
                )

            with c2:

                st.metric(
                    "Rolling Mean",
                    round(rolling_mean, 2)
                )

            with c3:

                st.metric(
                    "Traffic Level",
                    traffic_level
                )

            if traffic_level == "High":

                st.error(
                    "High traffic predicted. "
                    "Consider monitoring this junction."
                )

            elif traffic_level == "Moderate":

                st.warning("Moderate traffic predicted.")

            elif traffic_level == "Low":

                st.success("Low traffic predicted.")

            st.info(
                data.get(
                    "traffic_recommendation",
                    "Prediction is based on historical traffic data."
                )
            )

            st.caption(
                f"Data type: {data.get('data_type', 'Historical-data-based estimate')}"
            )

            st.caption(
                f"Last training data: {data.get('last_training_data', 'Not available')}"
            )

        except Exception as e:

            st.error(f"Prediction error: {e}")


# =========================================================
# JUNCTION COMPARISON
# =========================================================

def render_junction_comparison():

    st.header("📍 Junction-wise Traffic Comparison")

    selected_date = st.date_input(
        "Select Comparison Date",
        value=datetime.now().date(),
        key="comparison_date"
    )

    selected_time = st.time_input(
        "Select Comparison Time",
        value=datetime.now().time().replace(
            second=0,
            microsecond=0
        ),
        key="comparison_time"
    )

    if st.button(
        "Compare All Junctions",
        type="primary"
    ):

        target_datetime = datetime.combine(
            selected_date,
            selected_time
        )

        comparison_results = []

        progress = st.progress(0)

        for index, junction in enumerate([1, 2, 3, 4]):

            try:

                response = get_traffic_prediction(
                    junction,
                    target_datetime
                )

                data = extract_data(response)

                if not isinstance(data, dict):

                    raise ValueError("Invalid API response")

                if (
                    isinstance(response, dict)
                    and response.get("success") is False
                ):

                    raise ValueError(
                        response.get(
                            "message",
                            "Prediction failed"
                        )
                    )

                comparison_results.append({
                    "Junction": junction,
                    "Predicted Vehicles": float(
                        data.get("predicted_vehicles", 0)
                    ),
                    "Rolling Mean": float(
                        data.get("rolling_mean", 0)
                    ),
                    "Traffic Level": data.get(
                        "traffic_level",
                        "Unknown"
                    )
                })

            except Exception as e:

                st.warning(f"Junction {junction}: {e}")

            progress.progress((index + 1) / 4)

        st.session_state["junction_comparison"] = comparison_results

    results = st.session_state.get(
        "junction_comparison",
        []
    )

    if results:

        df = pd.DataFrame(results)

        st.divider()

        st.subheader("Comparison Results")

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        fig = px.bar(
            df,
            x="Junction",
            y="Predicted Vehicles",
            color="Traffic Level",
            title="Predicted Vehicles by Junction",
            text_auto=".2f"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        highest = df.loc[
            df["Predicted Vehicles"].idxmax()
        ]

        st.warning(
            f"Highest predicted traffic: Junction "
            f"{int(highest['Junction'])} "
            f"({highest['Predicted Vehicles']:.2f} vehicles)"
        )

    else:

        st.info(
            "Click Compare All Junctions to generate comparison."
        )


# =========================================================
# TRAFFIC RISK ANALYSIS
# =========================================================

def render_traffic_risk_analysis():

    st.header("⚠️ Traffic Risk Analysis")

    results = st.session_state.get(
        "junction_comparison",
        []
    )

    if not results:

        st.warning(
            "Please run Junction Comparison first."
        )

        return

    df = pd.DataFrame(results)

    if df.empty:

        st.warning("No comparison data available.")
        return

    df = df.sort_values(
        by="Predicted Vehicles",
        ascending=False
    ).reset_index(drop=True)

    st.subheader("Traffic Risk Ranking")

    highest = df.iloc[0]

    col1, col2 = st.columns(2)

    with col1:

        st.metric(
            "Highest Risk Junction",
            f"Junction {int(highest['Junction'])}"
        )

    with col2:

        st.metric(
            "Predicted Vehicles",
            round(highest["Predicted Vehicles"], 2)
        )

    st.divider()

    st.subheader("Junction Risk Ranking")

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )

    fig = px.bar(
        df,
        x="Junction",
        y="Predicted Vehicles",
        color="Traffic Level",
        title="Traffic Risk by Junction",
        text_auto=".2f"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Risk Recommendations")

    for _, row in df.iterrows():

        junction = int(row["Junction"])
        level = row["Traffic Level"]
        vehicles = row["Predicted Vehicles"]

        if level == "High":

            st.error(
                f"Junction {junction}: High traffic risk "
                f"({vehicles:.2f} predicted vehicles)."
            )

        elif level == "Moderate":

            st.warning(
                f"Junction {junction}: Moderate traffic "
                f"({vehicles:.2f} predicted vehicles)."
            )

        else:

            st.success(
                f"Junction {junction}: Low traffic "
                f"({vehicles:.2f} predicted vehicles)."
            )

from datetime import datetime, timedelta


def is_duplicate_booking(pickup, drop, vehicle):

    bookings = get_booking_history()

    current_time = datetime.now().astimezone()

    for booking in bookings:

        if booking.get("booking_status") not in [
            "Confirmed",
            "Demo Booking Created"
        ]:
            continue

        if (
            booking.get("pickup") == pickup
            and booking.get("drop") == drop
            and booking.get("vehicle") == vehicle
        ):

            created_at = booking.get("created_at")

            if not created_at:
                continue

            try:
                booking_time = datetime.fromisoformat(created_at)

                if (
                    current_time - booking_time
                ) <= timedelta(minutes=5):
                    return True

            except (ValueError, TypeError):
                continue

    return False

# =========================================================
# AI JOURNEY SIMULATION
# =========================================================

def render_ai_journey_simulation(
    distance_km,
    duration_min,
    selected_vehicle,
    member_count
):

    st.divider()

    st.subheader("🤖 AI Journey Simulation")

    st.caption(
        "Simulate your journey before confirming your ride."
    )

    # Estimated Arrival Time
    from datetime import datetime, timedelta

    departure_time = datetime.now()

    estimated_arrival = departure_time + timedelta(
        minutes=duration_min
    )

    # Estimated Fare
    estimated_fare = calculate_fare(
        selected_vehicle,
        distance_km,
        duration_min,
        member_count
    )

    if isinstance(estimated_fare, dict):
        total_fare = float(
            estimated_fare.get("total_fare", 0)
        )
    else:
        total_fare = float(estimated_fare)

    # Traffic Prediction
    traffic_level = "Moderate"

    try:
        traffic_level = get_traffic_prediction(
            1,
            departure_time
        )

    except Exception:
        traffic_level = "Prediction Unavailable"

    # Delay Risk (initial estimate)
    delay_risk = "Moderate"

    if traffic_level == "High":
        delay_risk = "High"

    elif traffic_level == "Low":
        delay_risk = "Low"

    # Display Simulation
    st.markdown("### 📊 Journey Prediction")

    col1, col2 = st.columns(2)

    with col1:
        st.metric(
            "Estimated Journey Duration",
            f"{duration_min:.0f} minutes"
        )

        st.metric(
            "Expected Fare",
            f"₹{total_fare:.2f}"
        )

        st.metric(
            "Predicted Traffic Level",
            str(traffic_level)
        )

    with col2:
        st.metric(
            "Traffic Delay Risk",
            delay_risk
        )

        st.metric(
            "Estimated Arrival Time",
            estimated_arrival.strftime("%I:%M %p")
        )

    st.info(
        "AI simulation uses estimated route information "
        "and historical traffic predictions. "
        "It does not represent verified live traffic."
    )


# =========================================================
# VEHICLE OPTIONS AND FARE COMPARISON
# =========================================================

def render_vehicle_options(distance_km, duration_min, member_count):

    VEHICLE_CAPACITY = {
        "Bike": 1,
        "Auto": 3,
        "Mini Car": 4,
        "Sedan": 4,
        "SUV": 6
    }

    available_vehicles = {
        vehicle: capacity
        for vehicle, capacity in VEHICLE_CAPACITY.items()
        if member_count <= capacity
    }

    st.subheader("🚗 Available Vehicle Options")

    st.caption(
        "Compare estimated fares for all available vehicles."
    )

    vehicles = list(available_vehicles.keys())

    if not vehicles:
        st.warning("No suitable vehicle available.")
        return

    vehicle_fares = {}

    # Calculate fare for every available vehicle
    for vehicle in vehicles:

        try:
            fare = calculate_fare(
                vehicle,
                distance_km,
                duration_min
            )

            if not isinstance(fare, dict):
                raise ValueError("Invalid fare response.")

            vehicle_fares[vehicle] = fare

        except Exception as e:
            st.error(
                f"{vehicle} fare calculation failed: {e}"
            )
            return

    # -----------------------------------------------------
    # FARE COMPARISON
    # -----------------------------------------------------

    st.subheader("💰 Compare Vehicle Fares")

    columns = st.columns(len(vehicles))

    for index, vehicle in enumerate(vehicles):

        fare = vehicle_fares[vehicle]

        total_fare = float(fare.get("total_fare", 0))

        with columns[index]:

            st.markdown(f"### {vehicle}")

            st.metric(
                "Estimated Fare",
                f"₹{total_fare:.2f}"
            )

            st.caption(
                f"Capacity: {available_vehicles[vehicle]} passengers"
            )

    st.divider()

    # -----------------------------------------------------
    # VEHICLE SELECTION
    # -----------------------------------------------------

    st.subheader("Select Your Vehicle")

    selected_vehicle = st.radio(
        "Choose one vehicle",
        vehicles,
        horizontal=True,
        key="selected_vehicle"
    )

    selected_fare = vehicle_fares[selected_vehicle]
    


    # -----------------------------------------------------
    # AI JOURNEY SIMULATION
    # -----------------------------------------------------

    st.divider()
    st.subheader("🤖 AI Journey Simulation")

    st.caption(
        "Estimate your journey using the selected route, vehicle fare "
        "and historical traffic prediction."
    )

    from datetime import datetime, timedelta

    col1, col2 = st.columns(2)

    with col1:
        simulation_junction = st.selectbox(
            "Select Reference Junction",
            [1, 2, 3, 4],
            key="simulation_junction"
        )

    with col2:
        simulation_date = st.date_input(
            "Expected Departure Date",
            value=datetime.now().date(),
            key="simulation_date"
        )

    simulation_time = st.time_input(
        "Expected Departure Time",
        value=datetime.now().time().replace(
            second=0,
            microsecond=0
        ),
        key="simulation_time"
    )

    if st.button(
        "🚀 Run AI Journey Simulation",
        type="primary",
        use_container_width=True,
        key="run_journey_simulation"
    ):

        target_datetime = datetime.combine(
            simulation_date,
            simulation_time
        )

        try:
            with st.spinner(
                "Analyzing historical traffic patterns..."
            ):

                response = get_traffic_prediction(
                    simulation_junction,
                    target_datetime
                )

                data = extract_data(response)

                if (
                    isinstance(response, dict)
                    and response.get("success") is False
                ):
                    st.error(
                        response.get(
                            "message",
                            "Traffic prediction failed."
                        )
                    )

                elif not isinstance(data, dict):
                    st.error("Invalid traffic prediction response.")

                else:
                    predicted_vehicles = float(
                        data.get("predicted_vehicles", 0) or 0
                    )

                    rolling_mean = float(
                        data.get("rolling_mean", 0) or 0
                    )

                    traffic_level = str(
                        data.get("traffic_level", "Unknown")
                    ).strip()

                    total_fare = float(
                        selected_fare.get("total_fare", 0) or 0
                    )

                    estimated_arrival = (
                        target_datetime
                        + timedelta(minutes=float(duration_min))
                    )

                    # Traffic risk from model's traffic classification
                    if traffic_level.lower() == "high":
                        delay_risk = "High"
                        risk_message = (
                            "High traffic is predicted at the selected "
                            "reference junction. Consider another departure time."
                        )

                    elif traffic_level.lower() == "moderate":
                        delay_risk = "Moderate"
                        risk_message = (
                            "Moderate traffic is predicted. "
                            "Allow some extra travel time."
                        )

                    elif traffic_level.lower() == "low":
                        delay_risk = "Low"
                        risk_message = (
                            "Low traffic is predicted at the selected "
                            "reference junction."
                        )

                    else:
                        delay_risk = "Unavailable"
                        risk_message = (
                            "Traffic delay risk could not be determined."
                        )

                    st.divider()
                    st.subheader("📊 Journey Simulation Results")

                    c1, c2, c3 = st.columns(3)

                    c1.metric(
                        "Journey Duration",
                        f"{duration_min:.0f} min"
                    )

                    c2.metric(
                        "Expected Fare",
                        f"₹{total_fare:.2f}"
                    )

                    c3.metric(
                        "Estimated Arrival",
                        estimated_arrival.strftime("%I:%M %p")
                    )

                    c4, c5, c6 = st.columns(3)

                    c4.metric(
                        "Predicted Vehicles",
                        f"{predicted_vehicles:.2f}"
                    )

                    c5.metric(
                        "Traffic Level",
                        traffic_level
                    )

                    c6.metric(
                        "Traffic Delay Risk",
                        delay_risk
                    )

                    st.info(risk_message)

                    st.caption(
                        f"Reference Junction: {simulation_junction}"
                    )

                    st.caption(
                        f"Historical Rolling Mean: {rolling_mean:.2f}"
                    )

                    st.success(
                        "AI Journey Simulation completed successfully."
                    )

                    st.warning(
                        "Traffic prediction represents historical patterns "
                        "for the selected reference junction, not verified "
                        "live traffic or a prediction for the entire route. "
                        "Arrival time uses the calculated route duration."
                    )

                    st.info(
                        data.get(
                            "traffic_recommendation",
                            "Choose a departure time according to the "
                            "historical traffic estimate."
                        )
                    )

        except Exception as e:
            st.error(
                f"Journey simulation error: {e}"
            )

    # -----------------------------------------------------
    # FARE BREAKDOWN
    # -----------------------------------------------------

    st.divider()

    st.subheader(
        f"💰 {selected_vehicle} Fare Breakdown"
    )

    base_fare = float(selected_fare.get("base_fare", 0))
    distance_charge = float(selected_fare.get("distance_charge", 0))
    time_charge = float(selected_fare.get("time_charge", 0))
    total_fare = float(selected_fare.get("total_fare", 0))

    col1, col2, col3 = st.columns(3)

    col1.metric("Distance", f"{distance_km:.2f} km")
    col2.metric("Duration", f"{duration_min:.0f} min")
    col3.metric("Passengers", member_count)

    st.write("Base Fare:", f"₹{base_fare:.2f}")
    st.write("Distance Charge:", f"₹{distance_charge:.2f}")
    st.write("Time Charge:", f"₹{time_charge:.2f}")

    st.divider()

    st.title(
        f"Total Estimated Fare: ₹{total_fare:.2f}"
    )

    # -----------------------------------------------------
    # PAYMENT SELECTION
    # -----------------------------------------------------

    st.subheader("💳 Payment Method")

    payment_method = st.radio(
        "Choose payment method",
        ["Cash", "UPI", "Card"],
        horizontal=True,
        key="payment_method"
    )

    st.caption(
        "Demo payment selection. No actual payment is processed."
    )

    # -----------------------------------------------------
    # CONFIRM BOOKING
    # -----------------------------------------------------

    st.divider()

    if st.button(
        "🎫 Confirm Ride",
        type="primary",
        use_container_width=True
    ):

        pickup = st.session_state.get("selected_pickup")
        drop = st.session_state.get("selected_drop")

        if not pickup or not drop:
            st.error(
                "Please select both pickup and drop locations."
            )

        else:

            try:

                pickup_name = pickup.get(
                    "display_name",
                    pickup.get("name", "Unknown Pickup")
                )

                drop_name = drop.get(
                    "display_name",
                    drop.get("name", "Unknown Drop")
                )

                # Duplicate Booking Check
                if is_duplicate_booking(
                    pickup_name,
                    drop_name,
                    selected_vehicle
                ):

                    st.warning(
                        "A similar booking already exists within the last 5 minutes. "
                        "Please check Booking History."
                    )

                else:

                    booking = create_booking(
                        pickup=pickup_name,
                        drop=drop_name,
                        vehicle=selected_vehicle,
                        fare=selected_fare,
                        payment_method=payment_method
                    )

                    booking["distance_km"] = distance_km
                    booking["duration_min"] = duration_min
                    booking["member_count"] = member_count

                    save_booking(booking)

                    st.session_state["latest_booking"] = booking

                    st.success(
                        "Ride booking created successfully!"
                    )

            except Exception as e:

                st.error(f"Booking failed: {e}")
    # -----------------------------------------------------
    # BOOKING CONFIRMATION
    # -----------------------------------------------------

    if "latest_booking" in st.session_state:

        booking = st.session_state["latest_booking"]

        st.divider()

        st.subheader("✅ Booking Confirmation")

        col1, col2 = st.columns(2)

        with col1:

            st.write("**Booking ID:**", booking["booking_id"])
            st.write("**Pickup:**", booking["pickup"])
            st.write("**Drop:**", booking["drop"])
            st.write("**Vehicle:**", booking["vehicle"])

        with col2:

            st.write("**Passengers:**", booking["member_count"])
            st.write("**Distance:**", f"{booking['distance_km']:.2f} km")
            st.write("**Duration:**", f"{booking['duration_min']:.0f} minutes")
            st.write("**Total Fare:**", f"₹{booking['fare']['total_fare']:.2f}")

        st.info(
            f"Payment: {booking['payment_method']} | "
            f"Status: {booking['payment_status']}"
        )

    

# =========================================================
# BOOKING HISTORY
# =========================================================

def render_booking_history():

    st.header("📋 Booking History")

    bookings = get_booking_history()

    if not bookings:
        st.info("No bookings available yet.")
        return

    # -----------------------------------------------------
    # BOOKING SUMMARY
    # -----------------------------------------------------

    total_bookings = len(bookings)

    confirmed_bookings = sum(
        1 for booking in bookings
        if booking.get("booking_status") in [
            "Confirmed",
            "Demo Booking Created"
        ]
    )

    cancelled_bookings = sum(
        1 for booking in bookings
        if booking.get("booking_status") == "Cancelled"
    )

    completed_bookings = sum(
        1 for booking in bookings
        if booking.get("booking_status") == "Completed"
    )

    total_revenue = sum(
        get_total_fare(booking)
        for booking in bookings
        if booking.get("booking_status") == "Completed"
    )

    col1, col2, col3, col4, col5 = st.columns(5)

    col1.metric("Total Bookings", total_bookings)
    col2.metric("Confirmed", confirmed_bookings)
    col3.metric("Cancelled", cancelled_bookings)
    col4.metric("Completed", completed_bookings)
    col5.metric("Total Revenue", f"₹{total_revenue:,.2f}")

    st.divider()

    # -----------------------------------------------------
    # COMPLETED RIDES REVENUE
    # -----------------------------------------------------

    completed_rides = [
        booking for booking in bookings
        if booking.get("booking_status") == "Completed"
    ]

    if completed_rides:

        revenue_data = pd.DataFrame([
            {
                "Booking ID": booking.get("booking_id", "Unknown"),
                "Revenue": get_total_fare(booking)
            }
            for booking in completed_rides
        ])

        st.subheader("📊 Completed Rides Revenue")

        fig = px.bar(
            revenue_data,
            x="Booking ID",
            y="Revenue",
            text="Revenue",
            title="Revenue Per Completed Ride",
            labels={
                "Revenue": "Revenue (₹)",
                "Booking ID": "Booking ID"
            }
        )

        fig.update_traces(
            texttemplate="₹%{text:.2f}",
            textposition="outside"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    else:
        st.info("No completed rides available for revenue chart.")

    # -----------------------------------------------------
    # VEHICLE-WISE ANALYTICS
    # -----------------------------------------------------

    st.divider()
    st.subheader("🚘 Vehicle-wise Booking Analytics")

    vehicle_data = pd.DataFrame(bookings)

    if "vehicle" not in vehicle_data.columns:
        vehicle_data["vehicle"] = "Unknown"

    vehicle_data["vehicle"] = (
        vehicle_data["vehicle"]
        .fillna("Unknown")
        .astype(str)
    )

    vehicle_counts = (
        vehicle_data.groupby("vehicle")
        .size()
        .reset_index(name="Total Bookings")
    )

    fig_vehicle = px.bar(
        vehicle_counts,
        x="vehicle",
        y="Total Bookings",
        text="Total Bookings",
        title="Bookings by Vehicle",
        labels={
            "vehicle": "Vehicle Type",
            "Total Bookings": "Number of Bookings"
        }
    )

    fig_vehicle.update_traces(
        textposition="outside"
    )

    st.plotly_chart(
        fig_vehicle,
        use_container_width=True
    )

    # Vehicle revenue
    if completed_rides:

        vehicle_revenue = pd.DataFrame([
            {
                "vehicle": booking.get("vehicle", "Unknown"),
                "Revenue": get_total_fare(booking)
            }
            for booking in completed_rides
        ])

        vehicle_revenue["vehicle"] = (
            vehicle_revenue["vehicle"]
            .fillna("Unknown")
            .astype(str)
        )

        vehicle_revenue = (
            vehicle_revenue.groupby(
                "vehicle",
                as_index=False
            )["Revenue"].sum()
        )

        if vehicle_revenue["Revenue"].sum() > 0:

            fig_vehicle_revenue = px.pie(
                vehicle_revenue,
                names="vehicle",
                values="Revenue",
                title="Revenue Contribution by Vehicle",
                hole=0.4
            )

            st.plotly_chart(
                fig_vehicle_revenue,
                use_container_width=True
            )

        else:
            st.info("Completed rides have no recorded fare values.")

    # -----------------------------------------------------
    # BOOKING DATA EXPORT
    # -----------------------------------------------------

    st.divider()
    st.subheader("📥 Export Booking Data")

    export_data = []

    for booking in bookings:

        fare = get_booking_fare(booking)

        export_data.append({
            "Booking ID": booking.get("booking_id"),
            "Pickup": booking.get("pickup"),
            "Drop": booking.get("drop"),
            "Vehicle": booking.get("vehicle"),
            "Passengers": booking.get("member_count", 1),
            "Distance (KM)": booking.get("distance_km", 0),
            "Duration (Minutes)": booking.get("duration_min", 0),
            "Fare (₹)": fare.get("total_fare", 0),
            "Payment Method": booking.get("payment_method"),
            "Booking Status": booking.get("booking_status"),
            "Created At": booking.get("created_at", "N/A"),
            "Cancelled At": booking.get("cancelled_at", "N/A"),
            "Completed At": booking.get("completed_at", "N/A")
        })

    export_df = pd.DataFrame(export_data)

    csv_data = export_df.to_csv(
        index=False
    ).encode("utf-8-sig")

    st.download_button(
        label="⬇️ Download Booking History CSV",
        data=csv_data,
        file_name="TrafficSense_Booking_History.csv",
        mime="text/csv",
        use_container_width=True
    )

    # -----------------------------------------------------
    # BOOKING FILTERS
    # -----------------------------------------------------

    st.divider()
    st.subheader("🔎 Filter Bookings")

    col1, col2, col3 = st.columns(3)

    with col1:

        status_filter = st.selectbox(
            "Booking Status",
            [
                "All",
                "Confirmed",
                "Cancelled",
                "Completed"
            ],
            key="booking_status_filter"
        )

    with col2:

        vehicle_options = sorted({
            str(booking.get("vehicle") or "Unknown")
            for booking in bookings
        })

        vehicle_filter = st.selectbox(
            "Vehicle Type",
            ["All"] + vehicle_options,
            key="booking_vehicle_filter"
        )

    with col3:

        sort_order = st.selectbox(
            "Sort By Date",
            [
                "Latest First",
                "Oldest First"
            ],
            key="booking_sort_order"
        )

    # -----------------------------------------------------
    # APPLY STATUS FILTER
    # -----------------------------------------------------

    filtered_bookings = []

    for booking in bookings:

        booking_status = str(
            booking.get("booking_status", "Unknown")
        ).strip()

        if status_filter == "Confirmed":

            if booking_status not in [
                "Confirmed",
                "Demo Booking Created"
            ]:
                continue

        elif status_filter != "All":

            if booking_status != status_filter:
                continue

        filtered_bookings.append(booking)

    # -----------------------------------------------------
    # APPLY VEHICLE FILTER
    # -----------------------------------------------------

    if vehicle_filter != "All":

        filtered_bookings = [
            booking for booking in filtered_bookings
            if str(
                booking.get("vehicle") or "Unknown"
            ) == vehicle_filter
        ]

    # -----------------------------------------------------
    # SEARCH BOOKING
    # -----------------------------------------------------

    st.subheader("🔍 Search Booking History")

    search_query = st.text_input(
        "Search by Booking ID, Pickup, Drop or Vehicle",
        placeholder="Enter Booking ID or location...",
        key="booking_search_query"
    )

    if search_query.strip():

        search_text = search_query.strip().lower()

        filtered_bookings = [
            booking for booking in filtered_bookings
            if search_text in str(
                booking.get("booking_id", "")
            ).lower()
            or search_text in str(
                booking.get("pickup", "")
            ).lower()
            or search_text in str(
                booking.get("drop", "")
            ).lower()
            or search_text in str(
                booking.get("vehicle", "")
            ).lower()
        ]

    # -----------------------------------------------------
    # SORT BOOKINGS BY DATE
    # -----------------------------------------------------

    def get_booking_sort_date(booking):

        date_value = pd.to_datetime(
            booking.get("created_at"),
            errors="coerce",
            utc=True
        )

        if pd.isna(date_value):
            return pd.Timestamp.min.tz_localize("UTC")

        return date_value

    filtered_bookings = sorted(
        filtered_bookings,
        key=get_booking_sort_date,
        reverse=(sort_order == "Latest First")
    )

    st.caption(
        f"Showing {len(filtered_bookings)} bookings."
    )

    st.divider()

    # -----------------------------------------------------
    # DISPLAY BOOKING HISTORY
    # -----------------------------------------------------

    for index, booking in enumerate(
        filtered_bookings,
        start=1
    ):

        booking_id = booking.get(
            "booking_id",
            "Unknown"
        )

        booking_status = booking.get(
            "booking_status",
            "Unknown"
        )

        with st.expander(
            f"Booking {index} | ID: {booking_id}"
        ):

            col1, col2 = st.columns(2)

            with col1:

                st.write(
                    "**Pickup:**",
                    booking.get("pickup", "N/A")
                )

                st.write(
                    "**Drop:**",
                    booking.get("drop", "N/A")
                )

                st.write(
                    "**Vehicle:**",
                    booking.get("vehicle", "N/A")
                )

                st.write(
                    "**Passengers:**",
                    booking.get("member_count", 1)
                )

            with col2:

                st.write(
                    "**Distance:**",
                    f"{safe_number(booking.get('distance_km', 0)):.2f} km"
                )

                st.write(
                    "**Duration:**",
                    f"{safe_number(booking.get('duration_min', 0)):.0f} minutes"
                )

                fare = get_booking_fare(booking)

                st.write(
                    "**Total Fare:**",
                    f"₹{safe_number(fare.get('total_fare', 0)):.2f}"
                )

                st.write(
                    "**Payment:**",
                    booking.get("payment_method", "N/A")
                )

            st.caption(
                f"Booking Status: {booking_status}"
            )

            st.caption(
                f"Created At: {booking.get('created_at', 'N/A')}"
            )

            st.caption(
                f"Cancelled At: {booking.get('cancelled_at', 'Not cancelled')}"
            )

            st.caption(
                f"Completed At: {booking.get('completed_at', 'Not completed')}"
            )

            # -------------------------------------------------
            # PDF INVOICE
            # -------------------------------------------------

            pdf_data = generate_booking_receipt(booking)

            st.download_button(
                label="📄 Download PDF Invoice",
                data=pdf_data,
                file_name=f"TrafficSense_Invoice_{booking_id}.pdf",
                mime="application/pdf",
                key=f"pdf_receipt_{booking_id}",
                use_container_width=True
            )

            # -------------------------------------------------
            # TEXT RECEIPT
            # -------------------------------------------------

            receipt_text = f"""
            TRAFFICSENSE AI
            RIDE RECEIPT

            Booking ID: {booking_id}

            Pickup: {booking.get('pickup', 'N/A')}
            Drop: {booking.get('drop', 'N/A')}

            Vehicle: {booking.get('vehicle', 'N/A')}
            Passengers: {booking.get('member_count', 1)}

            Distance: {safe_number(booking.get('distance_km', 0)):.2f} km
            Duration: {safe_number(booking.get('duration_min', 0)):.0f} minutes

            Base Fare: ₹{safe_number(fare.get('base_fare', 0)):.2f}
            Distance Charge: ₹{safe_number(fare.get('distance_charge', 0)):.2f}
            Time Charge: ₹{safe_number(fare.get('time_charge', 0)):.2f}

            Total Fare: ₹{safe_number(fare.get('total_fare', 0)):.2f}

            Payment Method: {booking.get('payment_method', 'N/A')}
            Booking Status: {booking_status}

            Created At: {booking.get('created_at', 'N/A')}
            Cancelled At: {booking.get('cancelled_at', 'Not cancelled')}
            Completed At: {booking.get('completed_at', 'Not completed')}
            """

            st.download_button(
                label="⬇️ Download Booking Receipt",
                data=receipt_text,
                file_name=f"TrafficSense_Receipt_{booking_id}.txt",
                mime="text/plain",
                key=f"text_receipt_{booking_id}",
                use_container_width=True
            )

            st.divider()

            # -------------------------------------------------
            # CANCEL / COMPLETE BOOKING
            # -------------------------------------------------

            if booking_status in [
                "Confirmed",
                "Demo Booking Created"
            ]:

                col1, col2 = st.columns(2)

                with col1:

                    if st.button(
                        "❌ Cancel Booking",
                        key=f"cancel_{booking_id}",
                        use_container_width=True
                    ):

                        success = cancel_booking(booking_id)

                        if success:
                            st.success(
                                "Booking cancelled successfully!"
                            )
                            st.rerun()

                        else:
                            st.error(
                                "Unable to cancel booking."
                            )

                with col2:

                    if st.button(
                        "✅ Mark as Completed",
                        key=f"complete_{booking_id}",
                        use_container_width=True
                    ):

                        success = complete_booking(booking_id)

                        if success:
                            st.success(
                                "Ride marked as completed!"
                            )
                            st.rerun()

                        else:
                            st.error(
                                "Unable to complete booking."
                            )

            elif booking_status == "Cancelled":

                st.warning(
                    "This booking has been cancelled."
                )

            elif booking_status == "Completed":

                st.success(
                    "This ride has been completed."
                )

    # -----------------------------------------------------
    # MONTHLY, DAILY AND REVENUE TRENDS
    # -----------------------------------------------------

    st.divider()
    st.subheader("📅 Monthly Booking Trends")

    monthly_df = pd.DataFrame(bookings)

    if "created_at" not in monthly_df.columns:

        st.warning(
            "created_at column is missing in booking records."
        )

    else:

        monthly_df["created_at"] = pd.to_datetime(
            monthly_df["created_at"],
            errors="coerce",
            utc=True
        )

        monthly_df = monthly_df.dropna(
            subset=["created_at"]
        ).copy()

        if monthly_df.empty:

            st.info(
                "No valid booking dates available."
            )

        else:

            monthly_df = monthly_df.sort_values(
                "created_at"
            )

            # -------------------------------------------------
            # MONTHLY BOOKING GROWTH
            # -------------------------------------------------

            monthly_df["Month"] = (
                monthly_df["created_at"]
                .dt.strftime("%b %Y")
            )

            monthly_counts = (
                monthly_df.groupby(
                    "Month",
                    sort=False
                )
                .size()
                .reset_index(name="Total Bookings")
            )

            fig_monthly = px.bar(
                monthly_counts,
                x="Month",
                y="Total Bookings",
                text="Total Bookings",
                title="Monthly Booking Growth"
            )

            fig_monthly.update_traces(
                textposition="outside"
            )

            fig_monthly.update_layout(
                xaxis_title="Month",
                yaxis_title="Total Bookings",
                height=400
            )

            st.plotly_chart(
                fig_monthly,
                use_container_width=True
            )

            # -------------------------------------------------
            # DAILY BOOKING TRENDS
            # -------------------------------------------------

            st.divider()
            st.subheader("📆 Daily Booking Trends")

            daily_df = monthly_df.copy()

            daily_df["Date"] = (
                daily_df["created_at"].dt.strftime("%d %b %Y")
            )

            daily_counts = (
                daily_df.groupby(
                    "Date",
                    sort=False
                )
                .size()
                .reset_index(name="Total Bookings")
            )

            fig_daily = px.bar(
                daily_counts,
                x="Date",
                y="Total Bookings",
                text="Total Bookings",
                title="Daily Booking Growth"
            )

            fig_daily.update_traces(
                textposition="outside"
            )

            fig_daily.update_layout(
                xaxis_title="Booking Date",
                yaxis_title="Total Bookings",
                height=400
            )

            st.plotly_chart(
                fig_daily,
                use_container_width=True
            )

            # -------------------------------------------------
            # MONTHLY REVENUE TRENDS
            # -------------------------------------------------

            st.divider()
            st.subheader("💰 Monthly Revenue Trends")

            if "booking_status" in monthly_df.columns:

                revenue_df = monthly_df[
                    monthly_df["booking_status"] == "Completed"
                ].copy()

            else:

                revenue_df = pd.DataFrame()

            if not revenue_df.empty:

                revenue_df["Revenue"] = revenue_df.apply(
                    lambda row: get_total_fare(
                        row.to_dict()
                    ),
                    axis=1
                )

                monthly_revenue = (
                    revenue_df.groupby(
                        "Month",
                        sort=False
                    )["Revenue"]
                    .sum()
                    .reset_index()
                )

                fig_revenue = px.bar(
                    monthly_revenue,
                    x="Month",
                    y="Revenue",
                    text="Revenue",
                    title="Monthly Completed Ride Revenue"
                )

                fig_revenue.update_traces(
                    texttemplate="₹%{text:.2f}",
                    textposition="outside"
                )

                fig_revenue.update_layout(
                    xaxis_title="Month",
                    yaxis_title="Revenue (₹)",
                    height=400
                )

                st.plotly_chart(
                    fig_revenue,
                    use_container_width=True
                )

            else:

                st.info(
                    "No completed booking revenue available."
                )


# =========================================================
# ROUTE AND VEHICLE OPTIONS WITH LOCATION SELECTION
# =========================================================

def render_mobility_dashboard():

    st.header("🗺️ Route & Vehicle Booking")

    member_count = st.number_input(
        "👥 Number of Passengers",
        min_value=1,
        max_value=6,
        value=1,
        step=1,
        key="member_count"
    )

    st.write(
        "Search your pickup and drop locations. "
        "Select the correct place before calculating your route."
    )

    # -----------------------------------------------------
    # PICKUP LOCATION SEARCH
    # -----------------------------------------------------

    st.subheader("📍 Pickup Location")

    pickup_query = st.text_input(
        "Enter Pickup Location",
        placeholder="Example: WsCube Tech, Jodhpur",
        key="pickup_query"
    )

    if st.button(
        "🔍 Search Pickup Location",
        key="search_pickup"
    ):

        if len(pickup_query.strip()) < 3:

            st.warning(
                "Please enter at least 3 characters."
            )

        else:

            with st.spinner(
                "Searching pickup locations..."
            ):

                try:

                    options = search_location_options(
                        pickup_query.strip()
                    )

                    st.session_state["pickup_options"] = options

                    st.session_state["pickup_search_query"] = (
                        pickup_query.strip()
                    )

                    st.session_state.pop(
                        "route_data",
                        None
                    )

                    st.session_state.pop(
                        "ride_selection",
                        None
                    )

                    st.session_state.pop(
                        "selected_pickup",
                        None
                    )

                    if not options:

                        st.warning(
                            "No matching pickup locations found."
                        )

                except Exception as e:

                    st.error(
                        f"Pickup search error: {e}"
                    )

    pickup_options = st.session_state.get(
        "pickup_options",
        []
    )

    selected_pickup = None

    if (
        pickup_options
        and st.session_state.get("pickup_search_query")
        == pickup_query.strip()
    ):

        selected_pickup = st.selectbox(
            "Select the correct Pickup Location",
            options=pickup_options,
            index=None,
            format_func=lambda x: (
                x.get("name")
                or x.get("display_name")
                or "Unknown location"
            ),
            placeholder="Choose your pickup location",
            key="selected_pickup"
        )

        if selected_pickup:

            st.success(
                "Pickup location selected."
            )

            st.caption(
                f"Latitude: {safe_number(selected_pickup.get('lat')):.6f} | "
                f"Longitude: {safe_number(selected_pickup.get('lon')):.6f}"
            )

    # -----------------------------------------------------
    # DROP LOCATION SEARCH
    # -----------------------------------------------------

    st.divider()
    st.subheader("📍 Drop Location")

    drop_query = st.text_input(
        "Enter Drop Location",
        placeholder="Example: AIIMS Jodhpur",
        key="drop_query"
    )

    if st.button(
        "🔍 Search Drop Location",
        key="search_drop"
    ):

        if len(drop_query.strip()) < 3:

            st.warning(
                "Please enter at least 3 characters."
            )

        else:

            with st.spinner(
                "Searching drop locations..."
            ):

                try:

                    options = search_location_options(
                        drop_query.strip()
                    )

                    st.session_state["drop_options"] = options

                    st.session_state["drop_search_query"] = (
                        drop_query.strip()
                    )

                    st.session_state.pop(
                        "route_data",
                        None
                    )

                    st.session_state.pop(
                        "ride_selection",
                        None
                    )

                    st.session_state.pop(
                        "selected_drop",
                        None
                    )

                    if not options:

                        st.warning(
                            "No matching drop locations found."
                        )

                except Exception as e:

                    st.error(
                        f"Drop search error: {e}"
                    )

    drop_options = st.session_state.get(
        "drop_options",
        []
    )

    selected_drop = None

    if (
        drop_options
        and st.session_state.get("drop_search_query")
        == drop_query.strip()
    ):

        selected_drop = st.selectbox(
            "Select the correct Drop Location",
            options=drop_options,
            index=None,
            format_func=lambda x: (
                x.get("name")
                or x.get("display_name")
                or "Unknown location"
            ),
            placeholder="Choose your drop location",
            key="selected_drop"
        )

        if selected_drop:

            st.success(
                "Drop location selected."
            )

            st.caption(
                f"Latitude: {safe_number(selected_drop.get('lat')):.6f} | "
                f"Longitude: {safe_number(selected_drop.get('lon')):.6f}"
            )

    # -----------------------------------------------------
    # FIND ROUTE
    # -----------------------------------------------------

    st.divider()

    if st.button(
        "🚀 Find Accurate Route",
        type="primary",
        use_container_width=True
    ):

        if not selected_pickup:

            st.error(
                "Please search and select a valid pickup location."
            )

        elif not selected_drop:

            st.error(
                "Please search and select a valid drop location."
            )

        else:

            with st.spinner(
                "Calculating road route..."
            ):

                try:

                    route_data = get_route_details(
                        selected_pickup,
                        selected_drop
                    )

                    if not isinstance(route_data, dict):

                        st.error(
                            "Invalid route response."
                        )

                    elif not route_data.get("success"):

                        st.error(
                            route_data.get(
                                "message",
                                "Unable to calculate route."
                            )
                        )

                    else:

                        geometry = route_data.get(
                            "geometry"
                        ) or {}

                        coordinates = geometry.get(
                            "coordinates",
                            []
                        )

                        if not coordinates:

                            st.error(
                                "Route geometry is missing."
                            )

                        else:

                            st.session_state["route_data"] = route_data

                            st.session_state[
                                "route_selection_signature"
                            ] = (
                                location_signature(selected_pickup),
                                location_signature(selected_drop)
                            )

                            st.session_state.pop(
                                "ride_selection",
                                None
                            )

                            st.success(
                                "Route calculated successfully!"
                            )

                except Exception as e:

                    st.error(
                        f"Route calculation error: {e}"
                    )

    # -----------------------------------------------------
    # VALIDATE CURRENT ROUTE SELECTION
    # -----------------------------------------------------

    pickup_query_is_current = (
        st.session_state.get("pickup_search_query")
        == pickup_query.strip()
    )

    drop_query_is_current = (
        st.session_state.get("drop_search_query")
        == drop_query.strip()
    )

    current_selection_signature = (
        location_signature(selected_pickup),
        location_signature(selected_drop)
    )

    saved_selection_signature = st.session_state.get(
        "route_selection_signature"
    )

    if (
        not pickup_query_is_current
        or not drop_query_is_current
        or (
            saved_selection_signature is not None
            and current_selection_signature != saved_selection_signature
        )
    ):

        st.session_state.pop(
            "route_data",
            None
        )

        st.session_state.pop(
            "route_selection_signature",
            None
        )

        st.session_state.pop(
            "ride_selection",
            None
        )

    # -----------------------------------------------------
    # DISPLAY ROUTE
    # -----------------------------------------------------

    route_data = st.session_state.get(
        "route_data"
    )

    if not route_data:
        return

    distance_km = float(
        route_data.get("distance_km", 0)
    )

    duration_min = float(
        route_data.get(
            "duration_min",
            route_data.get("travel_time_min", 0)
        )
    )

    if distance_km <= 0 or duration_min <= 0:

        st.error(
            "Invalid route distance or duration."
        )

        return

    st.divider()
    st.subheader("📍 Selected Route Details")

    col1, col2 = st.columns(2)

    with col1:

        st.metric(
            "Total Distance",
            f"{distance_km:.2f} km"
        )

    with col2:

        st.metric(
            "Estimated Duration",
            f"{duration_min:.0f} minutes"
        )

    st.write(
        f"**Pickup:** {route_data.get('pickup', '')}"
    )

    st.write(
        f"**Drop:** {route_data.get('drop', '')}"
    )

    st.caption(
        "Route duration is an estimate and does not represent verified live traffic."
    )

    # -----------------------------------------------------
    # ROUTE MAP
    # -----------------------------------------------------

    st.divider()
    st.subheader("🗺️ Your Route Map")

    try:

        render_route_map(route_data)

    except Exception as e:

        st.error(
            f"Map rendering error: {e}"
        )

    # -----------------------------------------------------
    # VEHICLE OPTIONS
    # -----------------------------------------------------

    st.divider()

    render_vehicle_options(
        distance_km,
        duration_min,
        member_count
    )


# =========================================================
# MAIN APPLICATION
# =========================================================

def main():

    render_header()

    render_api_status()

    st.sidebar.title(
        "🚦 TrafficSense AI"
    )

    st.sidebar.divider()

    selected_page = st.sidebar.radio(
        "Navigation",
        [
            "Traffic Overview",
            "Traffic Prediction",
            "Junction Comparison",
            "Traffic Risk Analysis",
            "Route & Vehicle Options",
            "Booking History"
        ]
    )

    if selected_page == "Traffic Overview":

        render_traffic_overview()

    elif selected_page == "Traffic Prediction":

        render_traffic_prediction()

    elif selected_page == "Junction Comparison":

        render_junction_comparison()

    elif selected_page == "Traffic Risk Analysis":

        render_traffic_risk_analysis()

    elif selected_page == "Route & Vehicle Options":

        render_mobility_dashboard()

    elif selected_page == "Booking History":

        render_booking_history()


# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":

    main()
