import math
import streamlit as st

try:
    import pydeck as pdk
except ImportError:
    pdk = None

from app.routers.route_service import get_route_details

from app.services.booking_service import (
    calculate_fare,
    estimate_driver_arrival,
    create_booking,
)


# =========================================================
# UTILITY FUNCTIONS
# =========================================================

def safe_float(value, default=0.0):
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def format_traffic_delay(value):
    if value is None or value == "":
        return "Not available"
    try:
        return f"{float(value):.0f} min"
    except (ValueError, TypeError):
        return "Not available"


def format_duration(minutes):
    """
    Round a positive partial minute up so that 30 seconds
    does not misleadingly display as 0 min.
    """
    minutes = safe_float(minutes)

    if minutes <= 0:
        return "Less than 1 min" if minutes > 0 else "0 min"

    total_minutes = math.ceil(minutes)
    hours, remaining_minutes = divmod(total_minutes, 60)

    if hours and remaining_minutes:
        return f"{hours} hr {remaining_minutes} min"
    if hours:
        return f"{hours} hr"
    return f"{remaining_minutes} min"


def format_step_distance(distance):
    distance = max(0, safe_float(distance))
    if distance < 1:
        return f"{distance * 1000:.0f} m"
    return f"{distance:.2f} km"


def get_turn_icon(direction):
    direction = str(direction or "").lower()

    if "uturn" in direction or "u-turn" in direction:
        return "↩️"
    if "left" in direction:
        return "⬅️"
    if "right" in direction:
        return "➡️"
    if "roundabout" in direction or "rotary" in direction:
        return "🔄"
    if "arrive" in direction:
        return "🏁"
    if "depart" in direction:
        return "🟢"
    return "⬆️"


# =========================================================
# INTERACTIVE ROUTE MAP
# =========================================================

def _valid_path(geometry):
    coordinates = (geometry or {}).get("coordinates", [])
    path = []

    for coordinate in coordinates:
        if not isinstance(coordinate, (list, tuple)) or len(coordinate) < 2:
            continue
        try:
            longitude = float(coordinate[0])
            latitude = float(coordinate[1])
        except (TypeError, ValueError):
            continue

        if -180 <= longitude <= 180 and -90 <= latitude <= 90:
            path.append([longitude, latitude])

    return path


def render_route_map(result):
    if pdk is None:
        st.error("Map dependency is missing. Install it using: pip install pydeck")
        return

    path = _valid_path(result.get("geometry"))
    if len(path) < 2:
        st.warning("Route geometry is not available for this journey.")
        return

    pickup = result.get("pickup_coordinates") or {}
    drop = result.get("drop_coordinates") or {}

    pickup_lon = safe_float(pickup.get("longitude"), None)
    pickup_lat = safe_float(pickup.get("latitude"), None)
    drop_lon = safe_float(drop.get("longitude"), None)
    drop_lat = safe_float(drop.get("latitude"), None)

    if None in (pickup_lon, pickup_lat, drop_lon, drop_lat):
        st.warning("Pickup or drop coordinates are unavailable.")
        return

    longitudes = [point[0] for point in path]
    latitudes = [point[1] for point in path]

    center_lon = (min(longitudes) + max(longitudes)) / 2
    center_lat = (min(latitudes) + max(latitudes)) / 2

    longitude_span = max(longitudes) - min(longitudes)
    latitude_span = max(latitudes) - min(latitudes)
    route_span = max(
        longitude_span * max(math.cos(math.radians(center_lat)), 0.1),
        latitude_span,
        0.005
    )
    zoom = min(16, max(10, math.log2(360 / route_span) - 2))

    layers = []

    # Primary route line.
    layers.append(
        pdk.Layer(
            "PathLayer",
            data=[{"path": path, "name": "Primary route"}],
            get_path="path",
            get_color=[30, 110, 230],
            width_scale=20,
            width_min_pixels=5,
            width_max_pixels=8,
            pickable=True
        )
    )

    # Alternative routes, if OSRM returned any.
    alternative_colors = [
        [230, 145, 30],
        [130, 90, 190],
        [30, 160, 150]
    ]

    for index, alternative in enumerate(result.get("alternative_routes", [])):
        alt_path = _valid_path(alternative.get("geometry"))
        if len(alt_path) >= 2:
            layers.append(
                pdk.Layer(
                    "PathLayer",
                    data=[{
                        "path": alt_path,
                        "name": f"Alternative route {index + 1}"
                    }],
                    get_path="path",
                    get_color=alternative_colors[index % len(alternative_colors)],
                    width_scale=15,
                    width_min_pixels=3,
                    width_max_pixels=5,
                    pickable=True
                )
            )

    marker_data = [
        {
            "name": "Pickup",
            "position": [pickup_lon, pickup_lat],
            "color": [20, 170, 90]
        },
        {
            "name": "Destination",
            "position": [drop_lon, drop_lat],
            "color": [220, 55, 55]
        }
    ]

    layers.append(
        pdk.Layer(
            "ScatterplotLayer",
            data=marker_data,
            get_position="position",
            get_fill_color="color",
            get_radius=90,
            radius_min_pixels=7,
            radius_max_pixels=14,
            pickable=True
        )
    )

    # Maneuver markers: useful visual references, not turn-by-turn GPS guidance.
    maneuver_data = []
    for step in result.get("directions", []):
        location = step.get("location") or []
        if len(location) >= 2:
            try:
                maneuver_data.append({
                    "position": [float(location[0]), float(location[1])],
                    "name": f"Step {step.get('step_number')}: {step.get('instruction', '')}"
                })
            except (TypeError, ValueError):
                pass

    if maneuver_data:
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                data=maneuver_data,
                get_position="position",
                get_fill_color=[30, 110, 230],
                get_radius=35,
                radius_min_pixels=3,
                radius_max_pixels=7,
                pickable=True
            )
        )

    layers.append(
        pdk.Layer(
            "TextLayer",
            data=marker_data,
            get_position="position",
            get_text="name",
            get_size=14,
            get_color=[30, 30, 30],
            get_alignment_baseline="'bottom'",
            get_pixel_offset=[0, -12],
            pickable=True
        )
    )

    view_state = pdk.ViewState(
        latitude=center_lat,
        longitude=center_lon,
        zoom=zoom,
        pitch=0,
        bearing=0
    )

    deck = pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        map_style="light",
        tooltip={"text": "{name}"}
    )

    st.pydeck_chart(deck, use_container_width=True, height=500)

    st.caption(
        "Blue line: primary route | Orange/purple lines: alternatives "
        "| Green: pickup | Red: destination. "
        "Alternative routes are shown only when OSRM provides them."
    )


# =========================================================
# TURN-BY-TURN DIRECTIONS
# =========================================================

def render_route_directions(result):
    directions = result.get("directions", [])

    st.subheader("🧭 Turn-by-Turn Directions")

    if not directions:
        st.warning(
            "Turn-by-turn directions are not available. "
            "The routing response may not contain navigation steps."
        )
        return

    st.caption(f"{len(directions)} navigation steps for this journey.")

    for index, step in enumerate(directions):
        instruction = (
            step.get("instruction")
            or "Continue on the current road. Follow the route line."
        )
        distance = format_step_distance(step.get("distance_km"))
        duration = format_duration(step.get("duration_min"))
        road_name = step.get("road_name") or "Road name unavailable"

        icon = get_turn_icon(
            step.get("modifier") or step.get("maneuver_type")
        )

        with st.container(border=True):
            col1, col2 = st.columns([1, 8])

            with col1:
                st.markdown(f"### {icon}")
                st.caption(f"Step {index + 1}")

            with col2:
                st.markdown(f"**{instruction}**")
                st.caption(
                    f"Road: {road_name} | "
                    f"Distance: {distance} | "
                    f"Estimated time: {duration}"
                )


# =========================================================
# ALTERNATIVE ROUTE SUMMARY
# =========================================================

def render_alternative_routes(result):
    alternatives = result.get("alternative_routes") or []

    st.subheader("🛣️ Alternative Routes")

    if not alternatives:
        st.info(
            "OSRM did not return an alternative route for this journey. "
            "This does not mean no other road exists."
        )
        return

    for route in alternatives:
        with st.container(border=True):
            st.markdown(f"**Alternative {route.get('route_number')}**")
            col1, col2 = st.columns(2)
            col1.metric(
                "Distance",
                f"{safe_float(route.get('distance_km')):.2f} km"
            )
            col2.metric(
                "Estimated time",
                format_duration(route.get("travel_time_min"))
            )


# =========================================================
# ROUTE SUMMARY
# =========================================================

def render_route_summary(result):
    distance = safe_float(result.get("distance_km"))
    travel_time = safe_float(result.get("travel_time_min"))
    traffic_delay = format_traffic_delay(result.get("traffic_delay_min"))
    traffic_level = result.get("traffic_level") or "Not available"

    st.subheader("📍 Route Summary")

    col1, col2, col3 = st.columns(3)
    col1.metric("🛣️ Road Distance", f"{distance:.2f} km")
    col2.metric("⏱️ Estimated Time", format_duration(travel_time))
    col3.metric("🚦 Traffic Delay", traffic_delay)

    st.write("**Pickup:**", result.get("pickup", "Not available"))
    st.write("**Destination:**", result.get("drop", "Not available"))
    st.write("**Traffic Status:**", traffic_level)

    st.info(
        result.get(
            "note",
            "Route time is an estimate from the road-network routing service. "
            "Verified live traffic is not connected."
        )
    )


# =========================================================
# MAIN MOBILITY COMPONENTS
# =========================================================

def render_mobility_components():
    st.header("🚗 Smart Mobility & Ride Booking")
    st.caption(
        "Route planning, road navigation, estimated journey time "
        "and demo ride booking."
    )

    if "route_result" not in st.session_state:
        st.session_state.route_result = None
    if "route_context" not in st.session_state:
        st.session_state.route_context = None
    if "booking_history" not in st.session_state:
        st.session_state.booking_history = []

    route_tab, booking_tab, history_tab = st.tabs(
        ["🗺️ Route Planner", "🚕 Ride Booking", "📋 Booking History"]
    )

    # -----------------------------------------------------
    # TAB 1: ROUTE PLANNER
    # -----------------------------------------------------
    with route_tab:
        st.subheader("Find Your Route")
        st.caption(
            "Enter a locality, landmark, road or full address. "
            "For best matching, include the city and Rajasthan."
        )

        with st.form("route_search_form"):
            pickup = st.text_input(
                "📍 Pickup Location",
                placeholder="Example: Sardarpura, Jodhpur, Rajasthan"
            )
            drop = st.text_input(
                "🏁 Drop Location",
                placeholder="Example: AIIMS Jodhpur, Rajasthan"
            )
            search_route = st.form_submit_button(
                "🔍 Calculate Route",
                use_container_width=True
            )

        if search_route:
            if not pickup.strip() or not drop.strip():
                st.warning("Please enter both pickup and drop locations.")
            else:
                st.session_state.route_result = None
                st.session_state.route_context = None

                with st.spinner(
                    "Searching locations and calculating road route..."
                ):
                    try:
                        result = get_route_details(pickup.strip(), drop.strip())

                        if not result:
                            st.error(
                                "Route could not be calculated. "
                                "Please check the locations."
                            )
                        else:
                            st.session_state.route_result = result
                            st.session_state.route_context = result
                            st.success("Your road route has been calculated!")
                    except Exception as error:
                        st.error(f"Route Error: {error}")

        result = st.session_state.route_result

        if result:
            st.divider()
            render_route_summary(result)

            st.divider()
            st.subheader("🗺️ Interactive Road Map")
            render_route_map(result)

            st.divider()
            render_alternative_routes(result)

            st.divider()
            render_route_directions(result)

            with st.expander("ℹ️ Route and map information"):
                st.write(
                    "**Geocoding provider:**",
                    result.get("provider", "Not available")
                )
                st.write(
                    "**Routing provider:**",
                    result.get("routing_provider", "OSRM")
                )
                st.write(
                    "**Total navigation steps:**",
                    result.get("total_steps", 0)
                )
                st.write(
                    "**Pickup matched as:**",
                    (result.get("geocoding_matches", {}).get("pickup") or {}).get(
                        "display_name", "Not available"
                    )
                )
                st.write(
                    "**Drop matched as:**",
                    (result.get("geocoding_matches", {}).get("drop") or {}).get(
                        "display_name", "Not available"
                    )
                )
                st.caption(
                    "OSRM uses OpenStreetMap road-network data. It does not "
                    "provide verified live traffic in this setup. Road names "
                    "can be missing from map data. Always verify directions "
                    "with road signs and local conditions."
                )

            st.caption("Map data © OpenStreetMap contributors.")

    # -----------------------------------------------------
    # TAB 2: RIDE BOOKING
    # -----------------------------------------------------
    with booking_tab:
        st.subheader("🚕 Book Your Ride")
        result = st.session_state.route_result

        if not result:
            st.info("First calculate your pickup and drop route.")
        else:
            distance = safe_float(result.get("distance_km"))
            travel_time = safe_float(result.get("travel_time_min"))

            st.write("**Pickup:**", result.get("pickup", "Not available"))
            st.write("**Drop:**", result.get("drop", "Not available"))
            st.write("**Distance:**", f"{distance:.2f} km")
            st.write("**Estimated Route Time:**", format_duration(travel_time))

            st.divider()

            vehicle = st.selectbox(
                "Select Vehicle",
                ["Bike", "Auto", "Mini Car", "Sedan", "SUV"]
            )
            payment_method = st.selectbox(
                "Select Payment Method",
                ["Cash", "UPI", "Debit/Credit Card"]
            )

            try:
                fare = calculate_fare(vehicle, distance, travel_time)

                required_fare_fields = (
                    "base_fare",
                    "distance_charge",
                    "time_charge",
                    "total_fare"
                )
                missing_fields = [
                    field for field in required_fare_fields if field not in fare
                ]
                if missing_fields:
                    raise KeyError(
                        "Fare result is missing: " + ", ".join(missing_fields)
                    )

                st.divider()
                st.subheader("💰 Fare Breakdown")

                col1, col2 = st.columns(2)
                with col1:
                    st.write(
                        f"Base Fare: ₹{safe_float(fare['base_fare']):.2f}"
                    )
                    st.write(
                        "Distance Charge: "
                        f"₹{safe_float(fare['distance_charge']):.2f}"
                    )
                    st.write(
                        "Time Charge: "
                        f"₹{safe_float(fare['time_charge']):.2f}"
                    )

                total_fare = safe_float(fare["total_fare"])
                with col2:
                    st.metric("Estimated Total Fare", f"₹{total_fare:.2f}")

                driver_eta = estimate_driver_arrival(vehicle)
                st.info(
                    f"🚘 Estimated driver arrival: {driver_eta} minutes"
                )
                st.caption(
                    "Driver arrival is a demo estimate. "
                    "Live driver GPS tracking is not connected."
                )
                st.warning(
                    "Demo booking only. Actual UPI/card payment gateway "
                    "is not connected. Selecting a payment method "
                    "does not charge you."
                )

                if st.button(
                    "🚕 Create Demo Booking",
                    use_container_width=True
                ):
                    booking = create_booking(
                        pickup=result.get("pickup") or "",
                        drop=result.get("drop") or "",
                        vehicle=vehicle,
                        fare=total_fare,
                        payment_method=payment_method
                    )
                    st.session_state.booking_history.append(booking)

                    st.success("Demo booking created successfully!")
                    st.write(
                        "**Booking ID:**",
                        booking.get("booking_id", "Not available")
                    )
                    st.write(
                        "**Vehicle:**",
                        booking.get("vehicle", vehicle)
                    )
                    st.write(
                        "**Payment Method:**",
                        booking.get("payment_method", payment_method)
                    )
                    st.write(
                        "**Payment Status:**",
                        booking.get("payment_status", "Demo only")
                    )

            except Exception as error:
                st.error(f"Fare or Booking Error: {error}")

    # -----------------------------------------------------
    # TAB 3: BOOKING HISTORY
    # -----------------------------------------------------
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
                safe_float(item.get("fare")) for item in history
            )

            col1, col2 = st.columns(2)
            col1.metric("Total Bookings", total_bookings)
            col2.metric("Total Booking Value", f"₹{total_revenue:.2f}")

            st.caption(
                "Booking history is stored in the current Streamlit session "
                "only. It resets when the session is cleared."
            )
        else:
            st.info("No bookings available yet.")
