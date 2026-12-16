
import streamlit as st

# --------------------------------------------------
# AWN DESIGN SYSTEM
# --------------------------------------------------

PRIMARY = "#176B45"
SECONDARY = "#2E8B57"
LIGHT_GREEN = "#E6F2EA"
BACKGROUND = "#F4F8F5"
TEXT = "#24352C"
MUTED = "#6B7C72"
BORDER = "#E1EAE3"

ROLE_LABELS = {
    "user": "User",
    "handler": "Response Officer",
    "admin": "Admin"
}


# --------------------------------------------------
# GLOBAL CSS
# --------------------------------------------------

def apply_custom_styles():

    st.markdown("""
    <style>

    /* Main application background */

    .stApp {
        background-color: #F4F8F5;
        color: #24352C;
    }

    /* Main content spacing */

    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1450px;
    }

    /* Typography */

    h1, h2, h3, h4 {
        color: #176B45 !important;
        font-weight: 700 !important;
    }

    p, label, .stMarkdown {
        color: #24352C;
    }

    /* Sidebar */

    section[data-testid="stSidebar"] {
        background-color: #EAF3ED;
        border-right: 1px solid #DCE9DF;
    }

    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3 {
        color: #176B45 !important;
    }

    /* Buttons */

    .stButton > button {
        border-radius: 10px;
        border: 1px solid #D5E5DA;
        font-weight: 600;
        transition: all 0.2s ease;
    }

    .stButton > button[kind="primary"] {
        background-color: #176B45;
        color: white;
        border: 1px solid #176B45;
    }

    .stButton > button:hover {
        border-color: #176B45;
        color: #176B45;
    }

    .stButton > button[kind="primary"]:hover {
        background-color: #125638;
        color: white;
    }

    /* Input fields */

    .stTextInput input,
    .stTextArea textarea,
    .stSelectbox div[data-baseweb="select"],
    .stDateInput input,
    .stNumberInput input {
        border-radius: 9px;
        border-color: #D5E5DA;
        background-color: white;
    }

    /* Containers and cards */

    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: white;
        border: 1px solid #E1EAE3;
        border-radius: 14px;
        padding: 10px;
    }

    /* Metrics */

    div[data-testid="stMetric"] {
        background-color: white;
        border: 1px solid #E1EAE3;
        padding: 18px;
        border-radius: 14px;
        box-shadow: 0 2px 8px rgba(23, 107, 69, 0.04);
    }

    div[data-testid="stMetricLabel"] {
        color: #6B7C72;
        font-weight: 600;
    }

    div[data-testid="stMetricValue"] {
        color: #176B45;
        font-weight: 700;
    }

    /* Dataframes */

    div[data-testid="stDataFrame"] {
        border: 1px solid #E1EAE3;
        border-radius: 12px;
        overflow: hidden;
    }

    /* Expanders */

    .streamlit-expanderHeader {
        background-color: white;
        border-radius: 10px;
        font-weight: 600;
    }

    /* Dividers */

    hr {
        border-color: #DCE9DF;
    }

    /* Alerts */

    div[data-testid="stAlert"] {
        border-radius: 10px;
    }

    /* Captions */

    .stCaption {
        color: #6B7C72;
    }

    </style>
    """, unsafe_allow_html=True)


# --------------------------------------------------
# COMMON APPLICATION HEADER
# --------------------------------------------------

def show_header(title, description, show_role=False):

    user = st.session_state.user

    # st.markdown("""
    # <div style="
    #     background: linear-gradient(120deg, #D8C19A, #E8D5AE);
    #     padding: 24px 28px;
    #     border-radius: 16px;
    #     margin-bottom: 24px;
    # ">
    #     <div style="
    #         font-size: 28px;
    #         font-weight: 800;
    #         color: white;
    #     ">
    #         🌱 عون | Awn
    #     </div>
    #     <div style="
    #         font-size: 14px;
    #         color: white;
    #         margin-top: 5px;
    #     ">
    #         Together for a cleaner Al Dhafra
    #     </div>
    # </div>
    # """, unsafe_allow_html=True)

    st.title(title)
    st.write(description)

    if show_role:
        st.caption(
            f"Role: {ROLE_LABELS.get(user['role'], 'User')}"
        )


# --------------------------------------------------
# SIDEBAR NAVIGATION
# --------------------------------------------------

def show_sidebar_navigation(title, items, state_key):

    if state_key not in st.session_state:
        st.session_state[state_key] = items[0]

    if st.session_state[state_key] not in items:
        st.session_state[state_key] = items[0]

    with st.sidebar:

        st.markdown(f"""
            <div style="
                padding: 12px 8px;
                color: #176B45;
                font-size: 17px;
                font-weight: 800;
            ">
                {title}
            </div>
        """, unsafe_allow_html=True)

        for item in items:

            st.button(
                item,
                key=f"{state_key}_{item}",
                use_container_width=True,
                type=(
                    "primary"
                    if st.session_state[state_key] == item
                    else "secondary"
                ),
                on_click=(
                    lambda selected=item, key=state_key:
                        st.session_state.__setitem__(key, selected)
                ),
            )

    return st.session_state[state_key]


def show_sidebar_user():

    user = st.session_state.user

    with st.sidebar:

        # AWN BRANDING
        st.markdown(
            """
            <div style="
                text-align: center;
                padding: 18px 8px 14px 8px;
                margin-bottom: 12px;
            ">
                <div style="
                    font-size: 23px;
                    font-weight: 800;
                    color: #176B45;
                ">
                    🌱 عون | Awn
                </div>
                <div style="
                    font-size: 12px;
                    color: #6B7C72;
                    margin-top: 5px;
                ">
                    Together for a cleaner Al Dhafra
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

        st.markdown("---")

        # LOGGED-IN USER
        st.markdown(
            f"""
            <div style="
                background: #D8C19A;
                padding: 12px 14px;
                border-radius: 10px;
                margin-bottom: 10px;
                color: #FFFFFF;
                font-weight: 600;
            ">
                Welcome,<br>
                {user['name']}
            </div>
            """,
            unsafe_allow_html=True
        )

# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

def show_logout():

    with st.sidebar:

        if st.button(
            "↪ Sign Out",
            use_container_width=True
        ):

            st.session_state.user = None

            st.session_state.pop(
                "incident_submitted_message", None
            )

            st.rerun()
