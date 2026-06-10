import streamlit as st
from database import get_settings, save_settings, get_connection
from auth import create_user, user_exists, require_login, render_change_password, render_change_username

CURRENCIES = ["PKR", "USD", "EUR", "GBP", "AED", "SAR", "INR"]

CURRENCY_SYMBOLS = {
    "PKR": "₨",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "AED": "د.إ",
    "SAR": "﷼",
    "INR": "₹",
}


def get_currency_symbol(currency: str) -> str:
    return CURRENCY_SYMBOLS.get(currency, currency)


def get_default_currency() -> str:
    settings = get_settings()
    return settings["default_currency"] if settings else "PKR"


def render_first_time_setup():
    st.title("🚀 Welcome to AI Business Time Machine Pro")
    st.info("Let's set up your business account. This only takes a minute.")

    with st.form("setup_form"):
        st.subheader("Business Details")
        business_name = st.text_input("Business Name", placeholder="e.g. Al-Noor Traders")

        st.subheader("Admin Account")
        admin_username = st.text_input("Admin Username", placeholder="e.g. admin")
        admin_password = st.text_input("Admin Password", type="password")
        confirm_password = st.text_input("Confirm Password", type="password")

        st.subheader("Preferences")
        default_currency = st.selectbox("Default Currency", CURRENCIES, index=0)

        submitted = st.form_submit_button("✅ Complete Setup", use_container_width=True)

        if submitted:
            errors = []
            if not business_name.strip():
                errors.append("Business name is required.")
            if not admin_username.strip():
                errors.append("Admin username is required.")
            if len(admin_password) < 6:
                errors.append("Password must be at least 6 characters.")
            if admin_password != confirm_password:
                errors.append("Passwords do not match.")

            if errors:
                for e in errors:
                    st.error(e)
            else:
                # Save settings with setup_complete = 1
                conn = get_connection()
                c = conn.cursor()
                c.execute(
                    "INSERT INTO settings (business_name, default_currency, setup_complete) VALUES (?, ?, 1)",
                    (business_name.strip(), default_currency),
                )
                conn.commit()
                conn.close()

                if create_user(admin_username.strip(), admin_password):
                    st.success("Setup complete! You can now log in.")
                    st.rerun()
                else:
                    st.error("Failed to create admin user. Please try again.")


def render_settings_page():
    require_login()
    st.title("⚙️ Settings")

    settings = get_settings()

    tab1, tab2, tab3 = st.tabs(["🏢 Business", "🔑 Change Password", "👤 Change Username"])

    with tab1:
        st.subheader("Business Settings")
        with st.form("business_settings_form"):
            business_name = st.text_input(
                "Business Name",
                value=settings["business_name"] if settings else "",
            )
            default_currency = st.selectbox(
                "Default Currency",
                CURRENCIES,
                index=CURRENCIES.index(settings["default_currency"]) if settings else 0,
            )
            submitted = st.form_submit_button("Save Settings", use_container_width=True)
            if submitted:
                if not business_name.strip():
                    st.error("Business name cannot be empty.")
                else:
                    save_settings(business_name.strip(), default_currency)
                    st.success("Settings saved successfully!")
                    st.rerun()

    with tab2:
        render_change_password()

    with tab3:
        render_change_username()
