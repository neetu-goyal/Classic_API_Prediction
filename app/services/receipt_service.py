
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)


def generate_booking_receipt(booking):

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "InvoiceTitle",
        parent=styles["Title"],
        textColor=colors.HexColor("#2563EB"),
        fontSize=22,
        spaceAfter=8
    )

    story = []

    story.append(
        Paragraph("TrafficSense AI", title_style)
    )

    story.append(
        Paragraph("Ride Booking Receipt", styles["Heading2"])
    )

    story.append(Spacer(1, 15))

    fare = booking.get("fare", {})

    if not isinstance(fare, dict):
        fare = {"total_fare": fare}

    booking_details = [
        ["Booking ID", str(booking.get("booking_id", "N/A"))],
        ["Pickup", str(booking.get("pickup", "N/A"))],
        ["Drop", str(booking.get("drop", "N/A"))],
        ["Vehicle", str(booking.get("vehicle", "N/A"))],
        ["Passengers", str(booking.get("member_count", 1))],
        ["Distance", f"{booking.get('distance_km', 0)} KM"],
        ["Duration", f"{booking.get('duration_min', 0)} Minutes"],
        ["Booking Status", str(booking.get("booking_status", "N/A"))],
        ["Payment Method", str(booking.get("payment_method", "N/A"))],
        ["Payment Status", str(booking.get("payment_status", "N/A"))]
    ]

    details_table = Table(
        booking_details,
        colWidths=[45 * mm, 115 * mm]
    )

    details_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#DBEAFE")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "TOP")
    ]))

    story.append(details_table)
    story.append(Spacer(1, 20))

    fare_rows = [
        ["Fare Description", "Amount"],
        ["Base Fare", f"Rs. {float(fare.get('base_fare', 0)):.2f}"],
        ["Distance Charge", f"Rs. {float(fare.get('distance_charge', 0)):.2f}"],
        ["Time Charge", f"Rs. {float(fare.get('time_charge', 0)):.2f}"],
        ["Total Fare", f"Rs. {float(fare.get('total_fare', 0)):.2f}"]
    ]

    fare_table = Table(
        fare_rows,
        colWidths=[105 * mm, 55 * mm]
    )

    fare_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#DBEAFE")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("PADDING", (0, 0), (-1, -1), 9)
    ]))

    story.append(fare_table)
    story.append(Spacer(1, 25))

    story.append(
        Paragraph(
            "This is a project-generated estimated ride receipt. "
            "No actual payment is processed.",
            styles["Italic"]
        )
    )

    story.append(Spacer(1, 10))

    story.append(
        Paragraph(
            "Thank you for choosing TrafficSense AI!",
            styles["Heading3"]
        )
    )

    doc.build(story)

    buffer.seek(0)

    return buffer.getvalue()
