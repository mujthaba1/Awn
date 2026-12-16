import streamlit as st
import base64

from pathlib import Path

from database import init_db
from auth import register_user, login_user

from modules.handler_dashboard import show_handler_dashboard
from modules.habib import show_habib
from modules.ui import show_logout, show_sidebar_user
from modules.admin_dashboard import show_admin_dashboard
from modules.user_dashboard import show_user_dashboard

# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Awn | عون",
    page_icon="🌱",
    layout="wide"
)

init_db()

if "user" not in st.session_state:
    st.session_state.user = None

if "registration_success" not in st.session_state:
    st.session_state.registration_success = False

if "registration_error" not in st.session_state:
    st.session_state.registration_error = ""

# --------------------------------------------------
# LOGIN BACKGROUND
# --------------------------------------------------

def set_login_background():

    image_path = (
        Path(__file__).parent
        / "assets"
        / "awn_beach.png"
    )

    if not image_path.exists():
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


# --------------------------------------------------
# REGISTRATION
# --------------------------------------------------

def handle_registration():

    name = st.session_state.reg_name
    email = st.session_state.reg_email
    password = st.session_state.reg_password
    confirm = st.session_state.reg_confirm

    if password != confirm:
        st.session_state.registration_error = (
            "Passwords do not match."
        )
        return

    success, message = register_user(
        name,
        email,
        password
    )

    if success:

        st.session_state.reg_name = ""
        st.session_state.reg_email = ""
        st.session_state.reg_password = ""
        st.session_state.reg_confirm = ""

        st.session_state.registration_success = True
        st.session_state.registration_error = ""

    else:
        st.session_state.registration_error = message


# --------------------------------------------------
# AUTHENTICATION SCREEN
# --------------------------------------------------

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

        if st.session_state.registration_success:

            st.success(
                "Account created successfully.",
                icon="✅"
            )

            st.info("You can now sign in.")

        else:

            with st.form("register_form"):

                st.text_input(
                    "Full name",
                    key="reg_name"
                )

                st.text_input(
                    "Email address",
                    key="reg_email"
                )

                st.text_input(
                    "Password",
                    type="password",
                    key="reg_password"
                )

                st.text_input(
                    "Confirm password",
                    type="password",
                    key="reg_confirm"
                )

                st.form_submit_button(
                    "Create Account",
                    use_container_width=True,
                    on_click=handle_registration
                )

            if st.session_state.registration_error:
                st.error(st.session_state.registration_error)



# --------------------------------------------------
# APPLICATION ROUTING
# --------------------------------------------------

if st.session_state.user is None:

    show_authentication()

else:

    show_sidebar_user()
    show_logout()

    role = st.session_state.user["role"]

    if role == "admin":

        show_admin_dashboard()

    elif role == "handler":

        show_handler_dashboard()

    else:

        show_user_dashboard()

    # HABIB FLOATING AI ASSISTANT
    if role in ["admin", "handler"]:

        show_habib()
