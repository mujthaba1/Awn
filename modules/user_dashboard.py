
import streamlit as st
import uuid

from pathlib import Path
from streamlit_geolocation import streamlit_geolocation
from PIL import Image, ImageOps

from database import (
    get_connection,
    save_ai_assessment,
    save_llm_assessment,
    create_incident,
    register_incident_flags,
    award_incident_points,
    get_user_rewards_summary,
    get_leaderboard,
    get_incident_points
)

from modules.date_utils import format_display_date
from modules.ui import show_header, show_sidebar_navigation
from modules.image_analysis import analyze_incident_image
from modules.llm_analysis import analyze_incident_context

BASE_DIR = Path(__file__).resolve().parent.parent

@st.dialog("Incident Details", width="large")
def show_incident_details(incident):

    st.subheader(incident["category"] or "Environmental Incident")

    image_path = BASE_DIR / incident["image_path"]

    if image_path.exists():
        #st.image(str(image_path), use_container_width=True)
        st.image(str(image_path), width=250)

    col1, col2 = st.columns(2)

    col1.markdown("**Risk Level**")
    col1.write(incident["risk_level"] or "Not specified")

    col2.markdown("**Current Status**")
    col2.write(incident["status"] or "Submitted")

    st.markdown("**Description**")
    st.write(incident["description"] or "No description provided.")

    st.markdown("**Location Details**")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Area / Locality**")
        st.write(incident["area"] or "Not specified")

        st.markdown("**Nearby Landmark**")
        st.write(incident["landmark"] or "Not specified")

    with col2:
        st.markdown("**Specific Location**")
        st.write(
            incident["location_description"] or "Not specified"
        )

        st.markdown("**Waste Type**")
        st.write(incident["waste_type"] or "Not specified")

    st.markdown("**Estimated Quantity**")

    if incident["estimated_quantity"] is not None:
        st.write(
            f'{incident["estimated_quantity"]} '
            f'{incident["quantity_unit"] or ""}'
        )
    else:
        st.write("Not provided")

    st.markdown("**Affected Area**")

    if incident["affected_area"] is not None:
        st.write(
            f'{incident["affected_area"]} '
            f'{incident["affected_area_unit"] or ""}'
        )
    else:
        st.write("Not provided")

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
    
    page = show_sidebar_navigation(
        "AWN | COMMUNITY",
        [
            "Home",
            "Report Incident",
            "Clean Up",
            "Leaderboard",
            "My Contributions"
        ],
        "user_dashboard_page"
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

        rewards = get_user_rewards_summary(user["user_id"])

        with get_connection() as conn:
            verified_count = conn.execute(
                """
                SELECT COUNT(*)
                FROM incidents
                WHERE user_id = ?
                AND is_verified = 1
                """,
                (user["user_id"],)
            ).fetchone()[0]

        col1, col2, col3 = st.columns(3)

        col1.metric("Your Points", current_user["points"])
        col2.metric("Incidents Submitted", report_count)
        col3.metric("Verified Reports", verified_count)

    st.divider()

    # HOME
    if page == "Home":

        st.subheader("Welcome to Awn")

        st.write(
            "Every report and cleanup effort helps "
            "protect the environment of Al Dhafra."
        )

    # REPORT INCIDENT
    elif page == "Report Incident":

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

            area = st.text_input(
                "Area / Locality *",
                placeholder="e.g. Madinat Zayed, Liwa, Ghayathi",
                key=f"incident_area_{version}"
            )

            location_description = st.text_input(
                "Specific Location *",
                placeholder="e.g. Near the public parking area",
                key=f"incident_location_{version}"
            )

            landmark = st.text_input(
                "Nearby Landmark (Optional)",
                placeholder="e.g. Near the mosque or main road",
                key=f"incident_landmark_{version}"
            )

            waste_type = st.selectbox(
                "Waste Type *",
                [
                    "Plastic",
                    "Glass",
                    "Metal",
                    "Paper / Cardboard",
                    "Food / Organic",
                    "Construction Debris",
                    "Electronic Waste",
                    "Hazardous Waste",
                    "Mixed Waste",
                    "Other / Unknown"
                ],
                key=f"incident_waste_type_{version}"
            )

            st.markdown("**Estimated Quantity (Optional)**")

            col1, col2 = st.columns(2)

            with col1:
                estimated_quantity = st.number_input(
                    "Approximate Quantity",
                    min_value=0.0,
                    value=None,
                    step=1.0,
                    placeholder="Unknown? Leave blank",
                    key=f"incident_quantity_{version}"
                )

            with col2:
                quantity_unit = st.selectbox(
                    "Quantity Unit",
                    ["Bags", "Items", "Kg", "Tonnes", "Cubic metres"],
                    index=None,
                    placeholder="Select unit",
                    key=f"incident_quantity_unit_{version}"
                )

            st.markdown("**Affected Area (Optional)**")

            col1, col2 = st.columns(2)

            with col1:
                affected_area = st.number_input(
                    "Approximate Area",
                    min_value=0.0,
                    value=None,
                    step=1.0,
                    placeholder="Unknown? Leave blank",
                    key=f"incident_affected_area_{version}"
                )

            with col2:
                affected_area_unit = st.selectbox(
                    "Area Unit",
                    ["Square metres", "Square kilometres", "Hectares"],
                    index=None,
                    placeholder="Select unit",
                    key=f"incident_affected_unit_{version}"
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

            if has_location:

                st.success("Your location has been captured successfully.")

                # st.caption(
                #     f"Coordinates: "
                #     f"{st.session_state.awn_latitude:.6f}, "
                #     f"{st.session_state.awn_longitude:.6f}"
                # )

            else:

                st.warning(
                    "Location not captured. Please allow location access "
                    "in your browser and try again."
                )

                st.caption(
                    "If permission was previously denied, enable location "
                    "access in your browser's site settings and refresh the page."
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

                if not area.strip():

                    st.error("Please enter the area or locality.")

                elif not location_description.strip():

                    st.error("Please describe the specific location.")

                elif not description.strip():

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

                        upload_dir = BASE_DIR / "uploads" / "incidents"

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
                                image_path.relative_to(BASE_DIR)
                            ),
                            area=area.strip(),
                            location_description=location_description.strip(),
                            landmark=landmark.strip() or None,
                            waste_type=waste_type,
                            estimated_quantity=estimated_quantity,
                            quantity_unit=quantity_unit,
                            affected_area=affected_area,
                            affected_area_unit=affected_area_unit
                        )
                        
                        # Check for suspicious or repeated submissions.
                        # Flags do not prevent incident submission.
                        incident_flags = register_incident_flags(
                            incident_id=incident_id,
                            image_path=image_path
                        )
                        
                        progress_bar = st.progress(0, text="Saving incident...")

                        progress_bar.progress(
                            25,
                            text="Incident saved. Starting AI image analysis..."
                        )

                        # Run AI image analysis and save assessment.
                        with st.spinner("AI is analysing your incident photograph..."):

                            ai_analysis = analyze_incident_image(
                                image_path,
                                incident_details={
                                    "category": category,
                                    "description": description.strip(),
                                    "area": area.strip(),
                                    "location_description": location_description.strip(),
                                    "landmark": landmark.strip() or None,
                                    "waste_type": waste_type,
                                    "estimated_quantity": estimated_quantity,
                                    "quantity_unit": quantity_unit,
                                    "affected_area": affected_area,
                                    "affected_area_unit": affected_area_unit
                                }
                            )

                            save_ai_assessment(
                                incident_id=incident_id,
                                analysis=ai_analysis
                            )

                            # Award the initial 100 points only if
                            # AwnEye qualifies the report and no open
                            # suspicious-activity flags remain.
                            points_awarded, points_message = (
                                award_incident_points(
                                    incident_id=incident_id,
                                    reward_type="submission"
                                )
                            )

                            progress_bar.progress(
                                65,
                                text="Image analysis completed. Preparing environmental assessment..."
                            )

                            # Run local LLM environmental interpretation.
                            llm_result = analyze_incident_context(
                                ai_analysis
                            )

                            save_llm_assessment(
                                incident_id=incident_id,
                                llm_result=llm_result
                            )

                            progress_bar.progress(
                                100,
                                text="AI assessment completed!"
                            )

                        if points_awarded:
                            submission_message = (
                                "Incident submitted successfully! "
                                "+100 points earned."
                            )
                        else:
                            submission_message = (
                                "Incident submitted successfully! "
                                "Points are pending qualification or review."
                            )

                        st.session_state[message_key] = submission_message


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

    # CLEAN UP EVENTS
    elif page == "Clean Up":

        st.subheader("Community Cleanup Events")

        st.info(
            "Community cleanup events are coming soon. "
            "You'll be able to discover events, register "
            "and earn recognition for participating."
        )

    # MY CONTRIBUTIONS
    elif page == "My Contributions":

        st.subheader("My Contributions")

        with get_connection() as conn:

            reports = conn.execute(
                """
                SELECT
                    i.incident_id,
                    i.category,
                    i.description,
                    i.risk_level,
                    i.status,
                    i.image_path,
                    i.area,
                    i.location_description,
                    i.landmark,
                    i.waste_type,
                    i.estimated_quantity,
                    i.quantity_unit,
                    i.affected_area,
                    i.affected_area_unit,
                    i.latitude,
                    i.longitude,
                    i.created_at,
                    i.is_verified,
                    COALESCE(SUM(pl.points), 0) AS incident_points
                FROM incidents i
                LEFT JOIN points_ledger pl
                    ON pl.incident_id = i.incident_id
                WHERE i.user_id = ?
                GROUP BY i.incident_id
                ORDER BY i.created_at DESC
                """,
                (user["user_id"],)
            ).fetchall()

        if reports:

            columns = st.columns(4)

            for index, report in enumerate(reports):

                incident = dict(report)

                with columns[index % 4]:
                    with st.container(border=True):

                        image_path = BASE_DIR / Path(incident["image_path"])

                        if image_path.exists():
                            with Image.open(image_path) as img:
                                card_image = ImageOps.fit(img.convert("RGB"), (480, 300))
                        else:
                            card_image = Image.new("RGB", (480, 300), "#e5e5e5")

                        st.image(card_image, use_container_width=True)

                        st.markdown(
                            f"""
                            <div style="
                                height: 3em;
                                line-height: 1.5em;
                                overflow: hidden;
                                font-weight: 600;
                            ">
                                {incident['category']}
                            </div>
                            """,
                            unsafe_allow_html=True
                        )

                        st.caption(
                            format_display_date(incident["created_at"])
                        )

                        st.write(f"Status: {incident['status']}")
                        st.write(
                            f"Points earned: {incident['incident_points']}"
                        )

                        if incident["is_verified"]:
                            st.success("Verified by Response Officer")
                        else:
                            st.caption("Awaiting officer verification")
                            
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
    elif page == "Leaderboard":

        st.subheader("Community Leaderboard")

        leaderboard = get_leaderboard(20)

        if not leaderboard:
            st.info("No community contributions have been recorded yet.")

        else:
            st.caption(
                "Recognising community members helping keep Al Dhafra clean."
            )

            leaderboard_data = []

            for rank, member in enumerate(leaderboard, start=1):
                leaderboard_data.append({
                    "Rank": rank,
                    "Contributor": member["name"],
                    "Points": member["points"],
                    "Reports": member["reports"],
                    "Verified Reports": member["verified_reports"],
                })

            st.dataframe(
                leaderboard_data,
                use_container_width=True,
                hide_index=True
            )

            with get_connection() as conn:
                user_rank = conn.execute(
                    """
                    WITH rankings AS (
                        SELECT
                            u.user_id,
                            ROW_NUMBER() OVER (
                                ORDER BY
                                    u.points DESC,
                                    COUNT(DISTINCT CASE
                                        WHEN i.is_verified = 1
                                        THEN i.incident_id
                                    END) DESC,
                                    COUNT(DISTINCT i.incident_id) DESC,
                                    u.name ASC
                            ) AS rank
                        FROM users u
                        LEFT JOIN incidents i ON i.user_id = u.user_id
                        WHERE u.role = 'user'
                        GROUP BY u.user_id, u.name, u.points
                    )
                    SELECT rank
                    FROM rankings
                    WHERE user_id = ?
                    """,
                    (user["user_id"],)
                ).fetchone()

            if user_rank:
                st.metric("Your Current Rank", user_rank["rank"])
