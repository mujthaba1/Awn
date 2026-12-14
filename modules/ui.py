
import streamlit as st

# --------------------------------------------------
# COMMON APPLICATION HEADER
# --------------------------------------------------

ROLE_LABELS = {
    "user": "User",
    "handler": "Response Officer",
    "admin": "Admin"
}


def show_header(title, description, show_role=False):

    user = st.session_state.user

    st.title("🌱 عون | Awn")
    st.caption("Together for a cleaner Al Dhafra")

    st.subheader(title)
    st.write(description)

    st.write(f"Welcome, **{user['name']}**")

    if show_role:
        st.caption(f"Role: {ROLE_LABELS.get(user['role'], 'User')}")

    st.divider()


def show_logout():

    if st.sidebar.button("Sign Out", use_container_width=True):
        st.session_state.user = None

        st.session_state.pop(
            "incident_submitted_message", None
        )

        st.rerun()
