
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_DIR = BASE_DIR / "database"
DB_PATH = DB_DIR / "awn.db"

DB_DIR.mkdir(exist_ok=True)

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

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
        """)

        # Migrate existing databases without deleting existing users.
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(users)").fetchall()
        }

        if "role" not in columns:
            conn.execute(
                "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user'"
            )

        # Normalise any missing or invalid roles.
        conn.execute("""
            UPDATE users
            SET role = 'user'
            WHERE role IS NULL
               OR role NOT IN ('user', 'admin', 'handler')
        """)

def create_incident(
    user_id,
    category,
    description,
    latitude,
    longitude,
    risk_level,
    image_path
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
                image_path
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                category,
                description,
                latitude,
                longitude,
                risk_level,
                image_path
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


def update_incident_status(incident_id, status):
    valid_statuses = (
        "Submitted",
        "Pending",
        "Under Review",
        "Assigned",
        "Resolved",
        "Rejected"
    )

    if status not in valid_statuses:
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

if __name__ == "__main__":
    init_db()
    print("Awn database initialized.")