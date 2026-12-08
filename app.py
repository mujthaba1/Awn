import streamlit as st
import base64

from pathlib import Path
import streamlit as st
from database import init_db
from auth import register_user, login_user

st.set_page_config(
    page_title="Awn | عون",
    page_icon="🌱",
    layout="centered"
)

init_db()

if "user" not in st.session_state:
    st.session_state.user = None

def set_login_background():

    image_path = (
        Path(__file__).parent
        / "assets"
        / "awn_beach.png"
    )

    if not image_path.exists():
        st.warning("Background image not found.")
        return

    encoded_image = base64.b64encode(
        image_path.read_bytes()
    ).decode("utf-8")

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-image:
                linear-gradient(
                    rgba(5, 25, 35, 0.42),
                    rgba(5, 25, 35, 0.55)
                ),
                url("data:image/png;base64,{encoded_image}");

            background-size: cover;
            background-position: center;
            background-attachment: fixed;
        }}

        .stMain {{
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
        }}

        .stMainBlockContainer {{
            width: 100%;
            max-width: 460px;
            margin: auto !important;
            padding: 2rem;
            background: rgba(255, 255, 255, 0.94);
            border-radius: 20px;
            box-shadow: 0 12px 40px rgba(0, 0, 0, 0.22);
        }}
        </style>
        """,
        unsafe_allow_html=True
    )

def handle_registration():

    name = st.session_state.reg_name
    email = st.session_state.reg_email
    password = st.session_state.reg_password
    confirm = st.session_state.reg_confirm

    if password != confirm:
        st.session_state.registration_error = "Passwords do not match."
        return

    success, message = register_user(
        name,
        email,
        password
    )

    if success:
        # Clear all registration fields
        st.session_state.reg_name = ""
        st.session_state.reg_email = ""
        st.session_state.reg_password = ""
        st.session_state.reg_confirm = ""

        # Show success state
        st.session_state.registration_success = True
        st.session_state.registration_error = ""

    else:
        st.session_state.registration_error = message

def show_authentication():

    set_login_background()

    st.title("🌱 عون | Awn")
    st.caption("Together for a cleaner Al Dhafra")

    login_tab, register_tab = st.tabs(
        ["Sign In", "Create Account"]
    )

    with login_tab:
      
        with st.form("login_form"):

            email = st.text_input("Email address")
            password = st.text_input(
                "Password",
                type="password"
            )

            submitted = st.form_submit_button(
                "Sign In",
                use_container_width=True
            )

            if submitted:

                user = login_user(email, password)

                if user:
                    st.session_state.user = user
                    st.session_state.registration_success = False
                    st.rerun()

                else:
                    st.error("Invalid email or password.")

    with register_tab:

        if st.session_state.get("registration_success"):

            st.success(
                "Account created successfully.",
                icon="✅"
            )

            st.info("You can now sign in.")

        else:

            with st.form("register_form"):

                name = st.text_input(
                    "Full name",
                    key="reg_name"
                )

                email = st.text_input(
                    "Email address",
                    key="reg_email"
                )

                password = st.text_input(
                    "Password",
                    type="password",
                    key="reg_password"
                )

                confirm = st.text_input(
                    "Confirm password",
                    type="password",
                    key="reg_confirm"
                )

                st.form_submit_button(
                    "Create Account",
                    use_container_width=True,
                    on_click=handle_registration
                )

            if st.session_state.get("registration_error"):
                st.error(st.session_state.registration_error)


def show_dashboard():

    user = st.session_state.user

    st.title("🌱 عون | Awn")
    st.write(f"Welcome, {user['name']}!")

    col1, col2 = st.columns(2)

    with col1:
        st.metric("Your Points", user["points"])

    with col2:
        st.metric("Reports Submitted", 0)

    st.divider()

    page = st.radio(
        "Navigation",
        [
            "Home",
            "Report Litter",
            "Clean Up",
            "Leaderboard",
            "My Contributions"
        ],
        horizontal=True
    )

    if page == "Home":

        st.subheader("Community Dashboard")

        st.write(
            "Help keep Al Dhafra clean. "
            "Report litter, participate in cleanups "
            "and make a difference."
        )

    elif page == "Report Litter":

        st.subheader("Report Litter")
        st.info("Reporting functionality is coming next.")

    elif page == "Clean Up":

        st.subheader("Community Cleanup")
        st.info("Cleanup functionality is coming next.")

    elif page == "Leaderboard":

        st.subheader("Community Leaderboard")
        st.info("Leaderboard functionality is coming next.")

    elif page == "My Contributions":

        st.subheader("My Contributions")
        st.info("Your contributions will appear here.")

    st.divider()

    if st.button("Sign Out"):
        st.session_state.user = None
        st.rerun()


if st.session_state.user is None:
    show_authentication()
    set_login_background()
else:
    show_dashboard()
