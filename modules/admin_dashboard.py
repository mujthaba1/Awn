# --------------------------------------------------
# ADMINISTRATOR DASHBOARD
# --------------------------------------------------

import streamlit as st

from database import get_connection
from auth import set_user_role
from modules.ui import show_header, ROLE_LABELS


def show_admin_dashboard():

    show_header(
        "Administrator Dashboard",
        "Manage platform users, roles and overall activity.",
        show_role=True
    )

    with get_connection() as conn:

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

        total_reports = conn.execute(
            "SELECT COUNT(*) FROM incidents"
        ).fetchone()[0]

        admin_count = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'admin'"
        ).fetchone()[0]

    col1, col2, col3 = st.columns(3)

    col1.metric("Registered Users", total_users)
    col2.metric("Environmental Reports", total_reports)
    col3.metric("Administrators", admin_count)

    st.divider()

    with st.expander("Registered Users — Show/Hide", expanded=False):
        st.dataframe(
            [
                {
                    "User ID": row["user_id"],
                    "Name": row["name"],
                    "Email": row["email"],
                    "Role": ROLE_LABELS.get(row["role"], row["role"]),
                    "Registered": row["created_at"]
                }
                for row in users
            ],
            use_container_width=True,
            hide_index=True
        )

    st.divider()
    st.subheader("Manage User Roles")

    eligible_users = [
        dict(row) for row in users
        if row["user_id"] != st.session_state.user["user_id"]
    ]

    if not eligible_users:
        st.info("No other users are available to manage.")
        return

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
            and admin_count <= 1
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
                    f"{selected_user['name']}'s role was updated to "
                    f"{ROLE_LABELS[new_role]}."
                )
                st.rerun()
            else:
                st.error(message)

    if st.session_state.get("role_update_message"):
        st.success(st.session_state.role_update_message)
        del st.session_state["role_update_message"]
