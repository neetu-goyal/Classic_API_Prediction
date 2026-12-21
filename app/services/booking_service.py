
from datetime import datetime
import uuid


# =====================================================
# VEHICLE RATES
# =====================================================

VEHICLE_RATES = {
    "Bike": {
        "base": 30,
        "per_km": 12,
        "per_min": 0.5
    },
    "Auto": {
        "base": 40,
        "per_km": 16,
        "per_min": 0.7
    },
    "Mini Car": {
        "base": 60,
        "per_km": 19,
        "per_min": 0.8
    },
    "Sedan": {
        "base": 80,
        "per_km": 23,
        "per_min": 1
    },
    "SUV": {
        "base": 120,
        "per_km": 30,
        "per_min": 1.2
    }
}


# =====================================================
# FARE CALCULATION
# =====================================================

def calculate_fare(vehicle, distance, duration):

    if vehicle not in VEHICLE_RATES:
        raise ValueError("Invalid vehicle selected.")

    rate = VEHICLE_RATES[vehicle]

    base_fare = rate["base"]
    distance_charge = distance * rate["per_km"]
    time_charge = duration * rate["per_min"]

    total = base_fare + distance_charge + time_charge

    return {
        "base_fare": round(base_fare, 2),
        "distance_charge": round(distance_charge, 2),
        "time_charge": round(time_charge, 2),
        "total_fare": round(total, 2)
    }


# =====================================================
# DRIVER ARRIVAL ESTIMATION
# =====================================================

def estimate_driver_arrival(vehicle):

    demo_arrival = {
        "Bike": 5,
        "Auto": 7,
        "Mini Car": 8,
        "Sedan": 10,
        "SUV": 12
    }

    if vehicle not in demo_arrival:
        raise ValueError("Invalid vehicle selected.")

    return demo_arrival[vehicle]


# =====================================================
# CREATE BOOKING
# =====================================================

def create_booking(pickup, drop, vehicle, fare, payment_method):

    if payment_method == "Cash":
        payment_status = "Pay on ride (demo)"
    else:
        payment_status = "Pending - payment gateway not connected"

    return {
        "booking_id": str(uuid.uuid4())[:8].upper(),
        "pickup": pickup,
        "drop": drop,
        "vehicle": vehicle,
        "fare": fare,
        "payment_method": payment_method,
        "payment_status": payment_status,
        "booking_status": "Confirmed",
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds")
    }

