
# =========================================================
# TRAFFIC STATUS SERVICE
# TrafficSense AI
# =========================================================

def classify_traffic(predicted_vehicles: float) -> dict:
    """
    Classify predicted vehicle count into traffic levels.
    """

    vehicles = max(0, float(predicted_vehicles))

    if vehicles <= 15:
        level = "Low"
        recommendation = "Traffic is relatively light."

    elif vehicles <= 27:
        level = "Moderate"
        recommendation = "Monitor traffic conditions."

    else:
        level = "High"
        recommendation = (
            "Increased traffic is predicted. "
            "Monitor this junction."
        )

    return {
        "predicted_vehicles": round(vehicles, 2),
        "traffic_level": level,
        "traffic_recommendation": recommendation
    }
