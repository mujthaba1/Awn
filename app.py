import streamlit as st
import base64
import uuid

from pathlib import Path
from streamlit_geolocation import streamlit_geolocation

from io import BytesIO
from xml.sax.saxutils import escape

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

from database import (
    init_db,
    get_connection,
    create_incident,
    get_user_incidents,
    get_all_incidents,
    update_incident_status,
    record_incident_update,
    get_incident_updates
)
from auth import register_user, login_user, set_user_role

from datetime import datetime, date


BASE_DIR = Path(__file__).resolve().parent

# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Awn | عون",
    page_icon="🌱",
    layout="wide"
)

init_db()

if "user" not in st.session_state:
    st.session_state.user = None

if "registration_success" not in st.session_state:
    st.session_state.registration_success = False

if "registration_error" not in st.session_state:
    st.session_state.registration_error = ""

def format_display_date(value):
    if not value:
        return ""

    try:
        if isinstance(value, (datetime, date)):
            return value.strftime("%d/%m/%Y")

        return datetime.fromisoformat(
            str(value)
        ).strftime("%d/%m/%Y")

    except (ValueError, TypeError):
        return str(value)
    
# --------------------------------------------------
# LOGIN BACKGROUND
# --------------------------------------------------

def set_login_background():

    image_path = (
        Path(__file__).parent
        / "assets"
        / "awn_beach.png"
    )

    if not image_path.exists():
        return

    encoded_image = base64.b64encode(
        image_path.read_bytes()
    ).decode("utf-8")

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-image:
                linear-gradient(
                    rgba(5, 25, 35, 0.42),
                    rgba(5, 25, 35, 0.55)
                ),
                url("data:image/png;base64,{encoded_image}");
            background-size: cover;
            background-position: center;
            background-attachment: fixed;
        }}

        .stMain {{
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
        }}

        .stMainBlockContainer {{
            width: 100%;
            max-width: 460px;
            margin: auto !important;
            padding: 2rem;
            background: rgba(255, 255, 255, 0.94);
            border-radius: 20px;
            box-shadow: 0 12px 40px rgba(0, 0, 0, 0.22);
        }}
        </style>
        """,
        unsafe_allow_html=True
    )


# --------------------------------------------------
# REGISTRATION
# --------------------------------------------------

def handle_registration():

    name = st.session_state.reg_name
    email = st.session_state.reg_email
    password = st.session_state.reg_password
    confirm = st.session_state.reg_confirm

    if password != confirm:
        st.session_state.registration_error = (
            "Passwords do not match."
        )
        return

    success, message = register_user(
        name,
        email,
        password
    )

    if success:

        st.session_state.reg_name = ""
        st.session_state.reg_email = ""
        st.session_state.reg_password = ""
        st.session_state.reg_confirm = ""

        st.session_state.registration_success = True
        st.session_state.registration_error = ""

    else:
        st.session_state.registration_error = message


# --------------------------------------------------
# AUTHENTICATION SCREEN
# --------------------------------------------------

def show_authentication():

    set_login_background()

    st.title("🌱 عون | Awn")
    st.caption("Together for a cleaner Al Dhafra")

    login_tab, register_tab = st.tabs(
        ["Sign In", "Create Account"]
    )

    with login_tab:

        with st.form("login_form"):

            email = st.text_input("Email address")

            password = st.text_input(
                "Password",
                type="password"
            )

            submitted = st.form_submit_button(
                "Sign In",
                use_container_width=True
            )

            if submitted:

                user = login_user(email, password)

                if user:
                    st.session_state.user = user
                    st.session_state.registration_success = False
                    st.rerun()

                else:
                    st.error("Invalid email or password.")

    with register_tab:

        if st.session_state.registration_success:

            st.success(
                "Account created successfully.",
                icon="✅"
            )

            st.info("You can now sign in.")

        else:

            with st.form("register_form"):

                st.text_input(
                    "Full name",
                    key="reg_name"
                )

                st.text_input(
                    "Email address",
                    key="reg_email"
                )

                st.text_input(
                    "Password",
                    type="password",
                    key="reg_password"
                )

                st.text_input(
                    "Confirm password",
                    type="password",
                    key="reg_confirm"
                )

                st.form_submit_button(
                    "Create Account",
                    use_container_width=True,
                    on_click=handle_registration
                )

            if st.session_state.registration_error:
                st.error(st.session_state.registration_error)


# --------------------------------------------------
# COMMON APPLICATION HEADER
# --------------------------------------------------

ROLE_LABELS = {
    "user": "User",
    "handler": "Response Officer",
    "admin": "Admin"
}


def show_header(title, description, show_role=False):

    user = st.session_state.user

    st.title("🌱 عون | Awn")
    st.caption("Together for a cleaner Al Dhafra")

    st.subheader(title)
    st.write(description)

    st.write(f"Welcome, **{user['name']}**")

    if show_role:
        st.caption(f"Role: {ROLE_LABELS.get(user['role'], 'User')}")

    st.divider()


def show_logout():

    if st.sidebar.button("Sign Out", use_container_width=True):
        st.session_state.user = None
        st.rerun()


@st.dialog("Incident Details", width="large")
def show_incident_details(incident):

    base_dir = Path(__file__).resolve().parent

    st.subheader(incident["category"] or "Environmental Incident")

    image_path = base_dir / incident["image_path"]

    if image_path.exists():
        st.image(str(image_path), use_container_width=True)

    col1, col2 = st.columns(2)

    col1.markdown("**Risk Level**")
    col1.write(incident["risk_level"] or "Not specified")

    col2.markdown("**Current Status**")
    col2.write(incident["status"] or "Submitted")

    st.markdown("**Description**")
    st.write(incident["description"] or "No description provided.")

    st.markdown("**Date Submitted**")
    st.write(format_display_date(incident["created_at"]))

    latitude = incident["latitude"]
    longitude = incident["longitude"]

    if latitude is not None and longitude is not None:

        maps_url = (
            f"https://www.google.com/maps?q={latitude},{longitude}"
        )

        st.link_button(
            "View Location on Google Maps",
            maps_url
        )

    else:
        st.info("Location was not recorded for this incident.")


# --------------------------------------------------
# COMMUNITY USER DASHBOARD
# --------------------------------------------------


def show_user_dashboard():

    user = st.session_state.user

    show_header(
        "Community Dashboard",
        "Help keep Al Dhafra clean. Report litter, "
        "participate in cleanups and make a difference."
    )

    with get_connection() as conn:

        report_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM incidents
            WHERE user_id = ?
            """,
            (user["user_id"],)
        ).fetchone()[0]

        current_user = conn.execute(
            """
            SELECT points
            FROM users
            WHERE user_id = ?
            """,
            (user["user_id"],)
        ).fetchone()

    col1, col2 = st.columns(2)

    col1.metric("Your Points", current_user["points"])
    col2.metric("Incidents Submitted", report_count)

    st.divider()

    tab_home, tab_report, tab_cleanup, tab_leaderboard, tab_contributions = st.tabs(
        [
            "Home",
            "Report Incident",
            "Clean Up",
            "Leaderboard",
            "My Contributions"
        ]
    )

    # HOME
    with tab_home:

        st.subheader("Welcome to Awn")

        st.write(
            "Every report and cleanup effort helps "
            "protect the environment of Al Dhafra."
        )

    # REPORT INCIDENT
    with tab_report:

        st.subheader("Submit an Environmental Incident")

        message_key = "incident_submitted_message"

        if st.session_state.get(message_key):

            st.success(st.session_state[message_key])

            st.write(
                "Thank you for helping protect "
                "the environment of Al Dhafra."
            )

            if st.button("Submit Another Incident"):

                del st.session_state[message_key]
                st.rerun()

        else:

            st.write(
                "Provide details and a photograph "
                "of the environmental concern."
            )

            version = st.session_state.get(
                "incident_form_version", 0
            )

            category = st.selectbox(
                "Incident Category",
                [
                    "Plastic Waste",
                    "Glass / Metal",
                    "Food / Organic Waste",
                    "Camping Waste",
                    "Construction / Bulky Waste",
                    "Hazardous Material",
                    "Fire / Smoke",
                    "Other / Not Sure"
                ],
                key=f"incident_category_{version}"
            )

            description = st.text_area(
                "Description",
                placeholder="Describe what you observed...",
                max_chars=1000,
                key=f"incident_description_{version}"
            )

            risk_level = st.selectbox(
                "Potential Risk Level",
                ["Low", "Medium", "High", "Critical"],
                key=f"incident_risk_{version}"
            )

            # PHOTOGRAPH
            st.markdown("**Incident Photograph**")

            uploaded_photo = st.file_uploader(
                "Upload an existing photograph",
                type=["jpg", "jpeg", "png", "webp"],
                key=f"incident_upload_{version}"
            )

            if "awn_camera_active" not in st.session_state:
                st.session_state.awn_camera_active = False

            if st.button(
                "Take a Photo",
                key=f"open_camera_{version}"
            ):
                st.session_state.awn_camera_active = True
                st.rerun()

            if st.session_state.awn_camera_active:

                camera_photo = st.camera_input(
                    "Take your incident photograph",
                    key=f"incident_camera_{version}"
                )

                if camera_photo is not None:

                    st.session_state.awn_camera_photo_data = (
                        camera_photo.getvalue()
                    )

                    st.session_state.awn_camera_photo_name = (
                        camera_photo.name
                    )

                    st.session_state.awn_camera_active = False
                    st.rerun()

                if st.button("Close Camera"):
                    st.session_state.awn_camera_active = False
                    st.rerun()

            # PHOTO PREVIEW
            camera_data = st.session_state.get(
                "awn_camera_photo_data"
            )

            camera_name = st.session_state.get(
                "awn_camera_photo_name", "camera_photo.jpg"
            )

            if camera_data is not None:

                st.image(
                    camera_data,
                    caption="Captured photograph",
                    use_container_width=True
                )

                if st.button("Retake Photo"):

                    st.session_state.pop(
                        "awn_camera_photo_data", None
                    )

                    st.session_state.pop(
                        "awn_camera_photo_name", None
                    )

                    st.session_state.awn_camera_active = True
                    st.rerun()

            elif uploaded_photo is not None:

                st.image(
                    uploaded_photo,
                    caption="Uploaded photograph",
                    use_container_width=True
                )

            # LOCATION
            st.subheader("Incident Location")

            st.caption(
                "Allow location access to attach your current location to this incident."
            )

            location = streamlit_geolocation()

            if location and location.get("latitude") is not None:
                st.session_state.awn_latitude = location["latitude"]
                st.session_state.awn_longitude = location["longitude"]

            has_location = (
                st.session_state.get("awn_latitude") is not None
                and st.session_state.get("awn_longitude") is not None
            )

            if not has_location:
                st.warning(
                    "Location permission is required to submit an incident. "
                    "Please allow location access before submitting."
                )

            # SUBMISSION
            if st.button(
                "Submit Incident",
                type="primary",
                key=f"submit_incident_{version}"
            ):

                photo_data = (
                    camera_data
                    if camera_data is not None
                    else (
                        uploaded_photo.getvalue()
                        if uploaded_photo is not None
                        else None
                    )
                )

                photo_name = (
                    camera_name
                    if camera_data is not None
                    else (
                        uploaded_photo.name
                        if uploaded_photo is not None
                        else None
                    )
                )

                if not description.strip():

                    st.error("Please provide an incident description.")

                elif photo_data is None:

                    st.error(
                        "A photograph is required. "
                        "Please upload or take a photograph."
                    )

                elif not has_location:

                    st.error(
                        "Please allow location access before submitting."
                    )

                else:

                    image_path = None

                    try:

                        base_dir = Path(__file__).resolve().parent

                        upload_dir = (
                            base_dir / "uploads" / "incidents"
                        )

                        upload_dir.mkdir(
                            parents=True,
                            exist_ok=True
                        )

                        extension = Path(photo_name).suffix.lower()

                        if extension not in [
                            ".jpg", ".jpeg", ".png", ".webp"
                        ]:
                            extension = ".jpg"

                        filename = f"{uuid.uuid4().hex}{extension}"

                        image_path = upload_dir / filename

                        image_path.write_bytes(photo_data)

                        incident_id = create_incident(
                            user_id=user["user_id"],
                            category=category,
                            description=description.strip(),
                            latitude=st.session_state.awn_latitude,
                            longitude=st.session_state.awn_longitude,
                            risk_level=risk_level,
                            image_path=str(
                                image_path.relative_to(base_dir)
                            )
                        )

                        st.session_state[message_key] = (
                            "Incident submitted successfully!"
                        )

                        st.session_state.incident_form_version = (
                            version + 1
                        )

                        st.session_state.awn_camera_active = False

                        st.session_state.pop(
                            "awn_camera_photo_data", None
                        )

                        st.session_state.pop(
                            "awn_camera_photo_name", None
                        )

                        st.rerun()

                    except Exception as error:

                        if image_path and image_path.exists():
                            image_path.unlink()

                        st.error(
                            f"Unable to submit incident: {error}"
                        )

    # CLEAN UP
    with tab_cleanup:

        st.subheader("Community Cleanup Events")

        st.info(
            "Community cleanup events are coming soon. "
            "You'll be able to discover events, register "
            "and earn recognition for participating."
        )

    # MY CONTRIBUTIONS
    with tab_contributions:

        st.subheader("My Contributions")

        with get_connection() as conn:

            reports = conn.execute(
                """
                SELECT
                    incident_id,
                    category,
                    description,
                    risk_level,
                    status,
                    image_path,
                    latitude,
                    longitude,
                    created_at
                FROM incidents
                WHERE user_id = ?
                ORDER BY created_at DESC
                """,
                (user["user_id"],)
            ).fetchall()

        if reports:

            columns = st.columns(2)

            for index, report in enumerate(reports):

                incident = dict(report)

                with columns[index % 2]:

                    with st.container(border=True):

                        base_dir = Path(__file__).resolve().parent

                        image_path = (
                            base_dir / incident["image_path"]
                        )

                        if image_path.exists():

                            st.image(
                                str(image_path),
                                use_container_width=True
                            )

                        st.markdown(
                            f"**{incident['category']}**"
                        )

                        st.caption(
                            format_display_date(incident["created_at"])
                        )

                        st.write(
                            f"Status: {incident['status']}"
                        )

                        if st.button(
                            "View Details",
                            key=f"view_incident_{incident['incident_id']}",
                            use_container_width=True
                        ):

                            show_incident_details(incident)

        else:

            st.info(
                "You have not submitted any incidents yet."
            )

    # LEADERBOARD TAB
    with tab_leaderboard:

        st.subheader("Community Leaderboard")
        st.info(
            "The community leaderboard will be introduced soon."
        )

    # CONTRIBUTIONS TAB
    with tab_contributions:

        st.subheader("My Contributions")

        with get_connection() as conn:

            reports = conn.execute(
                """
                SELECT incident_id, category, status, created_at
                FROM incidents
                WHERE user_id = ?
                ORDER BY created_at DESC
                """,
                (user["user_id"],)
            ).fetchall()

        if reports:

            st.dataframe(
                [dict(row) for row in reports],
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "You have not submitted any incidents yet."
            )

# --------------------------------------------------
# INCIDENT HANDLER DASHBOARD
# --------------------------------------------------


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
        f"{format_display_date(datetime.now().isoformat())}",
        body_style
    ))

    story.append(Spacer(1, 12))

    story.append(Paragraph("Incident Information", heading_style))

    incident_data = [
        ["Field", "Details"],
        ["Reporter", safe_text(incident["reporter"])],
        ["Email", safe_text(incident["reporter_email"])],
        ["Category", safe_text(incident["category"])],
        ["Risk Level", safe_text(incident["risk_level"])],
        ["Status", safe_text(incident["status"])],
        ["Date Submitted", safe_text(
            format_display_date(incident["created_at"])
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
                f"<b>Date:</b> {safe_text(update['created_at'])}",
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



def show_handler_dashboard():

    # Display confirmation after a successful update and rerun.
    update_message = st.session_state.pop(
        "handler_update_success",
        None
    )

    show_header(
        "Response Officer Dashboard",
        "Review environmental reports and manage incident responses."
    )

    if update_message:
        st.success(update_message)

    with get_connection() as conn:

        total = conn.execute(
            "SELECT COUNT(*) FROM incidents"
        ).fetchone()[0]

        pending = conn.execute(
            """
            SELECT COUNT(*) FROM incidents
            WHERE status IN ('Submitted', 'Pending')
            """
        ).fetchone()[0]

        resolved = conn.execute(
            """
            SELECT COUNT(*) FROM incidents
            WHERE status = 'Resolved'
            """
        ).fetchone()[0]

        incidents = conn.execute(
            """
            SELECT
                i.incident_id,
                u.name AS reporter,
                u.email AS reporter_email,
                i.category,
                i.risk_level,
                i.status,
                i.description,
                i.image_path,
                i.latitude,
                i.longitude,
                i.created_at
            FROM incidents i
            JOIN users u ON i.user_id = u.user_id
            ORDER BY i.created_at DESC
            """
        ).fetchall()

    # Dashboard metrics
    col1, col2, col3 = st.columns(3)

    col1.metric("Total Incidents", total)
    col2.metric("Pending Incidents", pending)
    col3.metric("Resolved Incidents", resolved)

    st.divider()

    st.subheader("Incoming Incidents")

    if not incidents:
        st.info("No environmental reports have been submitted yet.")
        return

    st.dataframe(
        [
            {
                "Incident ID": row["incident_id"],
                "Reporter": row["reporter"],
                "Category": row["category"],
                "Risk": row["risk_level"],
                "Status": row["status"],
                "Submitted": format_display_date(
                    row["created_at"]
                )
            }
            for row in incidents
        ],
        use_container_width=True,
        hide_index=True
    )

    st.divider()

    st.subheader("Incident Details")

    incident_options = {
        (
            f"Incident #{row['incident_id']} - "
            f"{row['category']} - {row['reporter']}"
        ): row
        for row in incidents
    }

    selected_label = st.selectbox(
        "Select an incident",
        list(incident_options.keys())
    )

    selected_incident = incident_options[selected_label]
    incident_id = selected_incident["incident_id"]

    # Reporter information
    col1, col2 = st.columns(2)

    col1.write("**Reporter**")
    col1.write(selected_incident["reporter"])

    col2.write("**Reporter Email**")
    col2.write(selected_incident["reporter_email"])

    col1, col2 = st.columns(2)

    col1.write("**Category**")
    col1.write(selected_incident["category"])

    col2.write("**Risk Level**")
    col2.write(selected_incident["risk_level"])

    col1, col2 = st.columns(2)

    col1.write("**Current Status**")
    col1.write(selected_incident["status"])

    col2.write("**Date Submitted**")
    col2.write(
        format_display_date(selected_incident["created_at"])
    )

    st.write("**Description**")
    st.write(
        selected_incident["description"]
        or "No description provided."
    )

    # Incident photograph
    st.divider()
    st.write("**Reported Photograph**")

    image_path = selected_incident["image_path"]

    if image_path:

        full_image_path = BASE_DIR / image_path

        if full_image_path.exists():
            st.image(
                str(full_image_path),
                use_container_width=True
            )
        else:
            st.warning("Incident photograph could not be found.")

    else:
        st.info("No photograph available.")

    # Incident location
    st.divider()
    st.write("**Incident Location**")

    latitude = selected_incident["latitude"]
    longitude = selected_incident["longitude"]

    if latitude is not None and longitude is not None:

        google_maps_url = (
            f"https://www.google.com/maps/search/?api=1"
            f"&query={latitude},{longitude}"
        )

        st.link_button(
            "Open Incident Location in Google Maps",
            google_maps_url
        )

    else:
        st.info("No incident location was recorded.")

    # Officer response form
    st.divider()
    st.subheader("Record Officer Response")

    st.caption(
        "Record your findings and actions. Each submission "
        "will be retained in the incident activity history."
    )

    statuses = [
        "Submitted",
        "Pending",
        "Under Review",
        "Assigned",
        "Resolved",
        "Rejected"
    ]

    current_status = selected_incident["status"]

    current_index = (
        statuses.index(current_status)
        if current_status in statuses
        else 0
    )

    with st.form(key=f"response_form_{incident_id}"):

        new_status = st.selectbox(
            "Incident Status",
            statuses,
            index=current_index
        )

        officer_comments = st.text_area(
            "Officer Comments",
            placeholder="General comments about this incident..."
        )

        observations = st.text_area(
            "Observations",
            placeholder="What did you observe during inspection?"
        )

        actions_taken = st.text_area(
            "Actions Taken",
            placeholder="What actions were performed?"
        )

        corrective_measures = st.text_area(
            "Corrective Measures",
            placeholder="What measures were taken to address the incident?"
        )

        materials_used = st.text_input(
            "Materials / Equipment Used",
            placeholder="e.g. Protective equipment, absorbents, cleanup tools"
        )

        assigned_team = st.text_input(
            "Assigned Team / Department",
            placeholder="Name of the response team or department"
        )

        follow_up_required = st.checkbox(
            "Follow-up action required?"
        )

        follow_up_date = None

        if follow_up_required:
            follow_up_date = st.date_input(
                "Follow-up Date",
                value=None,
                format="DD/MM/YYYY",
                key=f"follow_up_date_{incident_id}"
            )

            if follow_up_date:
                follow_up_date = follow_up_date.strftime("%Y-%m-%d")

        submitted = st.form_submit_button(
            "Save Officer Response",
            type="primary",
            use_container_width=True
        )

        if submitted:

            officer = st.session_state.user

            try:

                record_incident_update(
                    incident_id=incident_id,
                    officer_id=officer["user_id"],
                    new_status=new_status,
                    officer_comments=officer_comments,
                    observations=observations,
                    actions_taken=actions_taken,
                    corrective_measures=corrective_measures,
                    materials_used=materials_used,
                    assigned_team=assigned_team,
                    follow_up_required=follow_up_required,
                    follow_up_date=follow_up_date
                )

                st.session_state["handler_update_success"] = (
                    f"Incident #{incident_id} updated successfully. "
                    f"New status: {new_status}."
                )

                st.rerun()

            except (ValueError, PermissionError) as error:
                st.error(str(error))

    # Incident activity history
    st.divider()
    st.subheader("Incident Activity History")

    updates = get_incident_updates(incident_id)

    if updates:

        for update in updates:

            update_title = (
                f"{update['officer_name']} | "
                f"{update['previous_status']} → "
                f"{update['new_status']} | "
                f"{format_display_date(update['created_at'])}"
            )

            with st.expander(update_title):

                st.write("**Officer Comments**")
                st.write(
                    update["officer_comments"]
                    or "No comments recorded."
                )

                st.write("**Observations**")
                st.write(
                    update["observations"]
                    or "Not recorded."
                )

                st.write("**Actions Taken**")
                st.write(
                    update["actions_taken"]
                    or "Not recorded."
                )

                st.write("**Corrective Measures**")
                st.write(
                    update["corrective_measures"]
                    or "Not recorded."
                )

                st.write("**Materials / Equipment Used**")
                st.write(
                    update["materials_used"]
                    or "Not recorded."
                )

                st.write("**Assigned Team**")
                st.write(
                    update["assigned_team"]
                    or "Not recorded."
                )

                st.write(
                    "**Follow-up Required:** "
                    + (
                        "Yes"
                        if update["follow_up_required"]
                        else "No"
                    )
                )

                if update["follow_up_date"]:
                    st.write(
                        "**Follow-up Date:** "
                        + format_display_date(update["follow_up_date"])
                    )

    else:
        st.info("No officer response updates have been recorded.")

    # PDF export
    st.divider()
    st.subheader("Export Incident Report")

    incident_data = dict(selected_incident)

    pdf_data = generate_incident_pdf(
        incident_data,
        updates
    )

    st.download_button(
        label="Download Incident Report (PDF)",
        data=pdf_data,
        file_name=f"Awn_Incident_{incident_id}.pdf",
        mime="application/pdf",
        use_container_width=True
    )


# --------------------------------------------------
# ADMINISTRATOR DASHBOARD
# --------------------------------------------------

def show_admin_dashboard():

    show_header(
        "Administrator Dashboard",
        "Manage platform users, roles and overall activity.",
        show_role=True
    )

    update_message = st.session_state.pop(
    "handler_update_success",
    None
    )

    if update_message:
        st.success(update_message)

    with get_connection() as conn:

        users = conn.execute(
            """
            SELECT user_id, name, email, role, created_at
            FROM users
            ORDER BY user_id
            """
        ).fetchall()

        total_users = conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        total_reports = conn.execute(
            "SELECT COUNT(*) FROM incidents"
        ).fetchone()[0]

        admin_count = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'admin'"
        ).fetchone()[0]

    col1, col2, col3 = st.columns(3)

    col1.metric("Registered Users", total_users)
    col2.metric("Environmental Reports", total_reports)
    col3.metric("Administrators", admin_count)

    st.divider()

    with st.expander("Registered Users — Show/Hide", expanded=False):
        st.dataframe(
            [
                {
                    "User ID": row["user_id"],
                    "Name": row["name"],
                    "Email": row["email"],
                    "Role": ROLE_LABELS.get(row["role"], row["role"]),
                    "Registered": row["created_at"]
                }
                for row in users
            ],
            use_container_width=True,
            hide_index=True
        )

    st.divider()
    st.subheader("Manage User Roles")

    eligible_users = [
        dict(row) for row in users
        if row["user_id"] != st.session_state.user["user_id"]
    ]

    if not eligible_users:
        st.info("No other users are available to manage.")
        return

    selected_user = st.selectbox(
        "Search and select a user",
        eligible_users,
        format_func=lambda row: (
            f"{row['name']} ({row['email']}) — "
            f"{ROLE_LABELS.get(row['role'], row['role'])}"
        ),
        key="admin_selected_user",
        help="Type a name or email to search the user list."
    )

    role_options = ["user", "handler", "admin"]

    new_role = st.selectbox(
        "Assign role",
        role_options,
        index=(
            role_options.index(selected_user["role"])
            if selected_user["role"] in role_options
            else 0
        ),
        format_func=lambda role: ROLE_LABELS[role],
        key=f"admin_new_role_{selected_user['user_id']}"
    )

    if st.button("Update User Role"):

        # Prevent removal of the last administrator.
        if (
            selected_user["role"] == "admin"
            and new_role != "admin"
            and admin_count <= 1
        ):
            st.error(
                "You cannot remove the last administrator."
            )

        else:
            success, message = set_user_role(
                selected_user["email"],
                new_role
            )

            if success:
                st.session_state.role_update_message = (
                    f"{selected_user['name']}'s role was updated to "
                    f"{ROLE_LABELS[new_role]}."
                )
                st.rerun()
            else:
                st.error(message)

    # Display the confirmation below the role-update controls.
    if st.session_state.get("role_update_message"):
        st.success(st.session_state.role_update_message)
        del st.session_state["role_update_message"]


# --------------------------------------------------
# APPLICATION ROUTING
# --------------------------------------------------

if st.session_state.user is None:

    show_authentication()

else:

    show_logout()

    role = st.session_state.user["role"]

    if role == "admin":
        show_admin_dashboard()

    elif role == "handler":
        show_handler_dashboard()

    else:
        show_user_dashboard()
