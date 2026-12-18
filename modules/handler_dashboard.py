
# --------------------------------------------------
# INCIDENT HANDLER DASHBOARD
# --------------------------------------------------

from pathlib import Path

import streamlit as st
from datetime import datetime, date, timedelta

from database import (
    get_connection,
    record_incident_update,
    get_ai_assessment,
    get_llm_assessment,
    get_incident_updates,
    award_incident_points,
    get_incident_verification
)

from modules.date_utils import (
    format_display_date,
    format_display_datetime,
)

from modules.pdf_reports import generate_incident_pdf
from modules.ui import show_header, show_sidebar_navigation


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

STATUSES = [
    "Submitted",
    "Under Review",
    "In Progress",
    "Resolved",
    "Rejected",
]

STATUS_FILTERS = ["All"] + [
    "Submitted",
    "Pending",
    "Under Review",
    "In Progress",
    "Resolved",
    "Rejected",
]

RISK_FILTERS = [
    "All",
    "Low",
    "Medium",
    "High",
    "Critical",
]


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def resolve_image_path(image_path):
    """Resolve an incident image path relative to the project root."""

    if not image_path:
        return None

    path = Path(image_path)

    if not path.is_absolute():
        path = BASE_DIR / path

    return path


def get_incident_data():
    """Retrieve dashboard metrics and incident records."""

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
                i.area,
                i.location_description,
                i.landmark,
                i.waste_type,
                i.estimated_quantity,
                i.quantity_unit,
                i.affected_area,
                i.affected_area_unit,
                i.image_path,
                i.latitude,
                i.longitude,
                i.created_at
            FROM incidents i
            JOIN users u ON i.user_id = u.user_id
            ORDER BY i.created_at DESC
            """
        ).fetchall()

    return total, pending, resolved, incidents


# --------------------------------------------------
# MAIN DASHBOARD
# --------------------------------------------------

def show_handler_dashboard():
    
    if "handler_navigation" not in st.session_state:
        st.session_state["handler_navigation"] = "Overview"
    # --------------------------------------------------
    # HEADER AND NAVIGATION
    # --------------------------------------------------

    show_header(
        "Response Officer Dashboard",
        "Review environmental reports and manage incident responses."
    )

    page = show_sidebar_navigation(
        "AWN | RESPONSE OFFICER",
        [
            "Overview",
            "Incident Queue",
            "Incident Details",
            "AI Assessment",
            "Response Management",
        ],
        "handler_navigation",
    )

    if "selected_incident_id" not in st.session_state:
        st.session_state.selected_incident_id = None

    st.divider()

    # --------------------------------------------------
    # DATABASE DATA
    # --------------------------------------------------

    total, pending, resolved, incidents = get_incident_data()

    incident_lookup = {
        row["incident_id"]: row
        for row in incidents
    }

    selected_incident = incident_lookup.get(
        st.session_state.selected_incident_id
    )

    # --------------------------------------------------
    # PAGE 1: OVERVIEW
    # --------------------------------------------------

    if page == "Overview":

        st.subheader("Dashboard Overview")

        col1, col2, col3 = st.columns(3)

        col1.metric("Total Incidents", total)
        col2.metric("Pending Incidents", pending)
        col3.metric("Resolved Incidents", resolved)

        st.divider()

        st.subheader("Recent Environmental Incidents")

        if incidents:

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
                        ),
                    }
                    for row in incidents[:10]
                ],
                use_container_width=True,
                hide_index=True,
            )

            st.caption(
                "Showing the 10 most recently submitted incidents."
            )

        else:
            st.info("No environmental reports have been submitted yet.")

    # --------------------------------------------------
    # PAGE 2: INCIDENT QUEUE
    # --------------------------------------------------

    elif page == "Incident Queue":

        st.subheader("Incident Queue")

        if not incidents:
            st.info("There are no incidents in the queue.")

        else:
            search_query = st.text_input(
                "Search incidents",
                placeholder="Search by incident ID, reporter, area or category...",
                key="handler_incident_search",
            )

            col1, col2, col3 = st.columns(3)

            with col1:
                selected_status = st.selectbox(
                    "Filter by Status",
                    STATUS_FILTERS,
                    key="handler_status_filter",
                )

            with col2:
                selected_risk = st.selectbox(
                    "Filter by Risk",
                    RISK_FILTERS,
                    key="handler_risk_filter",
                )

            with col3:
                selected_date = st.selectbox(
                    "Filter by Date",
                    ["All Time", "Today", "This Week", "This Month", "This Year"],
                    key="handler_date_filter",
                )

            filtered_incidents = []
            today = date.today()

            for row in incidents:

                if selected_status != "All" and row["status"] != selected_status:
                    continue

                if selected_risk != "All" and row["risk_level"] != selected_risk:
                    continue

                incident_date = datetime.fromisoformat(
                    row["created_at"]
                ).date()

                if selected_date == "Today" and incident_date != today:
                    continue

                elif selected_date == "This Week":
                    week_start = today - timedelta(days=today.weekday())
                    if not week_start <= incident_date <= today:
                        continue

                elif selected_date == "This Month":
                    if (
                        incident_date.year != today.year
                        or incident_date.month != today.month
                    ):
                        continue

                elif selected_date == "This Year":
                    if incident_date.year != today.year:
                        continue

                searchable_text = " ".join(
                    str(row[field] or "")
                    for field in [
                        "incident_id",
                        "reporter",
                        "category",
                        "area",
                        "location_description",
                    ]
                ).lower()

                if search_query.lower() not in searchable_text:
                    continue

                filtered_incidents.append(row)

            st.caption(
                f"{len(filtered_incidents)} incident(s) found."
            )

            if filtered_incidents:

                for row in filtered_incidents:

                    with st.container(border=True):

                        col1, col2 = st.columns([5, 1])

                        with col1:
                            st.markdown(
                                f"**Incident #{row['incident_id']}**"
                            )

                            st.write(
                                f"{row['category']} · {row['area']}"
                            )

                            st.caption(
                                f"Reporter: {row['reporter']} | "
                                f"Risk: {row['risk_level']} | "
                                f"Status: {row['status']} | "
                                f"Submitted: {format_display_date(row['created_at'])}"
                            )

                        with col2:
                            if st.button(
                                "👁",
                                key=f"view_incident_{row['incident_id']}",
                                help="View incident details",
                                use_container_width=True,
                            ):
                                st.session_state.selected_incident_id = (
                                    row["incident_id"]
                                )

                                st.session_state["handler_navigation"] = (
                                    "Incident Details"
                                )

                                st.rerun()

            else:
                st.warning(
                    "No incidents match the selected search and filters."
                )

    # --------------------------------------------------
    # SELECTED INCIDENT CHECK
    # --------------------------------------------------

    elif page in [
        "Incident Details",
        "AI Assessment",
        "Response Management",
    ]:

        if not selected_incident:

            st.info(
                "No incident selected. Please visit the Incident Queue "
                "and select an incident first."
            )

        # --------------------------------------------------
        # PAGE 3: INCIDENT DETAILS
        # --------------------------------------------------

        elif page == "Incident Details":

            incident_id = selected_incident["incident_id"]

            st.subheader(f"Incident #{incident_id}")

            st.markdown("### Reporter Information")

            col1, col2 = st.columns(2)

            col1.write("**Reporter**")
            col1.write(selected_incident["reporter"])

            col2.write("**Reporter Email**")
            col2.write(selected_incident["reporter_email"])

            st.divider()

            st.markdown("### Incident Information")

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
                format_display_datetime(
                    selected_incident["created_at"]
                )
            )

            st.write("**Description**")
            st.write(
                selected_incident["description"]
                or "No description provided."
            )

            st.divider()

            st.markdown("### Location Details")

            col1, col2 = st.columns(2)

            with col1:

                st.markdown("**Area / Locality**")
                st.write(
                    selected_incident["area"] or "Not specified"
                )

                st.markdown("**Nearby Landmark**")
                st.write(
                    selected_incident["landmark"] or "Not specified"
                )

            with col2:

                st.markdown("**Specific Location**")
                st.write(
                    selected_incident["location_description"]
                    or "Not specified"
                )

                st.markdown("**Waste Type**")
                st.write(
                    selected_incident["waste_type"] or "Not specified"
                )

            st.markdown("**Estimated Quantity**")

            if selected_incident["estimated_quantity"] is not None:

                st.write(
                    f'{selected_incident["estimated_quantity"]} '
                    f'{selected_incident["quantity_unit"] or ""}'
                )

            else:
                st.write("Not provided")

            st.markdown("**Affected Area**")

            if selected_incident["affected_area"] is not None:

                st.write(
                    f'{selected_incident["affected_area"]} '
                    f'{selected_incident["affected_area_unit"] or ""}'
                )

            else:
                st.write("Not provided")

            st.divider()

            # Reported photograph
            st.markdown("### Reported Photograph")

            full_image_path = resolve_image_path(
                selected_incident["image_path"]
            )

            if full_image_path and full_image_path.exists():

                st.image(
                    str(full_image_path),
                    use_container_width=True,
                )

            elif selected_incident["image_path"]:

                st.warning("Incident photograph could not be found.")

            else:
                st.info("No photograph available.")

            st.divider()

            # Incident location
            st.markdown("### Incident Location")

            latitude = selected_incident["latitude"]
            longitude = selected_incident["longitude"]

            if latitude is not None and longitude is not None:

                google_maps_url = (
                    "https://www.google.com/maps/search/?api=1"
                    f"&query={latitude},{longitude}"
                )

                st.link_button(
                    "Open Incident Location in Google Maps",
                    google_maps_url,
                )

            else:
                st.info("No incident location was recorded.")

        # --------------------------------------------------
        # PAGE 4: AI ASSESSMENT
        # --------------------------------------------------

        elif page == "AI Assessment":

            incident_id = selected_incident["incident_id"]

            st.subheader(
                f"AI Environmental Assessment | Incident #{incident_id}"
            )

            ai_assessment = get_ai_assessment(incident_id)
            llm_assessment = get_llm_assessment(incident_id)

            # AwnEye
            st.markdown("### 1. AwnEye (Image Analysis)")

            if ai_assessment:

                if ai_assessment["assessment_status"] == "Failed":

                    st.warning(
                        "AI image analysis could not be completed. "
                        "Manual assessment is required."
                    )

                else:

                    if ai_assessment["is_waste_detected"] == 1:

                        st.success(
                            "Potential environmental incident identified."
                        )

                    elif ai_assessment["is_waste_detected"] == 0:

                        st.warning(
                            "No clear environmental incident was identified "
                            "by the image classification."
                        )

                    else:

                        st.warning(
                            "Environmental incident classification is uncertain."
                        )

                    st.markdown(
                        "**Environmental Incident Classification**"
                    )

                    st.write(
                        ai_assessment["detected_category"]
                        or "Not available"
                    )

                    st.markdown("**Image Observations**")

                    st.write(
                        ai_assessment["observations"]
                        or "Not available"
                    )

                    st.markdown("**Preliminary Recommended Action**")

                    st.write(
                        ai_assessment["recommended_action"]
                        or "Not available"
                    )

            else:

                st.info(
                    "AI image analysis has not yet been generated."
                )

            st.divider()

            # AwnAI
            st.markdown(
                "### 2. AwnAI (Environmental Interpretation)"
            )

            if llm_assessment:

                if llm_assessment["assessment_status"] == "Failed":

                    st.warning(
                        "Local AI environmental assessment could not "
                        "be completed. Manual review is required."
                    )

                else:

                    st.markdown("**AI Observations**")
                    st.write(
                        llm_assessment["observations"]
                        or "Not available"
                    )

                    st.markdown("**Potential Environmental Concerns**")
                    st.write(
                        llm_assessment["potential_concerns"]
                        or "Not available"
                    )

                    st.markdown("**Missing Information**")
                    st.write(
                        llm_assessment["missing_information"]
                        or "Not available"
                    )

                    st.markdown("**Recommended Actions**")
                    st.write(
                        llm_assessment["recommended_actions"]
                        or "Not available"
                    )

            else:

                st.info(
                    "AwnAI environmental interpretation is not yet available."
                )

            st.divider()

            # Human verification
            st.markdown("### 3. Human Verification")

            st.info(
                "AwnEye analyses the submitted photograph. AwnAI interprets "
                "the image-analysis findings together with the reporter's "
                "information; it does not independently analyse the photograph. "
                "Both AI assessments are preliminary. A Response Officer must "
                "verify the incident before confirming its classification."
            )

        # --------------------------------------------------
        # PAGE 5: RESPONSE MANAGEMENT
        # --------------------------------------------------

        elif page == "Response Management":

            incident_id = selected_incident["incident_id"]

            st.subheader(
                f"Response Management | Incident #{incident_id}"
            )

            current_status = selected_incident["status"]

            # --------------------------------------------------
            # EXPLICIT INCIDENT VERIFICATION AND REWARD
            # --------------------------------------------------

            st.markdown("### Incident Verification")

            verification = get_incident_verification(incident_id)

            if verification and verification["is_verified"]:

                st.success(
                    "This incident has been verified. "
                    "The reporter has received the 400-point verification reward."
                )

                st.caption(
                    f"Verified by: {verification['verifier_name'] or 'Response Officer'}"
                )

                st.caption(
                    f"Verified at: {format_display_datetime(verification['verified_at'])}"
                )

            elif current_status == "Rejected":

                st.warning(
                    "Rejected incidents cannot be verified or receive verification points."
                )

            else:

                st.info(
                    "Verify this incident only after reviewing the submitted "
                    "information and completing the necessary human assessment."
                )

                if st.button(
                    "Verify Incident (+400 Reporter Points)",
                    type="primary",
                    use_container_width=True,
                    key=f"verify_incident_{incident_id}",
                ):

                    officer = st.session_state.user

                    try:
                        awarded, message = award_incident_points(
                            incident_id=incident_id,
                            reward_type="verification",
                            officer_id=officer["user_id"],
                        )

                        if awarded:
                            st.success(message)
                        else:
                            st.warning(message)

                        st.rerun()

                    except (ValueError, PermissionError) as error:
                        st.error(str(error))

            st.divider()

            current_index = (
                STATUSES.index(current_status)
                if current_status in STATUSES
                else 0
            )

            version_key = f"response_form_version_{incident_id}"

            form_version = st.session_state.get(
                version_key,
                0,
            )

            st.markdown("### Record Officer Response")

            st.caption(
                "Record your findings and actions. Each submission "
                "will be retained in the incident activity history."
            )

            new_status = st.selectbox(
                "Incident Status",
                STATUSES,
                index=current_index,
                key=f"response_status_{incident_id}_{form_version}",
            )

            officer_comments = st.text_area(
                "Officer Comments",
                placeholder="General comments about this incident...",
                key=f"officer_comments_{incident_id}_{form_version}",
            )

            observations = st.text_area(
                "Observations",
                placeholder="What did you observe during inspection?",
                key=f"observations_{incident_id}_{form_version}",
            )

            actions_taken = st.text_area(
                "Actions Taken",
                placeholder="What actions were performed?",
                key=f"actions_taken_{incident_id}_{form_version}",
            )

            corrective_measures = st.text_area(
                "Corrective Measures",
                placeholder="What measures were taken to address the incident?",
                key=f"corrective_measures_{incident_id}_{form_version}",
            )

            materials_used = st.text_input(
                "Materials / Equipment Used",
                placeholder=(
                    "e.g. Protective equipment, absorbents, cleanup tools"
                ),
                key=f"materials_used_{incident_id}_{form_version}",
            )

            assigned_team = st.text_input(
                "Assigned Team / Department",
                placeholder="Name of the response team or department",
                key=f"assigned_team_{incident_id}_{form_version}",
            )

            st.divider()

            follow_up_required = st.checkbox(
                "Follow-up action required?",
                key=f"follow_up_required_{incident_id}_{form_version}",
            )

            follow_up_date = None

            if follow_up_required:

                follow_up_date = st.date_input(
                    "Follow-up Date",
                    value=None,
                    format="DD/MM/YYYY",
                    key=f"follow_up_date_{incident_id}_{form_version}",
                )

                if follow_up_date:
                    follow_up_date = follow_up_date.strftime("%Y-%m-%d")

            submitted = st.button(
                "Save Officer Response",
                type="primary",
                use_container_width=True,
                key=f"save_response_{incident_id}_{form_version}",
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
                        follow_up_date=follow_up_date,
                    )

                    st.session_state["handler_update_success"] = (
                        f"Incident #{incident_id} updated successfully. "
                        f"New status: {new_status}."
                    )

                    st.session_state[version_key] = form_version + 1

                    st.rerun()

                except (ValueError, PermissionError) as error:

                    st.error(str(error))

            # Display confirmation after successful submission
            update_message = st.session_state.pop(
                "handler_update_success",
                None,
            )

            if update_message:
                st.success(update_message)

            st.divider()

            # Activity history
            st.subheader("Incident Activity History")

            updates = get_incident_updates(incident_id)

            if updates:

                for update in updates:

                    update_title = (
                        f"{update['officer_name']} | "
                        f"{update['previous_status']} → "
                        f"{update['new_status']} | "
                        f"{format_display_datetime(update['created_at'])}"
                    )

                    with st.expander(update_title):

                        st.write("**Officer Comments**")
                        st.write(
                            update["officer_comments"]
                            or "No comments recorded."
                        )

                        st.write("**Observations**")
                        st.write(
                            update["observations"] or "Not recorded."
                        )

                        st.write("**Actions Taken**")
                        st.write(
                            update["actions_taken"] or "Not recorded."
                        )

                        st.write("**Corrective Measures**")
                        st.write(
                            update["corrective_measures"] or "Not recorded."
                        )

                        st.write("**Materials / Equipment Used**")
                        st.write(
                            update["materials_used"] or "Not recorded."
                        )

                        st.write("**Assigned Team**")
                        st.write(
                            update["assigned_team"] or "Not recorded."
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
                                + format_display_date(
                                    update["follow_up_date"]
                                )
                            )

            else:

                st.info(
                    "No officer response updates have been recorded."
                )

            # PDF export
            st.divider()

            st.subheader("Export Incident Report")

            incident_data = dict(selected_incident)

            ai_assessment = get_ai_assessment(incident_id)
            llm_assessment = get_llm_assessment(incident_id)

            pdf_data = generate_incident_pdf(
                incident_data,
                updates,
                ai_assessment=ai_assessment,
                llm_assessment=llm_assessment,
            )

            st.download_button(
                label="Download Incident Report (PDF)",
                data=pdf_data,
                file_name=f"Awn_Incident_{incident_id}.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
