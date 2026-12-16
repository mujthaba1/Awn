import sqlite3
import re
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
    Retrieve factual Awn database information for Habib.
    SQLite created_at timestamps are stored in UTC.
    User-facing date periods are interpreted in Dubai time.
    """

    import re
    from datetime import datetime, timedelta, time, timezone
    from zoneinfo import ZoneInfo

    q = (question or "").lower().strip()
    previous_q = (previous_question or "").lower()

    dubai = ZoneInfo("Asia/Dubai")
    now = datetime.now(dubai)

    # ----------------------------------
    # DATE FILTER
    # ----------------------------------

    start_local = None
    end_local = None
    period = "all time"

    if "last week" in q:
        monday = now.date() - timedelta(days=now.weekday())
        start_local = datetime.combine(
            monday - timedelta(days=7), time.min, tzinfo=dubai
        )
        end_local = datetime.combine(
            monday, time.min, tzinfo=dubai
        )
        period = "last calendar week"

    elif "this week" in q:
        monday = now.date() - timedelta(days=now.weekday())
        start_local = datetime.combine(
            monday, time.min, tzinfo=dubai
        )
        end_local = now
        period = "this week"

    elif "yesterday" in q:
        yesterday = now.date() - timedelta(days=1)
        start_local = datetime.combine(
            yesterday, time.min, tzinfo=dubai
        )
        end_local = datetime.combine(
            now.date(), time.min, tzinfo=dubai
        )
        period = "yesterday"

    elif "today" in q:
        start_local = datetime.combine(
            now.date(), time.min, tzinfo=dubai
        )
        end_local = now
        period = "today"

    elif any(term in q for term in [
        "last 7 days", "past 7 days"
    ]):
        start_local = now - timedelta(days=7)
        end_local = now
        period = "last 7 days"

    elif any(term in q for term in [
        "past 1 month", "past one month",
        "past month", "last 30 days"
    ]):
        start_local = now - timedelta(days=30)
        end_local = now
        period = "past 30 days"

    elif "last month" in q:
        first_day = now.date().replace(day=1)
        previous_month = (
            first_day - timedelta(days=1)
        ).replace(day=1)

        start_local = datetime.combine(
            previous_month, time.min, tzinfo=dubai
        )
        end_local = datetime.combine(
            first_day, time.min, tzinfo=dubai
        )
        period = "last calendar month"

    elif "this month" in q:
        first_day = now.date().replace(day=1)
        start_local = datetime.combine(
            first_day, time.min, tzinfo=dubai
        )
        end_local = now
        period = "this month"

    conditions = []
    parameters = []

    if start_local and end_local:
        start_utc = start_local.astimezone(
            timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S")

        end_utc = end_local.astimezone(
            timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S")

        conditions.append("i.created_at >= ?")
        parameters.append(start_utc)

        conditions.append("i.created_at < ?")
        parameters.append(end_utc)

    # ----------------------------------
    # STATUS FILTER
    # ----------------------------------

    status_filter = None

    status_keywords = {
        "under review": "Under Review",
        "in progress": "In Progress",
        "pending": "Pending",
        "submitted": "Submitted",
        "assigned": "Assigned",
        "resolved": "Resolved",
        "rejected": "Rejected"
    }

    for keyword, value in status_keywords.items():
        if keyword in q:
            status_filter = value
            break

    if any(word in q for word in [
        "open", "unresolved", "outstanding"
    ]):
        conditions.append(
            "i.status NOT IN ('Resolved', 'Rejected')"
        )
    elif status_filter:
        conditions.append("i.status = ?")
        parameters.append(status_filter)


    # ----------------------------------
    # RISK LEVEL FILTER
    # ----------------------------------

    risk_filter = None

    if "high risk" in q or "high-risk" in q:
        risk_filter = "High"
    elif "medium risk" in q or "medium-risk" in q:
        risk_filter = "Medium"
    elif "low risk" in q or "low-risk" in q:
        risk_filter = "Low"

    if risk_filter:
        conditions.append(
            "LOWER(i.risk_level) = LOWER(?)"
        )
        parameters.append(risk_filter)


    # ----------------------------------
    # AREA AND CATEGORY FILTERS
    # ----------------------------------

    area_filter = None
    category_filter = None

    with get_connection() as conn:

        areas = conn.execute("""
            SELECT DISTINCT area
            FROM incidents
            WHERE area IS NOT NULL
              AND TRIM(area) != ''
        """).fetchall()

        for row in areas:
            area = row["area"]
            if area.lower() in q:
                area_filter = area
                conditions.append("i.area = ?")
                parameters.append(area)
                break

        categories = conn.execute("""
            SELECT DISTINCT category
            FROM incidents
            WHERE category IS NOT NULL
              AND TRIM(category) != ''
        """).fetchall()

        for row in categories:
            category = row["category"]
            if category.lower() in q:
                category_filter = category
                conditions.append("i.category = ?")
                parameters.append(category)
                break

        # ----------------------------------
        # INCIDENT ID AND CONVERSATION MEMORY
        # ----------------------------------

        incident_match = re.search(
            r"\b(?:incident|report)\s*#?\s*(\d+)\b",
            q
        )

        requested_incident_id = (
            int(incident_match.group(1))
            if incident_match else None
        )

        detail_intent = any(term in q for term in [
            "incident details",
            "full details",
            "more details",
            "tell me more",
            "details of",
            "describe the incident",
            "where exactly",
            "location of",
            "where was",
            "who reported",
            "reported by",
            "what was the description",
            "what was reported",
            "estimated quantity",
            "affected area",
            "landmark",
            "current status",
            "incident information"
        ])

        if requested_incident_id:
            detail_intent = True

        # Use the previously discussed incident for detail follow-ups.
        if (
            not requested_incident_id
            and active_incident_id
            and detail_intent
        ):
            requested_incident_id = int(active_incident_id)

        if requested_incident_id:
            conditions.append("i.incident_id = ?")
            parameters.append(requested_incident_id)

        where_clause = (
            "WHERE " + " AND ".join(conditions)
            if conditions else ""
        )

        # ----------------------------------
        # QUESTION INTENTS
        # ----------------------------------

        count_intent = any(term in q for term in [
            "how many", "number of", "count",
            "total incidents", "total reports",
            "how much"
        ])

        previous_count_intent = any(term in previous_q for term in [
            "how many", "number of", "count",
            "total incidents", "total reports"
        ])

        follow_up = q.startswith((
            "what about", "how about", "and ", "what if"
        ))

        if follow_up and previous_count_intent:
            count_intent = True

        category_intent = any(term in q for term in [
            "most common", "most reported",
            "category breakdown", "categories",
            "types of incidents"
        ])

        recent_intent = any(term in q for term in [
            "recent incidents", "latest incidents",
            "show incidents", "list incidents",
            "show me incidents"
        ])

        risk_intent = any(term in q for term in [
            "risk distribution", "risk breakdown",
            "high risk", "highest risk",
            "risk levels", "risk summary"
        ])

        workload_intent = any(term in q for term in [
            "workload", "pending workload",
            "response workload", "status breakdown",
            "incidents by status", "response performance",
            "how many are pending", "how many are assigned",
            "how many are resolved"
        ])

        trend_intent = any(term in q for term in [
            "trend", "trends", "over time",
            "monthly incidents", "incidents per month"
        ])

        area_intent = any(term in q for term in [
            "by area", "areas with most",
            "which area", "area breakdown",
            "geographic breakdown",
            "geographical breakdown"
        ])

        # A question about a remembered incident can be short:
        # "Where exactly?", "Who reported it?", etc.
        if (
            active_incident_id
            and not requested_incident_id
            and any(term in q for term in [
                "where", "who", "location", "landmark",
                "description", "quantity", "status",
                "tell me more", "what was"
            ])
        ):
            detail_intent = True
            requested_incident_id = int(active_incident_id)

            if "i.incident_id = ?" not in conditions:
                conditions.append("i.incident_id = ?")
                parameters.append(requested_incident_id)

            where_clause = (
                "WHERE " + " AND ".join(conditions)
                if conditions else ""
            )

        if not any([
            count_intent,
            category_intent,
            recent_intent,
            detail_intent,
            risk_intent,
            workload_intent,
            trend_intent,
            area_intent
        ]):
            return None

        results = []

        # ----------------------------------
        # INCIDENT COUNT
        # ----------------------------------

        if count_intent:
            row = conn.execute(
                f"""
                SELECT COUNT(*) AS total
                FROM incidents i
                {where_clause}
                """,
                parameters
            ).fetchone()

            results.append(
                f"FACT: Total matching incidents: {row['total']}. "
                f"Reporting period: {period}. "
                f"Status filter: {status_filter or 'None'}. "
                f"Category filter: {category_filter or 'None'}. "
                f"Area filter: {area_filter or 'None'}."
            )

        # ----------------------------------
        # DETAILED INCIDENT RECORDS
        # ----------------------------------

        if recent_intent or detail_intent:

            limit = 1 if requested_incident_id else 10

            rows = conn.execute(
                f"""
                SELECT
                    i.incident_id,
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
                    i.created_at,
                    i.latitude,
                    i.longitude,
                    u.name AS reporter_name
                FROM incidents i
                LEFT JOIN users u
                    ON i.user_id = u.user_id
                {where_clause}
                ORDER BY i.created_at DESC
                LIMIT ?
                """,
                parameters + [limit]
            ).fetchall()

            if rows:
                for r in rows:
                    results.append(
                        f"""
INCIDENT #{r['incident_id']}
Category: {r['category'] or 'Not specified'}
Description: {r['description'] or 'Not provided'}
Area: {r['area'] or 'Not specified'}
Location: {r['location_description'] or 'Not provided'}
Landmark: {r['landmark'] or 'Not provided'}
Waste type: {r['waste_type'] or 'Not specified'}
Estimated quantity: {r['estimated_quantity'] or 'Not specified'} {r['quantity_unit'] or ''}
Affected area: {r['affected_area'] or 'Not specified'} {r['affected_area_unit'] or ''}
Risk level: {r['risk_level'] or 'Not assessed'}
Status: {r['status'] or 'Not specified'}
Reported by: {r['reporter_name'] or 'Unknown'}
Reported at: {r['created_at']} UTC
GPS latitude: {r['latitude'] if r['latitude'] is not None else 'Unavailable'}
GPS longitude: {r['longitude'] if r['longitude'] is not None else 'Unavailable'}
"""
                    )
            else:
                results.append(
                    "No matching incident records were found."
                )

        # ----------------------------------
        # CATEGORY BREAKDOWN
        # ----------------------------------

        if category_intent:
            rows = conn.execute(
                f"""
                SELECT
                    COALESCE(i.category, 'Unspecified') AS category,
                    COUNT(*) AS total
                FROM incidents i
                {where_clause}
                GROUP BY i.category
                ORDER BY total DESC
                LIMIT 10
                """,
                parameters
            ).fetchall()

            results.append(
                "FACT: Category breakdown: " +
                (
                    "; ".join(
                        f"{r['category']}: {r['total']}"
                        for r in rows
                    )
                    if rows else "No matching incidents."
                )
            )

        # ----------------------------------
        # RISK DISTRIBUTION
        # ----------------------------------

        if risk_intent:
            rows = conn.execute(
                f"""
                SELECT
                    COALESCE(i.risk_level, 'Not assessed') AS risk,
                    COUNT(*) AS total
                FROM incidents i
                {where_clause}
                GROUP BY i.risk_level
                ORDER BY total DESC
                """,
                parameters
            ).fetchall()

            results.append(
                "FACT: Risk distribution: " +
                (
                    "; ".join(
                        f"{r['risk']}: {r['total']}"
                        for r in rows
                    )
                    if rows else "No matching incidents."
                )
            )

        # ----------------------------------
        # RESPONSE WORKLOAD / STATUS SUMMARY
        # ----------------------------------

        if workload_intent:
            rows = conn.execute(
                f"""
                SELECT
                    COALESCE(i.status, 'Unspecified') AS status,
                    COUNT(*) AS total
                FROM incidents i
                {where_clause}
                GROUP BY i.status
                ORDER BY total DESC
                """,
                parameters
            ).fetchall()

            results.append(
                "FACT: Incident status distribution: " +
                (
                    "; ".join(
                        f"{r['status']}: {r['total']}"
                        for r in rows
                    )
                    if rows else "No matching incidents."
                )
            )

        # ----------------------------------
        # AREA BREAKDOWN
        # ----------------------------------

        if area_intent:
            rows = conn.execute(
                f"""
                SELECT
                    COALESCE(i.area, 'Unspecified') AS area,
                    COUNT(*) AS total
                FROM incidents i
                {where_clause}
                GROUP BY i.area
                ORDER BY total DESC
                LIMIT 10
                """,
                parameters
            ).fetchall()

            results.append(
                "FACT: Area breakdown: " +
                (
                    "; ".join(
                        f"{r['area']}: {r['total']}"
                        for r in rows
                    )
                    if rows else "No matching incidents."
                )
            )

        # ----------------------------------
        # MONTHLY INCIDENT TRENDS
        # ----------------------------------

        if trend_intent:
            rows = conn.execute(
                f"""
                SELECT
                    strftime('%Y-%m', i.created_at) AS month,
                    COUNT(*) AS total
                FROM incidents i
                {where_clause}
                GROUP BY strftime('%Y-%m', i.created_at)
                ORDER BY month DESC
                LIMIT 12
                """,
                parameters
            ).fetchall()

            results.append(
                "FACT: Monthly incident trend: " +
                (
                    "; ".join(
                        f"{r['month']}: {r['total']}"
                        for r in rows
                    )
                    if rows else "No matching incidents."
                )
            )

    return "\n".join(results) if results else None



if __name__ == "__main__":
    init_db()
    print("Awn database initialized.")
