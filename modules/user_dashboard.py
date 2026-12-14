
import streamlit as st
import uuid

from pathlib import Path
from streamlit_geolocation import streamlit_geolocation

from database import (
    get_connection,
    save_ai_assessment,
    save_llm_assessment,
    create_incident
)

from modules.date_utils import format_display_date
from modules.ui import show_header
from modules.image_analysis import analyze_incident_image
from modules.llm_analysis import analyze_incident_context

base_dir = Path(__file__).resolve().parent

@st.dialog("Incident Details", width="large")
def show_incident_details(incident):

    base_dir = BASE_DIR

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

    # CLEAN UP EVENTS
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
