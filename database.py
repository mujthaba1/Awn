
import sqlite3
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


if __name__ == "__main__":
    init_db()
    print("Awn database initialized.")
