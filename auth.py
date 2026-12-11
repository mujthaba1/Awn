
import sqlite3
import bcrypt

from database import get_connection

VALID_ROLES = ("user", "admin", "handler")

def register_user(name, email, password):

    name = name.strip()
    email = email.strip().lower()

    if not name or not email or not password:
        return False, "All fields are required."

    if len(password) < 8:
        return False, "Password must contain at least 8 characters."

    if len(password.encode("utf-8")) > 72:
        return False, "Password is too long."

    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    )

    try:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (name, email, password_hash, role)
                VALUES (?, ?, ?, 'user')
                """,
                (name, email, password_hash)
            )

        return True, "Account created successfully."

    except sqlite3.IntegrityError:
        return False, "This email is already registered."

def login_user(email, password):

    email = email.strip().lower()

    with get_connection() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

    if user is None:
        return None

    if bcrypt.checkpw(
        password.encode("utf-8"),
        user["password_hash"]
    ):
        return {
            "user_id": user["user_id"],
            "name": user["name"],
            "email": user["email"],
            "points": user["points"],
            "role": user["role"]
        }

    return None

def set_user_role(email, role):
    """
    Local administrative utility.
    Do not expose this function directly to ordinary users.
    """

    email = email.strip().lower()
    role = role.strip().lower()

    if role not in VALID_ROLES:
        return False, "Invalid role."

    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE users SET role = ? WHERE email = ?",
            (role, email)
        )

        if cursor.rowcount == 0:
            return False, "User not found."

    return True, f"Role updated to {role}."