
import streamlit as st
import pandas as pd
import pydeck as pdk

from datetime import date, datetime, timedelta
from database import (
    get_connection,
    get_incident_flags,
    review_incident_flag,
    reverse_points_transaction,
    get_leaderboard
)
from auth import set_user_role
from modules.ui import (
    show_header,
    show_sidebar_navigation,
    ROLE_LABELS
)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MAP_LATITUDE = 23.65
MAP_LONGITUDE = 53.70

RISK_COLORS = {
    "high": [220, 53, 69, 200],
    "medium": [255, 165, 0, 200],
    "low": [40, 167, 69, 200],
    "unknown": [128, 128, 128, 200]
}


# --------------------------------------------------
# DATA HELPERS
# --------------------------------------------------

def load_admin_analytics():

    with get_connection() as conn:

        incidents = conn.execute(
            """
            SELECT
                i.*,
                u.name AS reporter_name
            FROM incidents i
            LEFT JOIN users u
                ON i.user_id = u.user_id
            ORDER BY i.created_at DESC
            """
        ).fetchall()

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

        admin_count = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'admin'"
        ).fetchone()[0]

        ai_assessments = conn.execute(
            """
            WITH latest AS (
                SELECT *,
                    ROW_NUMBER() OVER (
                        PARTITION BY incident_id
                        ORDER BY assessed_at DESC, assessment_id DESC
                    ) AS rn
                FROM ai_assessments
            )
            SELECT *
            FROM latest
            WHERE rn = 1
            """
        ).fetchall()

        response_count = conn.execute(
            "SELECT COUNT(*) FROM incident_updates"
        ).fetchone()[0]

        resolution_stats = conn.execute(
            """
            SELECT
                COUNT(*) AS resolved_count,
                AVG(
                    (julianday(resolved_at) - julianday(created_at)) * 24
                ) AS average_hours
            FROM (
                SELECT
                    i.incident_id,
                    i.created_at,
                    MIN(iu.created_at) AS resolved_at
                FROM incidents i
                JOIN incident_updates iu
                    ON i.incident_id = iu.incident_id
                WHERE iu.new_status = 'Resolved'
                GROUP BY i.incident_id
            )
            """
        ).fetchone()

    return {
        "incidents": incidents,
        "users": users,
        "total_users": total_users,
        "admin_count": admin_count,
        "ai_assessments": ai_assessments,
        "response_count": response_count,
        "resolution_stats": resolution_stats
    }


def build_incident_dataframe(incidents):

    if not incidents:
        return pd.DataFrame()

    df = pd.DataFrame([dict(row) for row in incidents])

    df["created_at"] = pd.to_datetime(
        df["created_at"],
        errors="coerce"
    )

    df["latitude"] = pd.to_numeric(
        df["latitude"],
        errors="coerce"
    )

    df["longitude"] = pd.to_numeric(
        df["longitude"],
        errors="coerce"
    )

    df["category"] = df["category"].fillna("Unspecified")
    df["status"] = df["status"].fillna("Unknown")
    df["risk_level"] = df["risk_level"].fillna("Unknown")

    return df


def show_incident_map(df, visualization="Heatmap"):

    if df.empty:
        st.info("No incidents are available for geographic visualization.")
        return

    map_df = df.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    if map_df.empty:
        st.info("No incidents have recorded geographic coordinates.")
        return

    map_df["risk_key"] = (
        map_df["risk_level"]
        .astype(str)
        .str.lower()
    )

    map_df["color"] = map_df["risk_key"].map(
        RISK_COLORS
    ).apply(
        lambda color: color if isinstance(color, list)
        else RISK_COLORS["unknown"]
    )

    layers = []

    if visualization == "Heatmap":

        layers.append(
            pdk.Layer(
                "HeatmapLayer",
                data=map_df,
                get_position="[longitude, latitude]",
                get_weight=1,
                radius_pixels=50,
                intensity=1,
                threshold=0.05,
                pickable=True
            )
        )

    elif visualization == "Hexagon Density":

        layers.append(
            pdk.Layer(
                "HexagonLayer",
                data=map_df,
                get_position="[longitude, latitude]",
                radius=1000,
                elevation_scale=20,
                elevation_range=[0, 1000],
                extruded=True,
                coverage=0.8,
                pickable=True
            )
        )

    elif visualization == "Risk Markers":

        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                data=map_df,
                get_position="[longitude, latitude]",
                get_fill_color="color",
                get_radius=350,
                radius_min_pixels=5,
                radius_max_pixels=18,
                pickable=True,
                auto_highlight=True
            )
        )

    elif visualization == "Bubble Map":

        bubble_df = (
            map_df.groupby(
                [
                    map_df["latitude"].round(3),
                    map_df["longitude"].round(3)
                ]
            )
            .size()
            .reset_index(name="incident_count")
        )

        bubble_df.columns = [
            "latitude",
            "longitude",
            "incident_count"
        ]

        bubble_df["radius"] = (
            bubble_df["incident_count"] * 180 + 250
        )

        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                data=bubble_df,
                get_position="[longitude, latitude]",
                get_radius="radius",
                get_fill_color=[40, 130, 80, 170],
                radius_min_pixels=5,
                radius_max_pixels=35,
                pickable=True,
                auto_highlight=True
            )
        )

    view_state = pdk.ViewState(
        latitude=MAP_LATITUDE,
        longitude=MAP_LONGITUDE,
        zoom=6.5,
        pitch=35
    )

    tooltip = {
        "html": """
            <b>Incident:</b> {incident_id}<br/>
            <b>Category:</b> {category}<br/>
            <b>Risk:</b> {risk_level}<br/>
            <b>Status:</b> {status}
        """,
        "style": {
            "backgroundColor": "#1f2937",
            "color": "white"
        }
    }

    if visualization == "Bubble Map":
        tooltip = {
            "html": """
                <b>Incidents:</b> {incident_count}
            """
        }

    st.pydeck_chart(
        pdk.Deck(
            layers=layers,
            initial_view_state=view_state,
            tooltip=tooltip,
            map_style="light"
        ),
        use_container_width=True
    )

    st.caption(
        f"Displaying {len(map_df)} incidents with valid coordinates."
    )


def get_monthly_trends(df):

    today = date.today()

    months = pd.period_range(
        end=pd.Period(today, freq="M"),
        periods=12,
        freq="M"
    )

    monthly_counts = pd.Series(
        0,
        index=months,
        dtype="int64"
    )

    if not df.empty:

        valid_dates = df.dropna(subset=["created_at"]).copy()

        if not valid_dates.empty:

            valid_dates["month"] = (
                valid_dates["created_at"].dt.to_period("M")
            )

            counts = valid_dates.groupby("month").size()

            monthly_counts.update(counts)

    return pd.DataFrame({
        "Month": [
            month.strftime("%b %Y")
            for month in months
        ],
        "Reports": monthly_counts.values
    })


# --------------------------------------------------
# ADMIN DASHBOARD DESIGN HELPERS
# --------------------------------------------------

def show_admin_page_intro(title, description):

    st.markdown(
        f"""
        <div style="
            background: linear-gradient(120deg, #176B45, #2E8B57);
            padding: 22px 26px;
            border-radius: 15px;
            margin: 8px 0 22px 0;
            box-shadow: 0 4px 12px rgba(23,107,69,0.10);
        ">
            <div style="
                color: white;
                font-size: 25px;
                font-weight: 750;
            ">{title}</div>
            <div style="
                color: #E8F5EC;
                font-size: 14px;
                margin-top: 6px;
            ">{description}</div>
        </div>
        """,
        unsafe_allow_html=True
    )


def show_admin_section(title, description=None):

    st.markdown(
        f"""
        <div style="
            border-left: 4px solid #2E8B57;
            padding: 3px 0 3px 12px;
            margin: 18px 0 12px 0;
        ">
            <div style="
                color: #176B45;
                font-size: 19px;
                font-weight: 700;
            ">{title}</div>
            {
                f'<div style="color:#718078;font-size:13px;margin-top:4px;">{description}</div>'
                if description else ''
            }
        </div>
        """,
        unsafe_allow_html=True
    )


def show_admin_metrics(metrics):

    columns = st.columns(len(metrics))

    for column, (label, value, help_text) in zip(columns, metrics):

        with column:
            st.metric(
                label=label,
                value=value,
                help=help_text
            )


def show_admin_card_start():
    return st.container(border=True)


# --------------------------------------------------
# ADMINISTRATOR DASHBOARD
# --------------------------------------------------

def show_admin_dashboard():

    show_header(
        "Administrator Dashboard",
        "Environmental intelligence, platform activity and administration.",
        #show_role=True
    )

    # show_admin_page_intro(
    #     "Environmental Intelligence Centre",
    #     "Monitor environmental incidents, assess risks and oversee "
    #     "response operations across Al Dhafra."
    # )   

    page = show_sidebar_navigation(
        "AWN | ADMINISTRATOR",
        [
            "Overview",
            "Geographic Analytics",
            "Incident Trends",
            "Risk & AI Insights",
            "Response Performance",
            "User Management",
            "Rewards & Integrity"
        ],
        "admin_navigation"
    )

    page_intros = {
        "Overview": (
            "Environmental Intelligence Centre",
            "Monitor environmental incidents, assess risks and oversee "
            "response operations across Al Dhafra."
        ),
        "Geographic Analytics": (
            "Geographic Intelligence",
            "Explore incident locations, environmental hotspots and "
            "geographical risk patterns."
        ),
        "Incident Trends": (
            "Environmental Incident Trends",
            "Track reporting activity and identify changes in "
            "environmental incidents over time."
        ),
        "Risk & AI Insights": (
            "AI & Environmental Risk Intelligence",
            "Review AI assessments, risk classifications and incidents "
            "requiring human attention."
        ),
        "Response Performance": (
            "Response Operations",
            "Monitor incident resolution, officer activity and "
            "operational performance."
        ),
        "User Management": (
            "Platform Administration",
            "Manage registered users, platform access and assigned roles."
        ),
        "Rewards & Integrity": (
            "Rewards & Platform Integrity",
            "Monitor community rewards, investigate suspicious reports "
            "and maintain the integrity of the points system."
        )
    }

    intro_title, intro_description = page_intros[page]

    show_admin_page_intro(
        intro_title,
        intro_description
    )

    data = load_admin_analytics()

    df = build_incident_dataframe(data["incidents"])

    total_reports = len(df)

    resolved_count = (
        int((df["status"] == "Resolved").sum())
        if not df.empty else 0
    )

    active_statuses = [
        "Submitted",
        "Pending",
        "Under Review",
        "In Progress",
        "Assigned"
    ]

    active_count = (
        int(df["status"].isin(active_statuses).sum())
        if not df.empty else 0
    )

    high_risk_count = (
        int(
            (
                df["risk_level"]
                .astype(str)
                .str.lower() == "high"
            ).sum()
        )
        if not df.empty else 0
    )

    resolution_rate = (
        resolved_count / total_reports * 100
        if total_reports else 0
    )

   
    # --------------------------------------------------
    # 1. OVERVIEW
    # --------------------------------------------------

    if page == "Overview":

        show_admin_section(
            "Platform Overview",
            "A consolidated snapshot of environmental activity across Al Dhafra."
        )

        show_admin_metrics([
            ("Total Incidents", total_reports, "All reported environmental incidents"),
            ("Active Incidents", active_count, "Incidents requiring further action"),
            ("High-Risk Incidents", high_risk_count, "Incidents classified as high risk"),
            ("Resolution Rate", f"{resolution_rate:.1f}%", "Percentage of incidents resolved")
        ])

        st.divider()

        show_admin_section(
            "Geographic Incident Distribution",
            "Reported environmental incidents across the region."
        )

        map_df = df.dropna(
            subset=["latitude", "longitude"]
        )

        if not map_df.empty:
            st.map(
                map_df[["latitude", "longitude"]],
                use_container_width=True
            )
        else:
            st.info("No incidents with geographic coordinates are available.")

        st.divider()

        col1, col2 = st.columns(2)

        with col1:
            with show_admin_card_start():

                show_admin_section("Incident Categories")

                if not df.empty:

                    category_counts = (
                        df["category"]
                        .value_counts()
                        .rename_axis("Category")
                        .reset_index(name="Reports")
                    )

                    st.bar_chart(
                        category_counts.set_index("Category"),
                        color="#2E8B57"
                    )

                else:
                    st.info("No incident data available.")

        with col2:
            with show_admin_card_start():

                show_admin_section("Risk Distribution")

                if not df.empty:

                    risk_counts = (
                        df["risk_level"]
                        .value_counts()
                        .rename_axis("Risk Level")
                        .reset_index(name="Incidents")
                    )

                    st.bar_chart(
                        risk_counts.set_index("Risk Level"),
                        #color="#D8A45B"
                        color="#2E8B57"
                    )

                else:
                    st.info("No risk data available.")

        st.divider()

        show_admin_section(
            "Recent Environmental Reports",
            "The latest incidents submitted to Awn."
        )

        if not df.empty:

            recent = df.head(10)

            display_columns = [
                "incident_id",
                "category",
                "area",
                "risk_level",
                "status",
                "created_at"
            ]

            available_columns = [
                column for column in display_columns
                if column in recent.columns
            ]

            recent_display = recent[available_columns].copy()

            recent_display = recent_display.rename(
                columns={
                    "incident_id": "Incident ID",
                    "category": "Category",
                    "area": "Area",
                    "risk_level": "Risk",
                    "status": "Status",
                    "created_at": "Reported At"
                }
            )

            with show_admin_card_start():

                st.dataframe(
                    recent_display,
                    use_container_width=True,
                    hide_index=True
                )

        else:
            st.info("No incidents have been reported yet.")

    # --------------------------------------------------
    # 2. GEOGRAPHIC ANALYTICS
    # --------------------------------------------------

    elif page == "Geographic Analytics":

        if df.empty:

            st.info("No incident data is available.")
        else:

            geo_df = df.dropna(
                subset=["latitude", "longitude"]
            )

            show_admin_metrics([
                ("Mapped Incidents", len(geo_df), "Incidents with GPS coordinates"),
                ("High-Risk Incidents", high_risk_count, "Incidents classified as high risk"),
                (
                    "Areas Recorded",
                    df["area"].nunique() if "area" in df.columns else 0,
                    "Distinct reported areas"
                ),
                ("Categories", df["category"].nunique(), "Environmental incident categories")
            ])

            st.divider()

            # Filters
            show_admin_section(
                "Map Filters",
                "Narrow down incidents by category, risk, status and reporting period."
            )

            col1, col2 = st.columns(2)

            with col1:

                categories = [
                    "All Categories"
                ] + sorted(
                    df["category"].dropna().unique().tolist()
                )

                selected_category = st.selectbox(
                    "Incident Category",
                    categories,
                    key="admin_geo_category"
                )

            with col2:

                risks = [
                    "All Risk Levels"
                ] + sorted(
                    df["risk_level"].dropna().unique().tolist()
                )

                selected_risk = st.selectbox(
                    "Risk Level",
                    risks,
                    key="admin_geo_risk"
                )

            col1, col2 = st.columns(2)

            with col1:

                statuses = [
                    "All Statuses"
                ] + sorted(
                    df["status"].dropna().unique().tolist()
                )

                selected_status = st.selectbox(
                    "Incident Status",
                    statuses,
                    key="admin_geo_status"
                )

            with col2:

                date_options = [
                    "All Time",
                    "Last 7 Days",
                    "Last 30 Days",
                    "Last 90 Days",
                    "This Year"
                ]

                selected_period = st.selectbox(
                    "Reporting Period",
                    date_options,
                    key="admin_geo_period"
                )

            filtered_df = df.copy()

            if selected_category != "All Categories":
                filtered_df = filtered_df[
                    filtered_df["category"] == selected_category
                ]

            if selected_risk != "All Risk Levels":
                filtered_df = filtered_df[
                    filtered_df["risk_level"] == selected_risk
                ]

            if selected_status != "All Statuses":
                filtered_df = filtered_df[
                    filtered_df["status"] == selected_status
                ]

            today = date.today()

            if selected_period != "All Time":

                if selected_period == "Last 7 Days":
                    start_date = today - timedelta(days=7)

                elif selected_period == "Last 30 Days":
                    start_date = today - timedelta(days=30)

                elif selected_period == "Last 90 Days":
                    start_date = today - timedelta(days=90)

                else:
                    start_date = date(today.year, 1, 1)

                filtered_df = filtered_df[
                    filtered_df["created_at"].dt.date >= start_date
                ]

            st.divider()

            show_admin_section(
                "Geographic Visualization",
                "Choose how incident locations and concentrations are displayed."
            )

            col1, col2 = st.columns([2, 1])

            with col1:

                visualization = st.selectbox(
                    "Map Visualization",
                    [
                        "Heatmap",
                        "Hexagon Density",
                        "Risk Markers",
                        "Bubble Map"
                    ],
                    key="admin_geo_visualization"
                )

            with col2:

                show_admin_metrics([
                    ("Filtered Incidents", len(filtered_df), "Incidents matching the selected filters")
                ])

            show_incident_map(
                filtered_df,
                visualization
            )

            st.divider()

            show_admin_section(
                "Incident Distribution by Area",
                "Compare reported incidents across different areas."
            )

            if (
                not filtered_df.empty
                and "area" in filtered_df.columns
            ):

                area_counts = (
                    filtered_df["area"]
                    .fillna("Unspecified")
                    .value_counts()
                    .rename_axis("Area")
                    .reset_index(name="Incidents")
                )

                st.bar_chart(
                    area_counts.set_index("Area")
                )

            else:
                st.info("No area distribution data available.")

    # --------------------------------------------------
    # 3. INCIDENT TRENDS
    # --------------------------------------------------

    elif page == "Incident Trends":

        if df.empty:

            st.info("No incident data is available.")
        else:

            show_admin_section(
                "Monthly Incident Reports",
                "Reporting volume over the last 12 months."
            )

            monthly_df = get_monthly_trends(df)

            st.bar_chart(
                monthly_df.set_index("Month"),
                y="Reports",
                use_container_width=True
            )

            st.caption(
                "All 12 months are displayed, including months "
                "with zero reports."
            )

            st.divider()

            show_admin_section(
                "Incident Reporting by Category",
                "Compare reporting activity across environmental incident categories."
            )

            category_trend = (
                df.dropna(subset=["created_at"])
                .assign(
                    Month=lambda x: (
                        x["created_at"].dt.strftime("%b %Y")
                    )
                )
                .groupby(["Month", "category"])
                .size()
                .unstack(fill_value=0)
            )

            if not category_trend.empty:

                st.bar_chart(
                    category_trend,
                    use_container_width=True
                )

            st.divider()

            show_admin_section(
                "Daily Reporting Activity",
                "Daily incident submissions over the latest 30 days."
            )

            daily_df = (
                df.dropna(subset=["created_at"])
                .assign(
                    Day=lambda x: (
                        x["created_at"].dt.strftime("%Y-%m-%d")
                    )
                )
                .groupby("Day")
                .size()
                .reset_index(name="Reports")
                .sort_values("Day")
                .tail(30)
            )

            if not daily_df.empty:

                st.line_chart(
                    daily_df.set_index("Day"),
                    use_container_width=True
                )

    # --------------------------------------------------
    # 4. RISK & AI INSIGHTS
    # --------------------------------------------------

    elif page == "Risk & AI Insights":

        # show_admin_section(
        #     "Environmental Risk & AI Intelligence",
        #     "Review incident risk classifications, AI assessment results "
        #     "and incidents requiring human attention."
        # )
        
        ai_df = pd.DataFrame(
            [dict(row) for row in data["ai_assessments"]]
        )

        completed_ai = (
            int(
                (
                    ai_df["assessment_status"] == "Completed"
                ).sum()
            )
            if (
                not ai_df.empty
                and "assessment_status" in ai_df.columns
            )
            else 0
        )

        human_review_count = (
            int(
                ai_df["requires_human_review"]
                .fillna(0)
                .astype(int)
                .sum()
            )
            if (
                not ai_df.empty
                and "requires_human_review" in ai_df.columns
            )
            else 0
        )

        show_admin_metrics([
            (
                "High-Risk Incidents",
                high_risk_count,
                "Incidents classified as high risk"
            ),
            (
                "Completed AI Assessments",
                completed_ai,
                "AI assessments successfully completed"
            ),
            (
                "Human Review Required",
                human_review_count,
                "Assessments flagged for officer verification"
            )
        ])

        st.divider()

        col1, col2 = st.columns(2)

        with col1:

            show_admin_section("Incident Risk Distribution")

            if not df.empty:

                risk_counts = (
                    df["risk_level"]
                    .value_counts()
                    .rename_axis("Risk Level")
                    .reset_index(name="Incidents")
                )

                st.bar_chart(
                    risk_counts.set_index("Risk Level")
                )

            else:
                st.info("No risk data available.")

        with col2:

            show_admin_section("AI-Detected Categories")

            if (
                not ai_df.empty
                and "detected_category" in ai_df.columns
            ):

                completed = ai_df[
                    ai_df["assessment_status"] == "Completed"
                ] if "assessment_status" in ai_df.columns else ai_df

                ai_categories = (
                    completed["detected_category"]
                    .fillna("Unclassified")
                    .value_counts()
                    .rename_axis("Detected Category")
                    .reset_index(name="Assessments")
                )

                st.bar_chart(
                    ai_categories.set_index("Detected Category")
                )

            else:
                st.info("No AI assessment data available.")

        st.divider()

        show_admin_section("Latest AI Assessment Results")

        if not ai_df.empty:

            columns = [
                "incident_id",
                "detected_category",
                "suggested_risk",
                "confidence",
                "assessment_status",
                "requires_human_review",
                "assessed_at"
            ]

            available = [
                column for column in columns
                if column in ai_df.columns
            ]

            display_df = ai_df[available].copy()

            display_df = display_df.rename(
                columns={
                    "incident_id": "Incident ID",
                    "detected_category": "Detected Category",
                    "suggested_risk": "Suggested Risk",
                    "confidence": "Confidence",
                    "assessment_status": "Assessment Status",
                    "requires_human_review": "Human Review Required",
                    "assessed_at": "Assessed At"
                }
            )

            st.dataframe(
                display_df,
                use_container_width=True,
                hide_index=True
            )

        else:
            st.info("No AI assessments have been recorded.")

    # --------------------------------------------------
    # 5. RESPONSE PERFORMANCE
    # --------------------------------------------------

    elif page == "Response Performance":

        resolution_stats = data["resolution_stats"]

        average_hours = resolution_stats["average_hours"]

        show_admin_section(
            "Response Performance Overview",
            "Key indicators for incident resolution and officer activity."
        )

        show_admin_metrics([
            ("Total Incidents", total_reports, "All reported incidents"),
            ("Resolved Incidents", resolved_count, "Incidents marked as resolved"),
            ("Recorded Officer Updates", data["response_count"], "Total officer response updates"),
            ("Resolution Rate", f"{resolution_rate:.1f}%", "Percentage of incidents resolved")
        ])

        st.divider()

        show_admin_section(
            "Resolution Time",
            "Time taken to resolve incidents based on recorded officer updates."
        )

        show_admin_metrics([
            (
                "Tracked Resolutions",
                resolution_stats["resolved_count"],
                "Incidents with a recorded resolution update"
            ),
            (
                "Average Resolution Time",
                (
                    f"{average_hours:.1f} hours"
                    if average_hours is not None
                    else "N/A"
                ),
                "Average time between incident submission and resolution"
            )
        ])

        st.caption(
            "Resolution time is measured from incident submission "
            "to the first officer update marking it as Resolved."
        )

        st.divider()

        show_admin_section(
            "Incident Status Distribution",
            "Current distribution of incidents by operational status."
        )

        if not df.empty:

            status_counts = (
                df["status"]
                .value_counts()
                .rename_axis("Status")
                .reset_index(name="Incidents")
            )

            st.bar_chart(
                status_counts.set_index("Status")
            )

        st.divider()

        show_admin_section(
            "Officer Activity",
            "Recorded updates and resolutions by Response Officer."
        )

        with get_connection() as conn:

            officer_activity = conn.execute(
                """
                SELECT
                    u.name AS officer,
                    COUNT(iu.update_id) AS updates,
                    COUNT(
                        CASE
                            WHEN iu.new_status = 'Resolved'
                            THEN 1
                        END
                    ) AS resolutions
                FROM incident_updates iu
                JOIN users u
                    ON iu.officer_id = u.user_id
                GROUP BY u.user_id, u.name
                ORDER BY updates DESC
                """
            ).fetchall()

        if officer_activity:

            officer_df = pd.DataFrame(
                [dict(row) for row in officer_activity]
            )

            officer_df = officer_df.rename(
                columns={
                    "officer": "Response Officer",
                    "updates": "Recorded Updates",
                    "resolutions": "Resolved Incidents"
                }
            )

            st.dataframe(
                officer_df,
                use_container_width=True,
                hide_index=True
            )

        else:
            st.info("No officer activity has been recorded yet.")

    # --------------------------------------------------
    # 6. USER MANAGEMENT
    # --------------------------------------------------

    elif page == "User Management":

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Registered Users",
            data["total_users"]
        )

        col2.metric(
            "Environmental Reports",
            total_reports
        )

        col3.metric(
            "Administrators",
            data["admin_count"]
        )

        st.divider()

        with st.expander(
            "Registered Users — Show/Hide",
            expanded=False
        ):

            st.dataframe(
                [
                    {
                        "User ID": row["user_id"],
                        "Name": row["name"],
                        "Email": row["email"],
                        "Role": ROLE_LABELS.get(
                            row["role"],
                            row["role"]
                        ),
                        "Registered": row["created_at"]
                    }
                    for row in data["users"]
                ],
                use_container_width=True,
                hide_index=True
            )

        st.divider()

        show_admin_section(
            "Manage User Roles",
            "Assign platform access and responsibilities to registered users."
        )

        eligible_users = [
            dict(row)
            for row in data["users"]
            if row["user_id"] != st.session_state.user["user_id"]
        ]

        if not eligible_users:

            st.info("No other users are available to manage.")

        else:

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

                if (
                    selected_user["role"] == "admin"
                    and new_role != "admin"
                    and data["admin_count"] <= 1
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
                            f"{selected_user['name']}'s role was "
                            f"updated to {ROLE_LABELS[new_role]}."
                        )

                        st.rerun()

                    else:
                        st.error(message)

        if st.session_state.get("role_update_message"):

            st.success(
                st.session_state.role_update_message
            )

            del st.session_state["role_update_message"]

    # --------------------------------------------------
    # 7. REWARDS & PLATFORM INTEGRITY
    # --------------------------------------------------

    elif page == "Rewards & Integrity":

        admin_id = st.session_state.user["user_id"]

        # --------------------------------------------------
        # COMMUNITY LEADERBOARD
        # --------------------------------------------------

        show_admin_section(
            "Community Leaderboard",
            "Recognize users contributing to environmental reporting."
        )

        leaderboard = get_leaderboard(20)

        if leaderboard:

            leaderboard_df = pd.DataFrame(
                [dict(row) for row in leaderboard]
            )

            leaderboard_df.insert(
                0,
                "Rank",
                range(1, len(leaderboard_df) + 1)
            )

            leaderboard_df = leaderboard_df.rename(
                columns={
                    "name": "Contributor",
                    "points": "Points",
                    "reports": "Reports",
                    "verified_reports": "Verified Reports"
                }
            )

            display_columns = [
                "Rank",
                "Contributor",
                "Points",
                "Reports",
                "Verified Reports"
            ]

            st.dataframe(
                leaderboard_df[display_columns],
                use_container_width=True,
                hide_index=True
            )

        else:
            st.info("No community reward activity is available yet.")

        st.divider()

        # --------------------------------------------------
        # INCIDENT FLAGS
        # --------------------------------------------------

        show_admin_section(
            "Incident Integrity Review",
            "Investigate reports flagged by the platform's duplicate "
            "and suspicious activity checks."
        )

        open_flags = [
            dict(flag)
            for flag in get_incident_flags(status="Open")
        ]

        if open_flags:

            st.warning(
                f"{len(open_flags)} incident flag(s) require review."
            )

            selected_flag = st.selectbox(
                "Select a flagged report",
                open_flags,
                format_func=lambda flag: (
                    f"Flag #{flag['flag_id']} | "
                    f"Incident #{flag['incident_id']} | "
                    f"{flag['flag_type']}"
                ),
                key="admin_selected_flag"
            )

            with st.container(border=True):

                st.markdown(
                    f"**Flag #{selected_flag['flag_id']}**"
                )

                col1, col2 = st.columns(2)

                with col1:
                    st.write(
                        f"**Incident:** "
                        f"#{selected_flag['incident_id']}"
                    )
                    st.write(
                        f"**Flag Type:** "
                        f"{selected_flag['flag_type']}"
                    )

                with col2:
                    st.write(
                        f"**Related Incident:** "
                        f"{selected_flag['related_incident_id'] or 'N/A'}"
                    )
                    st.write(
                        f"**Reporter:** "
                        f"{selected_flag['reporter_name'] or 'Unknown'}"
                    )

                st.write(
                    f"**Description:** "
                    f"{selected_flag['description'] or 'No details available'}"
                )

                st.caption(
                    f"Flag created: {selected_flag['created_at']}"
                )

                col1, col2 = st.columns(2)

                with col1:

                    if st.button(
                        "Mark as Reviewed",
                        key=f"review_flag_{selected_flag['flag_id']}",
                        use_container_width=True
                    ):

                        success = review_incident_flag(
                            selected_flag["flag_id"],
                            admin_id,
                            "Reviewed"
                        )

                        if success:
                            st.success("Flag marked as reviewed.")
                            st.rerun()
                        else:
                            st.error("Unable to update this flag.")

                with col2:

                    if st.button(
                        "Mark as False Positive",
                        key=f"false_flag_{selected_flag['flag_id']}",
                        use_container_width=True
                    ):

                        success = review_incident_flag(
                            selected_flag["flag_id"],
                            admin_id,
                            "False Positive"
                        )

                        if success:
                            st.success("Flag marked as a false positive.")
                            st.rerun()
                        else:
                            st.error("Unable to update this flag.")

        else:
            st.success("No open incident flags require review.")

        st.divider()

        # --------------------------------------------------
        # POINTS MANAGEMENT
        # --------------------------------------------------

        show_admin_section(
            "Points Management",
            "Review points awarded to contributors and reverse "
            "incorrect transactions when necessary."
        )

        with get_connection() as conn:

            transactions = conn.execute(
                """
                SELECT
                    pl.transaction_id,
                    pl.user_id,
                    u.name AS contributor,
                    pl.incident_id,
                    pl.points,
                    pl.reward_type,
                    pl.reason,
                    pl.created_at
                FROM points_ledger pl
                JOIN users u
                    ON pl.user_id = u.user_id
                WHERE pl.points > 0
                    AND pl.reward_type != 'reversal'
                    AND NOT EXISTS (
                        SELECT 1
                        FROM points_ledger reversal
                        WHERE reversal.reversal_of_transaction_id =
                            pl.transaction_id
                    )
                ORDER BY pl.created_at DESC
                """
            ).fetchall()
            transactions = [
                dict(transaction)
                for transaction in transactions
            ]

        if transactions:

            selected_transaction = st.selectbox(
                "Select a points transaction to reverse",
                transactions,
                format_func=lambda transaction: (
                    f"Transaction #{transaction['transaction_id']} | "
                    f"{transaction['contributor']} | "
                    f"Incident #{transaction['incident_id']} | "
                    f"+{transaction['points']} points"
                ),
                key="admin_selected_transaction"
            )

            with st.container(border=True):

                st.write(
                    f"**Contributor:** "
                    f"{selected_transaction['contributor']}"
                )

                st.write(
                    f"**Incident:** "
                    f"#{selected_transaction['incident_id']}"
                )

                st.write(
                    f"**Reward Type:** "
                    f"{selected_transaction['reward_type']}"
                )

                st.write(
                    f"**Points Awarded:** "
                    f"+{selected_transaction['points']}"
                )

                st.write(
                    f"**Reason:** "
                    f"{selected_transaction['reason']}"
                )

                st.caption(
                    f"Transaction date: "
                    f"{selected_transaction['created_at']}"
                )

                reversal_reason = st.text_area(
                    "Reason for reversal",
                    key="admin_reversal_reason"
                )

                if st.button(
                    "Reverse Points",
                    type="secondary",
                    key="admin_reverse_points"
                ):

                    if not reversal_reason.strip():

                        st.error(
                            "Please provide a reason for reversing points."
                        )

                    else:

                        success, message = reverse_points_transaction(
                            selected_transaction["transaction_id"],
                            admin_id,
                            reversal_reason.strip()
                        )

                        if success:
                            st.success(message)
                            st.rerun()
                        else:
                            st.error(message)

        else:
            st.info("There are no eligible points transactions to reverse.")

        st.divider()

        # --------------------------------------------------
        # REWARDS AUDIT TRAIL
        # --------------------------------------------------

        show_admin_section(
            "Rewards Audit Trail",
            "A record of all points awards and reversals."
        )

        with get_connection() as conn:

            audit_records = conn.execute(
                """
                SELECT
                    pl.transaction_id,
                    u.name AS contributor,
                    pl.incident_id,
                    pl.points,
                    pl.reward_type,
                    pl.reason,
                    pl.reversal_of_transaction_id,
                    pl.created_at
                FROM points_ledger pl
                JOIN users u
                    ON pl.user_id = u.user_id
                ORDER BY pl.created_at DESC
                LIMIT 200
                """
            ).fetchall()

        if audit_records:

            audit_df = pd.DataFrame(
                [dict(row) for row in audit_records]
            )

            audit_df = audit_df.rename(
                columns={
                    "transaction_id": "Transaction ID",
                    "contributor": "Contributor",
                    "incident_id": "Incident ID",
                    "points": "Points",
                    "reward_type": "Reward Type",
                    "reason": "Reason",
                    "reversal_of_transaction_id": "Reversal Of",
                    "created_at": "Date"
                }
            )

            st.dataframe(
                audit_df,
                use_container_width=True,
                hide_index=True
            )

        else:
            st.info("No reward transactions have been recorded.")
