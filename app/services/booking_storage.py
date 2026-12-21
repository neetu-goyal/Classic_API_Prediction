import json
import os

from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

STORAGE_DIR = os.path.join(BASE_DIR, "storage")
BOOKING_FILE = os.path.join(STORAGE_DIR, "bookings.json")


def initialize_booking_storage():
    os.makedirs(STORAGE_DIR, exist_ok=True)

    if not os.path.exists(BOOKING_FILE):
        with open(BOOKING_FILE, "w") as file:
            json.dump([], file, indent=4)


def load_bookings():
    initialize_booking_storage()

    try:
        with open(BOOKING_FILE, "r") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return []


def save_booking(booking):
    bookings = load_bookings()
    bookings.append(booking)

    with open(BOOKING_FILE, "w") as file:
        json.dump(bookings, file, indent=4, ensure_ascii=False)


def get_booking_history():
    return load_bookings()

# Cancel Booking


def cancel_booking(booking_id):

    bookings = load_bookings()

    for booking in bookings:

        if booking.get("booking_id") == booking_id:

            if booking.get("booking_status") not in [
                "Confirmed",
                "Demo Booking Created"
            ]:
                return False

            booking["booking_status"] = "Cancelled"

            booking["cancelled_at"] = (
                datetime.now().astimezone().isoformat(
                    timespec="seconds"
                )
            )

            with open(BOOKING_FILE, "w") as file:
                json.dump(
                    bookings,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

            return True

    return False



# Complete Booking


def complete_booking(booking_id):

    bookings = load_bookings()

    for booking in bookings:

        if booking.get("booking_id") == booking_id:

            if booking.get("booking_status") not in [
                "Confirmed",
                "Demo Booking Created"
            ]:
                return False

            booking["booking_status"] = "Completed"

            booking["completed_at"] = (
                datetime.now().astimezone().isoformat(
                    timespec="seconds"
                )
            )

            with open(BOOKING_FILE, "w") as file:
                json.dump(
                    bookings,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

            return True

    return False
