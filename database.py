import sqlite3
import re
import hashlib
import math

from datetime import datetime, timedelta, time, timezone
from zoneinfo import ZoneInfo

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_DIR = BASE_DIR / "database"
DB_PATH = DB_DIR / "awn.db"

DB_DIR.mkdir(exist_ok=True)

VALID_STATUSES = (
    "Submitted",
    "Pending",
    "Under Review",
    "In Progress",
    "Assigned",
    "Resolved",
    "Rejected"
)


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def set_user_role(email, new_role):

    valid_roles = ("user", "handler", "admin")

    if new_role not in valid_roles:
        return False, "Invalid role selected."

    try:
        with get_connection() as conn:

            user = conn.execute(
                "SELECT user_id FROM users WHERE email = ?",
                (email,)
            ).fetchone()

            if not user:
                return False, "User not found."

            conn.execute(
                """
                UPDATE users
                SET role = ?
                WHERE email = ?
                """,
                (new_role, email)
            )

        return True, "User role updated successfully."

    except sqlite3.Error as e:
        return False, f"Database error: {e}"


def init_db():

    with get_connection() as conn:

        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash BLOB NOT NULL,
            points INTEGER DEFAULT 0,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS incidents (
            incident_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT,
            description TEXT,
            latitude REAL,
            longitude REAL,
            risk_level TEXT,
            image_path TEXT,
            status TEXT DEFAULT 'Submitted',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS ai_assessments (
            assessment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id INTEGER NOT NULL,
            detected_category TEXT,
            suggested_risk TEXT,
            confidence REAL,
            observations TEXT,
            recommended_action TEXT,
            requires_human_review INTEGER DEFAULT 0,
            assessed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (incident_id) REFERENCES incidents(incident_id)
        );

                CREATE TABLE IF NOT EXISTS llm_assessments (
            llm_assessment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id INTEGER NOT NULL,
            model_name TEXT,
            observations TEXT,
            potential_concerns TEXT,
            missing_information TEXT,
            recommended_actions TEXT,
            assessment_status TEXT DEFAULT 'Pending',
            assessed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (incident_id)
                REFERENCES incidents(incident_id)
        );

        CREATE TABLE IF NOT EXISTS points_ledger (
            transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            incident_id INTEGER,
            points INTEGER NOT NULL,
            reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id),
            FOREIGN KEY (incident_id) REFERENCES incidents(incident_id)
        );

        CREATE TABLE IF NOT EXISTS notifications (
            notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id INTEGER,
            recipient TEXT,
            status TEXT DEFAULT 'Pending',
            sent_at TIMESTAMP,
            FOREIGN KEY (incident_id) REFERENCES incidents(incident_id)
        );

        CREATE TABLE IF NOT EXISTS incident_updates (
            update_id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id INTEGER NOT NULL,
            officer_id INTEGER NOT NULL,
            previous_status TEXT,
            new_status TEXT NOT NULL,
            officer_comments TEXT,
            observations TEXT,
            actions_taken TEXT,
            corrective_measures TEXT,
            materials_used TEXT,
            assigned_team TEXT,
            follow_up_required INTEGER DEFAULT 0,
            follow_up_date TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (incident_id)
                REFERENCES incidents(incident_id),
            FOREIGN KEY (officer_id)
                REFERENCES users(user_id)
        );

        CREATE INDEX IF NOT EXISTS idx_incident_updates_incident
        ON incident_updates(incident_id);

        CREATE INDEX IF NOT EXISTS idx_incidents_status
        ON incidents(status);
        """)

        # Migrate existing AI assessments table.
        assessment_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(ai_assessments)"
            ).fetchall()
        }

        new_assessment_columns = {
            "model_name": "TEXT",
            "assessment_status": "TEXT DEFAULT 'Pending'",
            "is_waste_detected": "INTEGER"
        }

        for column_name, column_type in new_assessment_columns.items():
            if column_name not in assessment_columns:
                conn.execute(
                    f"ALTER TABLE ai_assessments ADD COLUMN "
                    f"{column_name} {column_type}"
                )
        
        # Migrate existing users table if required.
        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(users)"
            ).fetchall()
        }

        if "role" not in columns:
            conn.execute(
                """
                ALTER TABLE users
                ADD COLUMN role TEXT NOT NULL DEFAULT 'user'
                """
            )

        conn.execute("""
            UPDATE users
            SET role = 'user'
            WHERE role IS NULL
               OR role NOT IN ('user', 'admin', 'handler')
        """)


        # Migrate existing incidents table if required.
        incident_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(incidents)"
            ).fetchall()
        }

        new_incident_columns = {
            "area": "TEXT",
            "location_description": "TEXT",
            "landmark": "TEXT",
            "waste_type": "TEXT",
            "estimated_quantity": "REAL",
            "quantity_unit": "TEXT",
            "affected_area": "REAL",
            "affected_area_unit": "TEXT"
        }

        for column_name, column_type in new_incident_columns.items():

            if column_name not in incident_columns:
                conn.execute(
                    f"ALTER TABLE incidents ADD COLUMN {column_name} {column_type}"
                )

        ensure_rewards_schema(conn)

        
def create_incident(
    user_id,
    category,
    description,
    latitude,
    longitude,
    risk_level,
    image_path,
    area,
    location_description,
    landmark=None,
    waste_type=None,
    estimated_quantity=None,
    quantity_unit=None,
    affected_area=None,
    affected_area_unit=None
):

    with get_connection() as conn:

        cursor = conn.execute(
            """
            INSERT INTO incidents (
                user_id,
                category,
                description,
                latitude,
                longitude,
                risk_level,
                image_path,
                area,
                location_description,
                landmark,
                waste_type,
                estimated_quantity,
                quantity_unit,
                affected_area,
                affected_area_unit
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                category,
                description,
                latitude,
                longitude,
                risk_level,
                image_path,
                area,
                location_description,
                landmark,
                waste_type,
                estimated_quantity,
                quantity_unit,
                affected_area,
                affected_area_unit
            )
        )

        return cursor.lastrowid


def get_user_incidents(user_id):

    with get_connection() as conn:

        return conn.execute(
            """
            SELECT *
            FROM incidents
            WHERE user_id = ?
            ORDER BY created_at DESC
            """,
            (user_id,)
        ).fetchall()


def get_all_incidents():

    with get_connection() as conn:

        return conn.execute(
            """
            SELECT
                incidents.*,
                users.name AS reporter_name,
                users.email AS reporter_email
            FROM incidents
            JOIN users
                ON incidents.user_id = users.user_id
            ORDER BY incidents.created_at DESC
            """
        ).fetchall()


def save_ai_assessment(
    incident_id,
    analysis
):

    with get_connection() as conn:

        cursor = conn.execute(
            """
            INSERT INTO ai_assessments (
                incident_id,
                detected_category,
                suggested_risk,
                confidence,
                observations,
                recommended_action,
                requires_human_review,
                model_name,
                assessment_status,
                is_waste_detected
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_id,
                analysis.get("detected_category"),
                analysis.get("suggested_risk"),
                analysis.get("confidence"),
                analysis.get("observations"),
                analysis.get("recommended_action"),
                int(bool(analysis.get("requires_human_review", True))),
                analysis.get("model_name"),
                (
                    "Failed"
                    if analysis.get("detected_category") == "Analysis unavailable"
                    else "Completed"
                ),
                (
                    None
                    if analysis.get("is_waste_detected") is None
                    else int(analysis.get("is_waste_detected"))
                )
            )
        )

        return cursor.lastrowid


def get_ai_assessment(incident_id):

    with get_connection() as conn:

        return conn.execute(
            """
            SELECT *
            FROM ai_assessments
            WHERE incident_id = ?
            ORDER BY assessed_at DESC, assessment_id DESC
            LIMIT 1
            """,
            (incident_id,)
        ).fetchone()


def save_llm_assessment(incident_id, llm_result):

    analysis = llm_result.get("analysis") or {}

    with get_connection() as conn:

        cursor = conn.execute(
            """
            INSERT INTO llm_assessments (
                incident_id,
                model_name,
                observations,
                potential_concerns,
                missing_information,
                recommended_actions,
                assessment_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_id,
                llm_result.get("model_name"),
                analysis.get("observations"),
                analysis.get("potential_concerns"),
                analysis.get("missing_information"),
                analysis.get("recommended_actions"),
                llm_result.get("status", "Failed")
            )
        )

        return cursor.lastrowid


def get_llm_assessment(incident_id):

    with get_connection() as conn:

        return conn.execute(
            """
            SELECT *
            FROM llm_assessments
            WHERE incident_id = ?
            ORDER BY assessed_at DESC, llm_assessment_id DESC
            LIMIT 1
            """,
            (incident_id,)
        ).fetchone()


def update_incident_status(incident_id, status):

    if status not in VALID_STATUSES:
        return False

    with get_connection() as conn:

        cursor = conn.execute(
            """
            UPDATE incidents
            SET status = ?
            WHERE incident_id = ?
            """,
            (status, incident_id)
        )

        return cursor.rowcount > 0


def record_incident_update(
    incident_id,
    officer_id,
    new_status,
    officer_comments="",
    observations="",
    actions_taken="",
    corrective_measures="",
    materials_used="",
    assigned_team="",
    follow_up_required=False,
    follow_up_date=None
):
    """
    Save the officer's response and incident status
    together in one database transaction.
    """

    if new_status not in VALID_STATUSES:
        raise ValueError("Invalid incident status.")

    if not any([
        officer_comments.strip(),
        observations.strip(),
        actions_taken.strip(),
        corrective_measures.strip()
    ]):
        raise ValueError(
            "Please enter at least one response or observation."
        )

    with get_connection() as conn:

        officer = conn.execute(
            """
            SELECT role
            FROM users
            WHERE user_id = ?
            """,
            (officer_id,)
        ).fetchone()

        if not officer or officer["role"] not in (
            "handler",
            "admin"
        ):
            raise PermissionError(
                "Only Response Officers and Admins can update incidents."
            )

        incident = conn.execute(
            """
            SELECT status
            FROM incidents
            WHERE incident_id = ?
            """,
            (incident_id,)
        ).fetchone()

        if not incident:
            raise ValueError("Incident not found.")

        previous_status = incident["status"]

        conn.execute(
            """
            UPDATE incidents
            SET status = ?
            WHERE incident_id = ?
            """,
            (new_status, incident_id)
        )

        cursor = conn.execute(
            """
            INSERT INTO incident_updates (
                incident_id,
                officer_id,
                previous_status,
                new_status,
                officer_comments,
                observations,
                actions_taken,
                corrective_measures,
                materials_used,
                assigned_team,
                follow_up_required,
                follow_up_date
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_id,
                officer_id,
                previous_status,
                new_status,
                officer_comments.strip(),
                observations.strip(),
                actions_taken.strip(),
                corrective_measures.strip(),
                materials_used.strip(),
                assigned_team.strip(),
                int(follow_up_required),
                follow_up_date or None
            )
        )

        return cursor.lastrowid


def get_incident_updates(incident_id):

    with get_connection() as conn:

        return conn.execute(
            """
            SELECT
                iu.*,
                u.name AS officer_name,
                u.email AS officer_email
            FROM incident_updates iu
            JOIN users u
                ON iu.officer_id = u.user_id
            WHERE iu.incident_id = ?
            ORDER BY iu.created_at DESC, iu.update_id DESC
            """,
            (incident_id,)
        ).fetchall()





def get_habib_database_context(
    question,
    previous_question=None,
    active_incident_id=None
):
    """
    SQL-first retrieval for Habib.

    Retrieves only the data relevant to the user's question.
    Does not expose passwords, email addresses, or other
    unnecessary personal information to the LLM.
    """

    import re
    import json

    from datetime import datetime, timedelta, timezone
    from zoneinfo import ZoneInfo

    q = (question or "").strip().lower()
    previous_q = (previous_question or "").strip().lower()

    if not q:
        return None

    dubai_tz = ZoneInfo("Asia/Dubai")
    now_dubai = datetime.now(dubai_tz)

    # --------------------------------------------------
    # HELPERS
    # --------------------------------------------------

    def rows_to_dicts(rows):
        return [dict(row) for row in rows]

    def format_context(title, data):
        return (
            f"\n### {title}\n"
            + json.dumps(data, ensure_ascii=False, default=str, indent=2)
        )

    def get_date_range(text):
        """
        Returns UTC date boundaries for supported date phrases.
        SQLite created_at values are stored in UTC.
        """

        today = now_dubai.date()

        start_date = None
        end_date = today + timedelta(days=1)

        if "yesterday" in text:
            start_date = today - timedelta(days=1)
            end_date = today

        elif "today" in text:
            start_date = today

        elif "last 7 days" in text or "past 7 days" in text:
            start_date = today - timedelta(days=6)

        elif "last 30 days" in text or "past 30 days" in text:
            start_date = today - timedelta(days=29)

        elif "this month" in text:
            start_date = today.replace(day=1)

        elif "last month" in text:
            first_this_month = today.replace(day=1)
            last_month_end = first_this_month - timedelta(days=1)
            start_date = last_month_end.replace(day=1)
            end_date = first_this_month

        elif "this week" in text:
            start_date = today - timedelta(days=today.weekday())

        elif "last week" in text:
            this_week_start = today - timedelta(days=today.weekday())
            start_date = this_week_start - timedelta(days=7)
            end_date = this_week_start

        if start_date is None:
            return None

        start_local = datetime.combine(
            start_date,
            datetime.min.time(),
            tzinfo=dubai_tz
        )

        end_local = datetime.combine(
            end_date,
            datetime.min.time(),
            tzinfo=dubai_tz
        )

        start_utc = start_local.astimezone(timezone.utc)
        end_utc = end_local.astimezone(timezone.utc)

        return (
            start_utc.strftime("%Y-%m-%d %H:%M:%S"),
            end_utc.strftime("%Y-%m-%d %H:%M:%S")
        )

    def contains_any(text, phrases):
        return any(phrase in text for phrase in phrases)

    # --------------------------------------------------
    # IDENTIFY INCIDENT ID
    # --------------------------------------------------

    incident_id = None

    id_match = re.search(
        r"\b(?:incident|report)\s*#?\s*(\d+)\b",
        q,
        re.IGNORECASE
    )

    if id_match:
        incident_id = int(id_match.group(1))

    elif active_incident_id:
        if contains_any(
            q,
            [
                "this incident",
                "that incident",
                "its assessment",
                "the assessment",
                "that report",
                "this report"
            ]
        ):
            incident_id = int(active_incident_id)

    # --------------------------------------------------
    # DATE FILTER
    # --------------------------------------------------

    date_range = get_date_range(q)

    # Follow-up questions may inherit the previous date range.
    if date_range is None and previous_q:
        if contains_any(
            q,
            ["what about", "and what about", "show me those"]
        ):
            date_range = get_date_range(previous_q)

    # --------------------------------------------------
    # AREA FILTER
    # --------------------------------------------------

    area_filter = None

    with get_connection() as conn:

        areas = conn.execute(
            """
            SELECT DISTINCT area
            FROM incidents
            WHERE area IS NOT NULL
              AND TRIM(area) != ''
            """
        ).fetchall()

        known_areas = [
            row["area"]
            for row in areas
        ]

        for area in known_areas:
            if area.lower() in q:
                area_filter = area
                break

        # --------------------------------------------------
        # CATEGORY FILTER
        # --------------------------------------------------

        category_filter = None

        categories = conn.execute(
            """
            SELECT DISTINCT category
            FROM incidents
            WHERE category IS NOT NULL
              AND TRIM(category) != ''
            """
        ).fetchall()

        for row in categories:
            category = row["category"]

            if category.lower() in q:
                category_filter = category
                break

        # --------------------------------------------------
        # COMMON WHERE CONDITIONS
        # --------------------------------------------------

        conditions = []
        parameters = []

        if date_range:
            conditions.append(
                "i.created_at >= ? AND i.created_at < ?"
            )
            parameters.extend(date_range)

        if area_filter:
            conditions.append("LOWER(i.area) = LOWER(?)")
            parameters.append(area_filter)

        if category_filter:
            conditions.append("LOWER(i.category) = LOWER(?)")
            parameters.append(category_filter)

        if incident_id:
            conditions.append("i.incident_id = ?")
            parameters.append(incident_id)

        where_clause = (
            "WHERE " + " AND ".join(conditions)
            if conditions else ""
        )

        # --------------------------------------------------
        # INTENT DETECTION
        # --------------------------------------------------

        overview_intent = (
            contains_any(
                q,
                [
                    "overview",
                    "overall activity",
                    "environmental activity",
                    "activity across awn",
                    "platform activity",
                    "how is awn doing",
                    "summary of incidents",
                    "incident summary"
                ]
            )
            or (
                "submitted" in q
                and "active" in q
                and "resolved" in q
            )
        )

        leaderboard_intent = contains_any(
            q,
            [
                "leaderboard",
                "top contributors",
                "top users",
                "most active users",
                "community contributors",
                "who earned the most",
                "highest points",
                "most points"
            ]
        )

        urgent_intent = contains_any(
            q,
            [
                "urgent",
                "urgency",
                "priority",
                "highest risk",
                "most critical",
                "critical incidents",
                "require immediate attention",
                "need immediate attention"
            ]
        )

        officer_queue_intent = contains_any(
            q,
            [
                "awaiting officer",
                "awaiting response officer",
                "officer action",
                "officers action",
                "pending officer",
                "need officer attention",
                "require officer attention",
                "waiting for officer",
                "unassigned incidents",
                "officer workload"
            ]
        )

        assessment_intent = contains_any(
            q,
            [
                "awneye",
                "awnai",
                "ai assessment",
                "ai analysis",
                "ai recommendation",
                "what did the ai identify",
                "what did the ai recommend"
            ]
        )

        latest_intent = contains_any(
            q,
            [
                "latest incident",
                "latest report",
                "most recent incident",
                "most recent report",
                "last reported incident",
                "newest incident"
            ]
        )

        trend_intent = contains_any(
            q,
            [
                "recurring",
                "recurrence",
                "trends",
                "trend",
                "patterns",
                "common issues",
                "frequent issues",
                "repeated issues",
                "environmental issues in",
                "issues by area"
            ]
        )

        recent_intent = contains_any(
            q,
            [
                "recent incidents",
                "recent reports",
                "latest reports",
                "recent activity",
                "what has been reported",
                "summarize recent"
            ]
        )

        count_intent = contains_any(
            q,
            [
                "how many",
                "number of",
                "count",
                "total incidents",
                "total reports",
                "how much"
            ]
        )

        risk_intent = contains_any(
            q,
            [
                "risk distribution",
                "risk breakdown",
                "risk levels",
                "high risk incidents",
                "medium risk incidents",
                "low risk incidents"
            ]
        )

        category_intent = contains_any(
            q,
            [
                "category breakdown",
                "incident categories",
                "types of incidents",
                "most common category",
                "most reported category"
            ]
        )

        area_intent = contains_any(
            q,
            [
                "area breakdown",
                "by area",
                "which area",
                "areas with most",
                "geographic breakdown",
                "geographical breakdown"
            ]
        )

        detail_intent = (
            incident_id is not None
            or contains_any(
                q,
                [
                    "explain incident",
                    "details of incident",
                    "tell me about incident",
                    "describe incident",
                    "incident details"
                ]
            )
        )

        # --------------------------------------------------
        # SHARED DATE DESCRIPTION
        # --------------------------------------------------

        date_description = (
            f"UTC range: {date_range[0]} to {date_range[1]}"
            if date_range
            else "All available records"
        )

        filter_description = {
            "period": date_description,
            "area": area_filter or "All areas",
            "category": category_filter or "All categories"
        }

        results = []

        # --------------------------------------------------
        # 1. COMMUNITY LEADERBOARD
        # --------------------------------------------------

        if leaderboard_intent:

            leaderboard = conn.execute(
                """
                SELECT
                    u.user_id,
                    u.name,
                    COALESCE(u.points, 0) AS points,
                    COUNT(DISTINCT i.incident_id) AS reports,
                    COUNT(
                        DISTINCT CASE
                            WHEN i.is_verified = 1
                            THEN i.incident_id
                        END
                    ) AS verified_reports
                FROM users u
                LEFT JOIN incidents i
                    ON i.user_id = u.user_id
                WHERE u.role = 'user'
                GROUP BY
                    u.user_id,
                    u.name,
                    u.points
                ORDER BY
                    points DESC,
                    verified_reports DESC,
                    reports DESC,
                    u.name ASC
                LIMIT 10
                """
            ).fetchall()

            results.append(
                format_context(
                    "Community leaderboard",
                    {
                        "ranking_source": "users.points",
                        "users": rows_to_dicts(leaderboard)
                    }
                )
            )

        # --------------------------------------------------
        # 2. OVERALL INCIDENT OVERVIEW
        # --------------------------------------------------

        elif overview_intent:

            overview_conditions = []
            overview_parameters = []

            if date_range:
                overview_conditions.append(
                    "created_at >= ? AND created_at < ?"
                )
                overview_parameters.extend(date_range)

            if area_filter:
                overview_conditions.append(
                    "LOWER(area) = LOWER(?)"
                )
                overview_parameters.append(area_filter)

            if category_filter:
                overview_conditions.append(
                    "LOWER(category) = LOWER(?)"
                )
                overview_parameters.append(category_filter)

            overview_where = (
                "WHERE " + " AND ".join(overview_conditions)
                if overview_conditions else ""
            )

            total = conn.execute(
                f"""
                SELECT COUNT(*)
                FROM incidents
                {overview_where}
                """,
                overview_parameters
            ).fetchone()[0]

            status_rows = conn.execute(
                f"""
                SELECT
                    status,
                    COUNT(*) AS incident_count
                FROM incidents
                {overview_where}
                GROUP BY status
                ORDER BY incident_count DESC
                """,
                overview_parameters
            ).fetchall()

            active_statuses = [
                "Submitted",
                "Pending",
                "Under Review",
                "In Progress",
                "Assigned"
            ]

            status_counts = {
                row["status"]: row["incident_count"]
                for row in status_rows
            }

            active_count = sum(
                count
                for status, count in status_counts.items()
                if status in active_statuses
            )

            resolved_count = status_counts.get("Resolved", 0)
            rejected_count = status_counts.get("Rejected", 0)

            results.append(
                format_context(
                    "Environmental incident overview",
                    {
                        "filters": filter_description,
                        "total_incidents": total,
                        "submitted": status_counts.get("Submitted", 0),
                        "active": active_count,
                        "resolved": resolved_count,
                        "rejected": rejected_count,
                        "status_breakdown": status_counts,
                        "active_status_definition": active_statuses
                    }
                )
            )

        # --------------------------------------------------
        # 3. URGENT / HIGH-RISK INCIDENTS
        # --------------------------------------------------

        elif urgent_intent:

            urgent_rows = conn.execute(
                """
                SELECT
                    i.incident_id,
                    i.category,
                    i.description,
                    i.area,
                    i.location_description,
                    i.risk_level,
                    i.status,
                    i.created_at,
                    a.detected_category,
                    a.suggested_risk,
                    a.confidence,
                    a.observations AS awneye_observations,
                    a.recommended_action AS awneye_recommendation,
                    a.assessment_status AS awneye_status,
                    l.observations AS awnai_observations,
                    l.potential_concerns,
                    l.recommended_actions AS awnai_recommendations
                FROM incidents i

                LEFT JOIN ai_assessments a
                    ON a.assessment_id = (
                        SELECT a2.assessment_id
                        FROM ai_assessments a2
                        WHERE a2.incident_id = i.incident_id
                        ORDER BY a2.assessed_at DESC,
                                 a2.assessment_id DESC
                        LIMIT 1
                    )

                LEFT JOIN llm_assessments l
                    ON l.llm_assessment_id = (
                        SELECT l2.llm_assessment_id
                        FROM llm_assessments l2
                        WHERE l2.incident_id = i.incident_id
                        ORDER BY l2.assessed_at DESC,
                                 l2.llm_assessment_id DESC
                        LIMIT 1
                    )

                WHERE i.status NOT IN ('Resolved', 'Rejected')
                  AND (
                    LOWER(COALESCE(i.risk_level, '')) = 'high'
                    OR LOWER(COALESCE(a.suggested_risk, '')) = 'high'
                  )

                ORDER BY
                    CASE
                        WHEN LOWER(COALESCE(i.risk_level, '')) = 'high'
                        THEN 0
                        ELSE 1
                    END,
                    i.created_at DESC

                LIMIT 10
                """
            ).fetchall()

            results.append(
                format_context(
                    "Open high-risk incidents",
                    {
                        "filters": filter_description,
                        "matching_incidents": rows_to_dicts(urgent_rows),
                        "interpretation": (
                            "These records have a high risk level "
                            "in the incident or latest AwnEye assessment. "
                            "They are not marked Resolved or Rejected."
                        )
                    }
                )
            )

        # --------------------------------------------------
        # 4. RESPONSE OFFICER QUEUE
        # --------------------------------------------------

        elif officer_queue_intent:

            queue_rows = conn.execute(
                """
                SELECT
                    i.incident_id,
                    i.category,
                    i.description,
                    i.area,
                    i.risk_level,
                    i.status,
                    i.created_at,
                    u.name AS reporter_name,

                    (
                        SELECT iu.officer_id
                        FROM incident_updates iu
                        WHERE iu.incident_id = i.incident_id
                        ORDER BY iu.created_at DESC,
                                 iu.update_id DESC
                        LIMIT 1
                    ) AS last_officer_id,

                    (
                        SELECT officer.name
                        FROM incident_updates iu
                        LEFT JOIN users officer
                            ON officer.user_id = iu.officer_id
                        WHERE iu.incident_id = i.incident_id
                        ORDER BY iu.created_at DESC,
                                 iu.update_id DESC
                        LIMIT 1
                    ) AS last_officer_name,

                    (
                        SELECT iu.new_status
                        FROM incident_updates iu
                        WHERE iu.incident_id = i.incident_id
                        ORDER BY iu.created_at DESC,
                                 iu.update_id DESC
                        LIMIT 1
                    ) AS last_recorded_status,

                    (
                        SELECT iu.actions_taken
                        FROM incident_updates iu
                        WHERE iu.incident_id = i.incident_id
                        ORDER BY iu.created_at DESC,
                                 iu.update_id DESC
                        LIMIT 1
                    ) AS last_actions_taken,

                    (
                        SELECT iu.follow_up_required
                        FROM incident_updates iu
                        WHERE iu.incident_id = i.incident_id
                        ORDER BY iu.created_at DESC,
                                 iu.update_id DESC
                        LIMIT 1
                    ) AS follow_up_required,

                    (
                        SELECT iu.follow_up_date
                        FROM incident_updates iu
                        WHERE iu.incident_id = i.incident_id
                        ORDER BY iu.created_at DESC,
                                 iu.update_id DESC
                        LIMIT 1
                    ) AS follow_up_date

                FROM incidents i
                JOIN users u
                    ON u.user_id = i.user_id

                WHERE i.status IN (
                    'Submitted',
                    'Pending',
                    'Under Review',
                    'In Progress',
                    'Assigned'
                )

                ORDER BY
                    CASE
                        WHEN i.status IN ('Submitted', 'Pending')
                        THEN 0
                        ELSE 1
                    END,
                    i.created_at ASC

                LIMIT 20
                """
            ).fetchall()

            results.append(
                format_context(
                    "Open incident workflow queue",
                    {
                        "incidents": rows_to_dicts(queue_rows),
                        "important_note": (
                            "These are incidents with open workflow "
                            "statuses. The database does not contain "
                            "a dedicated assignment field on incidents. "
                            "A last officer update indicates recorded "
                            "officer activity, not necessarily current "
                            "assignment."
                        )
                    }
                )
            )

        # --------------------------------------------------
        # 5. LATEST INCIDENT / AI ASSESSMENTS
        # --------------------------------------------------

        elif latest_intent or assessment_intent or detail_intent:

            detail_where = where_clause
            detail_parameters = list(parameters)

            if not incident_id:
                # For latest-incident questions, retrieve the newest one.
                detail_where = (
                    "WHERE " + " AND ".join(conditions)
                    if conditions else ""
                )

            detail_sql = f"""
                SELECT
                    i.incident_id,
                    i.user_id,
                    u.name AS reporter_name,
                    i.category,
                    i.description,
                    i.area,
                    i.location_description,
                    i.landmark,
                    i.waste_type,
                    i.estimated_quantity,
                    i.quantity_unit,
                    i.affected_area,
                    i.affected_area_unit,
                    i.risk_level,
                    i.status,
                    i.is_verified,
                    i.created_at,

                    a.detected_category,
                    a.suggested_risk,
                    a.confidence,
                    a.observations AS awneye_observations,
                    a.recommended_action AS awneye_recommendation,
                    a.requires_human_review,
                    a.assessment_status AS awneye_status,
                    a.assessed_at AS awneye_assessed_at,
                    a.model_name AS awneye_model,

                    l.observations AS awnai_observations,
                    l.potential_concerns,
                    l.missing_information,
                    l.recommended_actions AS awnai_recommendations,
                    l.assessment_status AS awnai_status,
                    l.assessed_at AS awnai_assessed_at,
                    l.model_name AS awnai_model

                FROM incidents i

                JOIN users u
                    ON u.user_id = i.user_id

                LEFT JOIN ai_assessments a
                    ON a.assessment_id = (
                        SELECT a2.assessment_id
                        FROM ai_assessments a2
                        WHERE a2.incident_id = i.incident_id
                        ORDER BY a2.assessed_at DESC,
                                 a2.assessment_id DESC
                        LIMIT 1
                    )

                LEFT JOIN llm_assessments l
                    ON l.llm_assessment_id = (
                        SELECT l2.llm_assessment_id
                        FROM llm_assessments l2
                        WHERE l2.incident_id = i.incident_id
                        ORDER BY l2.assessed_at DESC,
                                 l2.llm_assessment_id DESC
                        LIMIT 1
                    )

                {detail_where}

                ORDER BY i.created_at DESC
                LIMIT ?
            """

            detail_rows = conn.execute(
                detail_sql,
                detail_parameters + [1 if latest_intent or incident_id else 10]
            ).fetchall()

            results.append(
                format_context(
                    "Incident details and latest AI assessments",
                    {
                        "filters": filter_description,
                        "incidents": rows_to_dicts(detail_rows),
                        "assessment_note": (
                            "AwnEye and AwnAI assessments are preliminary "
                            "AI outputs. They can exist before human "
                            "verification. Missing assessment fields mean "
                            "no corresponding assessment data was retrieved."
                        )
                    }
                )
            )

        # --------------------------------------------------
        # 6. RECURRING ISSUES / AREA TRENDS
        # --------------------------------------------------

        elif trend_intent or area_intent:

            trend_conditions = []
            trend_parameters = []

            if date_range:
                trend_conditions.append(
                    "created_at >= ? AND created_at < ?"
                )
                trend_parameters.extend(date_range)

            if area_filter:
                trend_conditions.append("LOWER(area) = LOWER(?)")
                trend_parameters.append(area_filter)

            trend_where = (
                "WHERE " + " AND ".join(trend_conditions)
                if trend_conditions else ""
            )

            area_rows = conn.execute(
                f"""
                SELECT
                    COALESCE(NULLIF(TRIM(area), ''), 'Not specified')
                        AS area,
                    COUNT(*) AS incident_count
                FROM incidents
                {trend_where}
                GROUP BY area
                ORDER BY incident_count DESC
                LIMIT 10
                """,
                trend_parameters
            ).fetchall()

            category_rows = conn.execute(
                f"""
                SELECT
                    COALESCE(NULLIF(TRIM(area), ''), 'Not specified')
                        AS area,
                    COALESCE(NULLIF(TRIM(category), ''), 'Not specified')
                        AS category,
                    COUNT(*) AS incident_count
                FROM incidents
                {trend_where}
                GROUP BY area, category
                ORDER BY incident_count DESC
                LIMIT 20
                """,
                trend_parameters
            ).fetchall()

            results.append(
                format_context(
                    "Environmental patterns by area and category",
                    {
                        "filters": filter_description,
                        "area_totals": rows_to_dicts(area_rows),
                        "area_category_breakdown": rows_to_dicts(
                            category_rows
                        ),
                        "interpretation_note": (
                            "These are counts of recorded incidents. "
                            "They indicate reporting patterns, not "
                            "necessarily the actual environmental "
                            "prevalence of each issue."
                        )
                    }
                )
            )

        # --------------------------------------------------
        # 7. RECENT INCIDENTS
        # --------------------------------------------------

        elif recent_intent:

            recent_rows = conn.execute(
                f"""
                SELECT
                    i.incident_id,
                    u.name AS reporter_name,
                    i.category,
                    i.description,
                    i.area,
                    i.location_description,
                    i.risk_level,
                    i.status,
                    i.created_at
                FROM incidents i
                JOIN users u
                    ON u.user_id = i.user_id
                {where_clause}
                ORDER BY i.created_at DESC
                LIMIT 10
                """,
                parameters
            ).fetchall()

            results.append(
                format_context(
                    "Recent environmental reports",
                    {
                        "filters": filter_description,
                        "incidents": rows_to_dicts(recent_rows)
                    }
                )
            )

        # --------------------------------------------------
        # 8. RISK DISTRIBUTION
        # --------------------------------------------------

        elif risk_intent:

            risk_rows = conn.execute(
                f"""
                SELECT
                    COALESCE(risk_level, 'Not specified') AS risk_level,
                    COUNT(*) AS incident_count
                FROM incidents i
                {where_clause}
                GROUP BY risk_level
                ORDER BY incident_count DESC
                """,
                parameters
            ).fetchall()

            results.append(
                format_context(
                    "Incident risk distribution",
                    {
                        "filters": filter_description,
                        "risk_breakdown": rows_to_dicts(risk_rows)
                    }
                )
            )

        # --------------------------------------------------
        # 9. CATEGORY DISTRIBUTION
        # --------------------------------------------------

        elif category_intent:

            category_rows = conn.execute(
                f"""
                SELECT
                    COALESCE(category, 'Not specified') AS category,
                    COUNT(*) AS incident_count
                FROM incidents i
                {where_clause}
                GROUP BY category
                ORDER BY incident_count DESC
                """,
                parameters
            ).fetchall()

            results.append(
                format_context(
                    "Incident category distribution",
                    {
                        "filters": filter_description,
                        "categories": rows_to_dicts(category_rows)
                    }
                )
            )

        # --------------------------------------------------
        # 10. AREA DISTRIBUTION
        # --------------------------------------------------

        elif area_intent:

            area_rows = conn.execute(
                f"""
                SELECT
                    COALESCE(area, 'Not specified') AS area,
                    COUNT(*) AS incident_count
                FROM incidents i
                {where_clause}
                GROUP BY area
                ORDER BY incident_count DESC
                """,
                parameters
            ).fetchall()

            results.append(
                format_context(
                    "Incident distribution by area",
                    {
                        "filters": filter_description,
                        "areas": rows_to_dicts(area_rows)
                    }
                )
            )

        # --------------------------------------------------
        # 11. GENERAL INCIDENT COUNTS
        # --------------------------------------------------

        elif count_intent:

            # Apply a status filter only when the question clearly
            # asks for one specific status.
            requested_status = None

            if contains_any(q, ["resolved incidents", "resolved reports"]):
                requested_status = "Resolved"

            elif contains_any(q, ["rejected incidents", "rejected reports"]):
                requested_status = "Rejected"

            elif contains_any(q, ["submitted incidents", "submitted reports"]):
                requested_status = "Submitted"

            elif contains_any(q, ["pending incidents", "pending reports"]):
                requested_status = "Pending"

            count_conditions = []
            count_parameters = []

            if date_range:
                count_conditions.append(
                    "created_at >= ? AND created_at < ?"
                )
                count_parameters.extend(date_range)

            if area_filter:
                count_conditions.append("LOWER(area) = LOWER(?)")
                count_parameters.append(area_filter)

            if category_filter:
                count_conditions.append("LOWER(category) = LOWER(?)")
                count_parameters.append(category_filter)

            if requested_status:
                count_conditions.append("status = ?")
                count_parameters.append(requested_status)

            count_where = (
                "WHERE " + " AND ".join(count_conditions)
                if count_conditions else ""
            )

            count_row = conn.execute(
                f"""
                SELECT COUNT(*) AS incident_count
                FROM incidents
                {count_where}
                """,
                count_parameters
            ).fetchone()

            results.append(
                format_context(
                    "Incident count",
                    {
                        "filters": filter_description,
                        "requested_status": requested_status or "All statuses",
                        "incident_count": count_row["incident_count"]
                    }
                )
            )

        # --------------------------------------------------
        # 12. FALLBACK: GENERAL INCIDENT DETAILS
        # --------------------------------------------------

        elif detail_intent:

            detail_rows = conn.execute(
                f"""
                SELECT
                    i.incident_id,
                    u.name AS reporter_name,
                    i.category,
                    i.description,
                    i.area,
                    i.location_description,
                    i.landmark,
                    i.risk_level,
                    i.status,
                    i.created_at
                FROM incidents i
                JOIN users u
                    ON u.user_id = i.user_id
                {where_clause}
                ORDER BY i.created_at DESC
                LIMIT 10
                """,
                parameters
            ).fetchall()

            results.append(
                format_context(
                    "Incident details",
                    rows_to_dicts(detail_rows)
                )
            )

        # --------------------------------------------------
        # NO MATCHING DATA INTENT
        # --------------------------------------------------

        else:
            return None

    if not results:
        return None

    return (
        "DATABASE RETRIEVAL RESULTS\n"
        "The following information was retrieved from Awn's SQLite database.\n"
        "Treat these results as the source of truth for database questions.\n"
        + "\n".join(results)
    )


SUBMISSION_POINTS = 100
VERIFICATION_POINTS = 400

REWARD_REASONS = {
    "submission": "AI-qualified incident submission",
    "verification": "Response Officer verification",
}


def ensure_rewards_schema(conn):
    """Add rewards, verification and incident-flagging fields safely."""

    incident_columns = {
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(incidents)"
        ).fetchall()
    }

    migrations = {
        "image_hash": "TEXT",
        "is_verified": "INTEGER NOT NULL DEFAULT 0",
        "verified_by": "INTEGER",
        "verified_at": "TIMESTAMP",
    }

    for name, column_type in migrations.items():
        if name not in incident_columns:
            conn.execute(
                f"ALTER TABLE incidents ADD COLUMN {name} {column_type}"
            )

    ledger_columns = {
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(points_ledger)"
        ).fetchall()
    }

    ledger_migrations = {
        "reward_type": "TEXT",
        "reversal_of_transaction_id": "INTEGER",
    }

    for name, column_type in ledger_migrations.items():
        if name not in ledger_columns:
            conn.execute(
                f"ALTER TABLE points_ledger ADD COLUMN {name} {column_type}"
            )

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS incident_flags (
            flag_id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id INTEGER NOT NULL,
            related_incident_id INTEGER,
            flag_type TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Open',
            reviewed_by INTEGER,
            reviewed_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (incident_id) REFERENCES incidents(incident_id),
            FOREIGN KEY (related_incident_id) REFERENCES incidents(incident_id),
            FOREIGN KEY (reviewed_by) REFERENCES users(user_id)
        );

        CREATE INDEX IF NOT EXISTS idx_incident_flags_status
        ON incident_flags(status);

        CREATE INDEX IF NOT EXISTS idx_incident_flags_incident
        ON incident_flags(incident_id);

        CREATE UNIQUE INDEX IF NOT EXISTS idx_reward_once_per_incident
        ON points_ledger(incident_id, reward_type)
        WHERE reward_type IN ('submission', 'verification')
          AND incident_id IS NOT NULL;

        CREATE UNIQUE INDEX IF NOT EXISTS idx_one_reversal_per_transaction
        ON points_ledger(reversal_of_transaction_id)
        WHERE reversal_of_transaction_id IS NOT NULL;
    """)


def _get_image_hash(image_path):
    """Return SHA-256 of the stored image, or None if unavailable."""

    try:
        digest = hashlib.sha256()

        with open(image_path, "rb") as image_file:
            for chunk in iter(lambda: image_file.read(1024 * 1024), b""):
                digest.update(chunk)

        return digest.hexdigest()

    except (OSError, TypeError):
        return None


def register_incident_flags(incident_id, image_path=None):
    """
    Check for suspicious activity and record flags.
    Flags do not reject or delete incidents.
    """

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        incident = conn.execute(
            """
            SELECT user_id, latitude, longitude, description, created_at
            FROM incidents
            WHERE incident_id = ?
            """,
            (incident_id,)
        ).fetchone()

        if not incident:
            return []

        flags = []

        image_hash = _get_image_hash(image_path)

        if image_hash:
            conn.execute(
                """
                UPDATE incidents
                SET image_hash = ?
                WHERE incident_id = ?
                """,
                (image_hash, incident_id)
            )

            duplicate = conn.execute(
                """
                SELECT incident_id
                FROM incidents
                WHERE image_hash = ?
                  AND incident_id != ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (image_hash, incident_id)
            ).fetchone()

            if duplicate:
                flags.append((
                    "Duplicate Photograph",
                    f"Photograph matches incident #{duplicate['incident_id']}.",
                    duplicate["incident_id"]
                ))

        recent_reports = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM incidents
            WHERE user_id = ?
              AND created_at >= datetime('now', '-10 minutes')
            """,
            (incident["user_id"],)
        ).fetchone()["total"]

        if recent_reports > 3:
            flags.append((
                "High Submission Frequency",
                "More than three reports were submitted by this user within ten minutes.",
                None
            ))

        if (
            incident["latitude"] is not None
            and incident["longitude"] is not None
        ):
            nearby = conn.execute(
                """
                SELECT incident_id
                FROM incidents
                WHERE incident_id != ?
                  AND user_id = ?
                  AND created_at >= datetime('now', '-30 minutes')
                  AND latitude BETWEEN ? AND ?
                  AND longitude BETWEEN ? AND ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (
                    incident_id,
                    incident["user_id"],
                    incident["latitude"] - 0.001,
                    incident["latitude"] + 0.001,
                    incident["longitude"] - 0.001,
                    incident["longitude"] + 0.001,
                )
            ).fetchone()

            if nearby:
                flags.append((
                    "Repeated Nearby Submission",
                    f"Another report from this user was submitted nearby (incident #{nearby['incident_id']}).",
                    nearby["incident_id"]
                ))

        description = (incident["description"] or "").strip().lower()

        if len(description) >= 30:
            similar = conn.execute(
                """
                SELECT incident_id
                FROM incidents
                WHERE incident_id != ?
                  AND user_id = ?
                  AND LOWER(TRIM(description)) = ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (incident_id, incident["user_id"], description)
            ).fetchone()

            if similar:
                flags.append((
                    "Repeated Description",
                    f"Description matches incident #{similar['incident_id']}.",
                    similar["incident_id"]
                ))

        for flag_type, message, related_id in flags:
            conn.execute(
                """
                INSERT INTO incident_flags (
                    incident_id,
                    related_incident_id,
                    flag_type,
                    description
                )
                SELECT ?, ?, ?, ?
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM incident_flags
                    WHERE incident_id = ?
                      AND flag_type = ?
                      AND status = 'Open'
                )
                """,
                (
                    incident_id,
                    related_id,
                    flag_type,
                    message,
                    incident_id,
                    flag_type
                )
            )

        return flags


def get_incident_flags(incident_id=None, status=None):
    """Retrieve incident flags for officer/admin review."""

    conditions = []
    parameters = []

    if incident_id is not None:
        conditions.append("f.incident_id = ?")
        parameters.append(incident_id)

    if status:
        conditions.append("f.status = ?")
        parameters.append(status)

    where_clause = (
        "WHERE " + " AND ".join(conditions)
        if conditions else ""
    )

    with get_connection() as conn:
        return conn.execute(
            f"""
            SELECT
                f.*,
                u.name AS reporter_name,
                reviewer.name AS reviewer_name
            FROM incident_flags f
            JOIN incidents i ON i.incident_id = f.incident_id
            JOIN users u ON u.user_id = i.user_id
            LEFT JOIN users reviewer ON reviewer.user_id = f.reviewed_by
            {where_clause}
            ORDER BY f.created_at DESC
            """,
            parameters
        ).fetchall()


def review_incident_flag(flag_id, admin_id, decision):
    """Admin can mark a flag Reviewed or False Positive."""

    if decision not in ("Reviewed", "False Positive"):
        raise ValueError("Invalid flag review decision.")

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        admin = conn.execute(
            "SELECT role FROM users WHERE user_id = ?",
            (admin_id,)
        ).fetchone()

        if not admin or admin["role"] != "admin":
            raise PermissionError("Only Admins can review incident flags.")

        cursor = conn.execute(
            """
            UPDATE incident_flags
            SET status = ?, reviewed_by = ?, reviewed_at = CURRENT_TIMESTAMP
            WHERE flag_id = ?
              AND status = 'Open'
            """,
            (decision, admin_id, flag_id)
        )

        return cursor.rowcount > 0


def award_incident_points(incident_id, reward_type, officer_id=None):
    """
    Atomically award points once per incident and reward type.

    submission: 100 points after successful AwnEye qualification.
    verification: 400 points after explicit officer verification.
    """

    if reward_type not in REWARD_REASONS:
        raise ValueError("Invalid reward type.")

    points = (
        SUBMISSION_POINTS
        if reward_type == "submission"
        else VERIFICATION_POINTS
    )

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        incident = conn.execute(
            """
            SELECT user_id, status, is_verified
            FROM incidents
            WHERE incident_id = ?
            """,
            (incident_id,)
        ).fetchone()

        if not incident:
            raise ValueError("Incident not found.")

        if reward_type == "submission":
            assessment = conn.execute(
                """
                SELECT assessment_status, is_waste_detected
                FROM ai_assessments
                WHERE incident_id = ?
                ORDER BY assessed_at DESC, assessment_id DESC
                LIMIT 1
                """,
                (incident_id,)
            ).fetchone()

            if (
                not assessment
                or assessment["assessment_status"] != "Completed"
                or assessment["is_waste_detected"] != 1
            ):
                return False, "Incident did not qualify for submission points."

            open_flags = conn.execute(
                """
                SELECT COUNT(*) AS total
                FROM incident_flags
                WHERE incident_id = ?
                  AND status = 'Open'
                """,
                (incident_id,)
            ).fetchone()["total"]

            if open_flags:
                return False, "Points pending review of suspicious activity."

        else:
            if not officer_id:
                raise ValueError("Officer ID is required for verification.")

            officer = conn.execute(
                "SELECT role FROM users WHERE user_id = ?",
                (officer_id,)
            ).fetchone()

            if not officer or officer["role"] not in ("handler", "admin"):
                raise PermissionError(
                    "Only Response Officers and Admins can verify incidents."
                )

            if incident["status"] == "Rejected":
                return False, "Rejected incidents cannot be verified."

            if incident["is_verified"]:
                return False, "This incident has already been verified."

            conn.execute(
                """
                UPDATE incidents
                SET is_verified = 1,
                    verified_by = ?,
                    verified_at = CURRENT_TIMESTAMP
                WHERE incident_id = ?
                """,
                (officer_id, incident_id)
            )

        cursor = conn.execute(
            """
            INSERT INTO points_ledger (
                user_id,
                incident_id,
                points,
                reason,
                reward_type
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                incident["user_id"],
                incident_id,
                points,
                REWARD_REASONS[reward_type],
                reward_type
            )
        )

        conn.execute(
            """
            UPDATE users
            SET points = COALESCE(points, 0) + ?
            WHERE user_id = ?
            """,
            (points, incident["user_id"])
        )

        return True, f"{points} points awarded successfully."


def reverse_points_transaction(transaction_id, admin_id, reason):
    """Reverse one reward transaction. Each transaction can be reversed once."""

    reason = (reason or "").strip()

    if not reason:
        raise ValueError("A reversal reason is required.")

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        admin = conn.execute(
            "SELECT role FROM users WHERE user_id = ?",
            (admin_id,)
        ).fetchone()

        if not admin or admin["role"] != "admin":
            raise PermissionError("Only Admins can reverse points.")

        original = conn.execute(
            """
            SELECT transaction_id, user_id, incident_id, points
            FROM points_ledger
            WHERE transaction_id = ?
              AND reward_type IN ('submission', 'verification')
            """,
            (transaction_id,)
        ).fetchone()

        if not original:
            raise ValueError("Original reward transaction not found.")

        if original["points"] <= 0:
            raise ValueError("This transaction cannot be reversed.")

        already_reversed = conn.execute(
            """
            SELECT transaction_id
            FROM points_ledger
            WHERE reversal_of_transaction_id = ?
            """,
            (transaction_id,)
        ).fetchone()

        if already_reversed:
            return False, "This reward has already been reversed."

        conn.execute(
            """
            INSERT INTO points_ledger (
                user_id,
                incident_id,
                points,
                reason,
                reward_type,
                reversal_of_transaction_id
            )
            VALUES (?, ?, ?, ?, 'reversal', ?)
            """,
            (
                original["user_id"],
                original["incident_id"],
                -original["points"],
                f"Admin reversal: {reason}",
                transaction_id
            )
        )

        conn.execute(
            """
            UPDATE users
            SET points = MAX(0, COALESCE(points, 0) - ?)
            WHERE user_id = ?
            """,
            (original["points"], original["user_id"])
        )

        return True, "Points reversed successfully."


def get_incident_verification(incident_id):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT
                i.is_verified,
                i.verified_at,
                u.name AS verifier_name
            FROM incidents i
            LEFT JOIN users u ON u.user_id = i.verified_by
            WHERE i.incident_id = ?
            """,
            (incident_id,)
        ).fetchone()


def get_user_rewards_summary(user_id):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN points > 0 THEN points ELSE 0 END), 0)
                    AS points_earned,
                COALESCE(SUM(CASE WHEN points < 0 THEN points ELSE 0 END), 0)
                    AS points_reversed,
                COUNT(DISTINCT CASE
                    WHEN reward_type = 'submission' THEN incident_id
                END) AS qualified_reports,
                COUNT(DISTINCT CASE
                    WHEN reward_type = 'verification' THEN incident_id
                END) AS verified_reports
            FROM points_ledger
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()


def get_leaderboard(limit=10):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT
                u.user_id,
                u.name,
                COALESCE(u.points, 0) AS points,
                COUNT(DISTINCT i.incident_id) AS reports,
                COUNT(DISTINCT CASE
                    WHEN i.is_verified = 1 THEN i.incident_id
                END) AS verified_reports
            FROM users u
            LEFT JOIN incidents i ON i.user_id = u.user_id
            WHERE u.role = 'user'
            GROUP BY u.user_id, u.name, u.points
            ORDER BY u.points DESC, verified_reports DESC, reports DESC, u.name ASC
            LIMIT ?
            """,
            (limit,)
        ).fetchall()


def get_incident_points(incident_id):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN points > 0 THEN points ELSE 0 END), 0)
                    AS points_earned,
                COALESCE(SUM(CASE WHEN points < 0 THEN points ELSE 0 END), 0)
                    AS points_reversed
            FROM points_ledger
            WHERE incident_id = ?
            """,
            (incident_id,)
        ).fetchone()



if __name__ == "__main__":
    init_db()
    print("Awn database initialized.")
