# --------------------------------------------------
# INCIDENT HANDLER DASHBOARD
# --------------------------------------------------

import streamlit as st

from database import (
    get_connection,
    record_incident_update,
    get_ai_assessment,
    get_llm_assessment,
    get_incident_updates
)

from modules.date_utils import (
    format_display_date,
    format_display_datetime
)

from modules.pdf_reports import generate_incident_pdf
from modules.ui import show_header

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def show_handler_dashboard():

    # Retrieve confirmation after successful submission.
    update_message = st.session_state.pop(
        "handler_update_success",
        None
    )

    show_header(
        "Response Officer Dashboard",
        "Review environmental reports and manage incident responses."
    )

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
                "Submitted": format_display_date(row["created_at"])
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
    col2.write(format_display_datetime(selected_incident["created_at"]))

    st.write("**Description**")
    st.write(
        selected_incident["description"]
        or "No description provided."
    )

    st.markdown("**Location Details**")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Area / Locality**")
        st.write(selected_incident["area"] or "Not specified")

        st.markdown("**Nearby Landmark**")
        st.write(selected_incident["landmark"] or "Not specified")

    with col2:
        st.markdown("**Specific Location**")
        st.write(
            selected_incident["location_description"]
            or "Not specified"
        )

        st.markdown("**Waste Type**")
        st.write(selected_incident["waste_type"] or "Not specified")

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

    # --------------------------------------------------
    # AI Image Assessment
    # --------------------------------------------------

    st.markdown("---")
    st.subheader("AI Image Assessment")

    ai_assessment = get_ai_assessment(
        selected_incident["incident_id"]
    )

    if ai_assessment:

        if ai_assessment["assessment_status"] == "Failed":
            st.warning("AI image analysis could not be completed.")

        else:
            if ai_assessment["is_waste_detected"] == 1:
                st.success("Potential environmental waste detected.")
            elif ai_assessment["is_waste_detected"] == 0:
                st.warning("Image may not show a supported waste category.")
            else:
                st.info("Waste detection result is unavailable.")

            col1, col2 = st.columns(2)

            with col1:
                st.markdown("**AI-Detected Category**")
                st.write(
                    ai_assessment["detected_category"]
                    or "Not available"
                )

                st.markdown("**Similarity Score**")
                if ai_assessment["confidence"] is not None:
                    st.write(
                        f'{ai_assessment["confidence"]:.3f}'
                    )
                else:
                    st.write("Not available")

            with col2:
                st.markdown("**Suggested Risk**")
                st.write(
                    ai_assessment["suggested_risk"]
                    or "Not assessed"
                )

                st.markdown("**Human Review Required**")
                st.write(
                    "Yes"
                    if ai_assessment["requires_human_review"]
                    else "No"
                )

            st.markdown("**AI Observations**")
            st.write(
                ai_assessment["observations"]
                or "No observations available."
            )

            st.markdown("**Recommended Action**")
            st.write(
                ai_assessment["recommended_action"]
                or "No recommendation available."
            )

            st.caption(
                f'Model: {ai_assessment["model_name"] or "Unknown"}'
            )

    else:
        st.info(
            "AI assessment has not yet been generated for this incident."
        )


    # --------------------------------------------------
    # Local LLM Environmental Assessment
    # --------------------------------------------------

    st.markdown("---")
    st.subheader("Environmental Assessment (Local AI)")

    llm_assessment = get_llm_assessment(
        selected_incident["incident_id"]
    )

    if llm_assessment:

        if llm_assessment["assessment_status"] == "Failed":
            st.warning(
                "Local AI environmental assessment could not be completed."
            )

        else:
            with st.expander("View Environmental Assessment", expanded=True):

                st.markdown("**AI Observations**")
                st.write(
                    llm_assessment["observations"]
                    or "Not available"
                )

                st.markdown("**Potential Environmental Concerns**")
                st.write(
                    llm_assessment["potential_concerns"]
                    or "None identified"
                )

                st.markdown("**Missing Information**")
                st.write(
                    llm_assessment["missing_information"]
                    or "None identified"
                )

                st.markdown("**Recommended Actions**")
                st.write(
                    llm_assessment["recommended_actions"]
                    or "No recommendations available"
                )

                st.caption(
                    f'Model: {llm_assessment["model_name"] or "Unknown"}'
                )

    else:
        st.info(
            "Local AI environmental assessment is not available for this incident."
        )

    
    # Incident photograph
    st.divider()
    st.write("**Reported Photograph**")

    image_path = selected_incident["image_path"]

    if image_path:

        full_image_path = Path(__file__).resolve().parent / image_path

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

    statuses = [
        "Submitted",
        "Under Review",
        "In Progress",
        "Resolved",
        "Rejected"
    ]

    current_status = selected_incident["status"]

    current_index = (
        statuses.index(current_status)
        if current_status in statuses
        else 0
    )

    # Unique form version for resetting widgets after saving.
    version_key = f"response_form_version_{incident_id}"

    form_version = st.session_state.get(version_key, 0)

    # Officer response section
    st.subheader("Record Officer Response")

    st.caption(
        "Record your findings and actions. Each submission "
        "will be retained in the incident activity history."
    )

    new_status = st.selectbox(
        "Incident Status",
        statuses,
        index=current_index,
        key=f"response_status_{incident_id}_{form_version}"
    )

    officer_comments = st.text_area(
        "Officer Comments",
        placeholder="General comments about this incident...",
        key=f"officer_comments_{incident_id}_{form_version}"
    )

    observations = st.text_area(
        "Observations",
        placeholder="What did you observe during inspection?",
        key=f"observations_{incident_id}_{form_version}"
    )

    actions_taken = st.text_area(
        "Actions Taken",
        placeholder="What actions were performed?",
        key=f"actions_taken_{incident_id}_{form_version}"
    )

    corrective_measures = st.text_area(
        "Corrective Measures",
        placeholder="What measures were taken to address the incident?",
        key=f"corrective_measures_{incident_id}_{form_version}"
    )

    materials_used = st.text_input(
        "Materials / Equipment Used",
        placeholder="e.g. Protective equipment, absorbents, cleanup tools",
        key=f"materials_used_{incident_id}_{form_version}"
    )

    assigned_team = st.text_input(
        "Assigned Team / Department",
        placeholder="Name of the response team or department",
        key=f"assigned_team_{incident_id}_{form_version}"
    )

    # Follow-up section
    st.divider()

    follow_up_required = st.checkbox(
        "Follow-up action required?",
        key=f"follow_up_required_{incident_id}_{form_version}"
    )

    follow_up_date = None

    if follow_up_required:

        follow_up_date = st.date_input(
            "Follow-up Date",
            value=None,
            format="DD/MM/YYYY",
            key=f"follow_up_date_{incident_id}_{form_version}"
        )

        if follow_up_date:
            follow_up_date = follow_up_date.strftime("%Y-%m-%d")

    # Save response
    submitted = st.button(
        "Save Officer Response",
        type="primary",
        use_container_width=True,
        key=f"save_response_{incident_id}_{form_version}"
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

            st.session_state[version_key] = form_version + 1

            st.rerun()

        except (ValueError, PermissionError) as error:

            st.error(str(error))

    # Display confirmation immediately below Save button.
    if update_message:
        st.success(update_message)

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
                f"{format_display_datetime(update['created_at'])}"
            )

            with st.expander(update_title):

                st.write("**Officer Comments**")
                st.write(update["officer_comments"] or "No comments recorded.")

                st.write("**Observations**")
                st.write(update["observations"] or "Not recorded.")

                st.write("**Actions Taken**")
                st.write(update["actions_taken"] or "Not recorded.")

                st.write("**Corrective Measures**")
                st.write(update["corrective_measures"] or "Not recorded.")

                st.write("**Materials / Equipment Used**")
                st.write(update["materials_used"] or "Not recorded.")

                st.write("**Assigned Team**")
                st.write(update["assigned_team"] or "Not recorded.")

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
