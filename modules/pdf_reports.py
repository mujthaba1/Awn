from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image as PDFImage
)

from modules.date_utils import (
    format_display_date,
    format_display_datetime,
    UAE_TIMEZONE
)
# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent


def generate_incident_pdf(incident, updates):

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "AwnTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        fontSize=20,
        spaceAfter=8
    )

    heading_style = ParagraphStyle(
        "AwnHeading",
        parent=styles["Heading2"],
        spaceBefore=12,
        spaceAfter=6
    )

    body_style = styles["BodyText"]

    def safe_text(value):
        return escape(str(value or "Not provided")).replace(
            "\n", "<br/>"
        )

    story = []

    story.append(Paragraph("AWN", title_style))
    story.append(
        Paragraph("Environmental Incident Report", heading_style)
    )

    story.append(Paragraph(
        f"<b>Incident Reference:</b> "
        f"#{incident['incident_id']}",
        body_style
    ))

    story.append(Paragraph(
        f"<b>Exported:</b> "
        f"{datetime.now(UAE_TIMEZONE).strftime('%d/%m/%Y %H:%M')}",
        body_style
    ))

    story.append(Spacer(1, 12))

    story.append(Paragraph("Incident Information", heading_style))

    incident_data = [
        ["Field", "Details"],
        ["Reporter", safe_text(incident["reporter"])],
        ["Email", safe_text(incident["reporter_email"])],
        ["Category", safe_text(incident["category"])],
        ["Area / Locality", safe_text(incident["area"])],
        ["Specific Location", safe_text(incident["location_description"])],
        ["Nearby Landmark", safe_text(incident["landmark"])],
        ["Waste Type", safe_text(incident["waste_type"])],
        ["Estimated Quantity", safe_text(
            f'{incident["estimated_quantity"]} {incident["quantity_unit"] or ""}'
            if incident["estimated_quantity"] is not None
            else "Not provided"
        )],
        ["Affected Area", safe_text(
            f'{incident["affected_area"]} {incident["affected_area_unit"] or ""}'
            if incident["affected_area"] is not None
            else "Not provided"
        )],
        ["Risk Level", safe_text(incident["risk_level"])],
        ["Status", safe_text(incident["status"])],
        ["Date Submitted", safe_text(
            format_display_date(format_display_datetime(incident["created_at"]))
        )],
        ["Description", safe_text(incident["description"])]
    ]

    incident_table = Table(
        incident_data,
        colWidths=[42 * mm, 132 * mm]
    )

    incident_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 7)
    ]))

    story.append(incident_table)

    # Location
    story.append(Paragraph("Incident Location", heading_style))

    latitude = incident["latitude"]
    longitude = incident["longitude"]

    if latitude is not None and longitude is not None:

        maps_url = (
            f"https://www.google.com/maps/search/?api=1"
            f"&query={latitude},{longitude}"
        )

        story.append(Paragraph(
            f"Coordinates: {latitude}, {longitude}",
            body_style
        ))

        story.append(Paragraph(
            f'<link href="{maps_url}" color="blue">'
            f'Open incident location in Google Maps</link>',
            body_style
        ))

    else:
        story.append(Paragraph(
            "Location not recorded.",
            body_style
        ))

    # Photograph
    story.append(Paragraph("Reported Photograph", heading_style))

    image_path = incident["image_path"]

    if image_path:

        full_image_path = BASE_DIR / image_path

        if full_image_path.exists():

            photo = PDFImage(str(full_image_path))
            photo._restrictSize(160 * mm, 90 * mm)

            story.append(photo)

        else:
            story.append(Paragraph(
                "Photograph file could not be found.",
                body_style
            ))

    else:
        story.append(Paragraph(
            "No photograph available.",
            body_style
        ))

    # Officer response history
    story.append(Paragraph("Officer Response History", heading_style))

    if updates:

        for update in updates:

            story.append(Paragraph(
                f"Update #{update['update_id']} - "
                f"{safe_text(update['officer_name'])}",
                styles["Heading3"]
            ))

            story.append(Paragraph(
                f"<b>Date:</b> {safe_text(format_display_datetime(update['created_at']))}",
                body_style
            ))

            story.append(Paragraph(
                f"<b>Status:</b> "
                f"{safe_text(update['previous_status'])} "
                f"→ {safe_text(update['new_status'])}",
                body_style
            ))

            fields = [
                ("Officer Comments", "officer_comments"),
                ("Observations", "observations"),
                ("Actions Taken", "actions_taken"),
                ("Corrective Measures", "corrective_measures"),
                ("Materials Used", "materials_used"),
                ("Assigned Team", "assigned_team")
            ]

            for label, field in fields:

                value = update[field]

                if value:
                    story.append(Paragraph(
                        f"<b>{label}:</b> {safe_text(value)}",
                        body_style
                    ))

            story.append(Paragraph(
                f"<b>Follow-up Required:</b> "
                f"{'Yes' if update['follow_up_required'] else 'No'}",
                body_style
            ))

            if update["follow_up_date"]:
                story.append(Paragraph(
                    f"<b>Follow-up Date:</b> "
                    f"{safe_text(update['follow_up_date'])}",
                    body_style
                ))

            story.append(Spacer(1, 10))

    else:
        story.append(Paragraph(
            "No officer response updates have been recorded.",
            body_style
        ))

    story.append(Spacer(1, 15))

    story.append(Paragraph(
        "Generated by Awn - Together for a Cleaner Al Dhafra.",
        styles["Italic"]
    ))

    doc.build(story)

    buffer.seek(0)

    return buffer.getvalue()
