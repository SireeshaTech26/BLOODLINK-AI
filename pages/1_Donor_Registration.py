"""Page 1: Secure Donor Registration, Login, Consent & Profile."""

from __future__ import annotations

from datetime import date
from pathlib import Path
import streamlit as st

import database as db

st.set_page_config(page_title="Donor Registration | BloodLink AI", page_icon="🩸", layout="wide")
db.init_db()

css_path = Path(__file__).resolve().parent.parent / "assets" / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

st.markdown(
    """
    <div class="bloodlink-hero hero-donor">
        <h1>🩸 Donor Registration & Secure Login</h1>
        <p>Register with age eligibility (18+), location, availability, and explicit alert consent.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_login, tab_register = st.tabs(["🔐 Donor Sign In", "📝 New Donor Registration"])

with tab_login:
    st.markdown("#### Sign In to Your Donor Account")
    with st.form("donor_login_form"):
        login_email = st.text_input("Email Address", placeholder="aarav.sharma@example.org")
        login_password = st.text_input("Password", type="password", placeholder="Donor@123")
        submitted_login = st.form_submit_button("Sign In", use_container_width=True)

    if submitted_login:
        user = db.authenticate_user(login_email, login_password, expected_role="donor")
        if user and user.get("profile"):
            st.session_state["auth_user"] = user
            st.session_state["donor_id"] = user["profile"]["id"]
            st.success(f"Welcome back, {user['display_name']}! Open **4_Donor_Dashboard** in the sidebar.")
        else:
            st.error("Invalid donor credentials. (Demo: `aarav.sharma@example.org` / `Donor@123`)")

with tab_register:
    st.markdown("#### Create Verified Donor Profile")
    with st.form("donor_register_form"):
        c1, c2 = st.columns(2)
        with c1:
            full_name = st.text_input("Full Name *", placeholder="e.g. Meera Krishnan")
            email = st.text_input("Email Address *", placeholder="meera.k@example.org")
            phone = st.text_input("Mobile Number *", placeholder="+919876543210")
            password = st.text_input("Password * (min 8 chars, letters + digits)", type="password")
        with c2:
            blood_group = st.selectbox("Blood Group *", db.VALID_BLOOD_GROUPS)
            age = st.number_input("Age Eligibility (18-65) *", min_value=18, max_value=65, value=25, step=1)
            gender = st.selectbox("Gender *", ("Female", "Male", "Other"))
            city = st.selectbox("City (auto-maps District & State) *", sorted(db.CITY_METADATA.keys()))

        dist_preview, state_preview, _, _ = db.CITY_METADATA[city]
        st.caption(f"Location mapping: **{city}**, District: **{dist_preview}**, State: **{state_preview}**")

        c3, c4, c5 = st.columns(3)
        with c3:
            preferred_lang = st.selectbox("Preferred Language", db.SUPPORTED_LANGUAGES)
            alert_pref = st.selectbox("Alert Preference", db.ALERT_PREFERENCES)
        with c4:
            never_donated = st.checkbox("First-time donor", value=True)
            is_available = st.checkbox("Currently available to donate", value=True)
        with c5:
            alert_consent = st.checkbox("I consent to receive verified blood alerts *", value=True)

        last_don_date = None
        if not never_donated:
            picked_date = st.date_input("Last Donation Date", max_value=date.today())
            last_don_date = picked_date.strftime("%Y-%m-%d")

        submitted_reg = st.form_submit_button("Register as Donor", use_container_width=True)

    if submitted_reg:
        ok, msg, new_id = db.register_donor(
            full_name=full_name,
            email=email,
            phone=phone,
            password=password,
            blood_group=blood_group,
            age=int(age),
            gender=gender,
            city=city,
            preferred_language=preferred_lang,
            last_donation_date=last_don_date,
            is_available=is_available,
            alert_consent=alert_consent,
            alert_preference=alert_pref,
        )
        if ok and new_id:
            donor = db.get_donor_by_id(new_id)
            st.session_state["donor_id"] = new_id
            st.session_state["auth_user"] = {"role": "donor", "display_name": full_name, "profile": donor}
            st.success(f"{msg} Signed in automatically! (+50 welcome points)")
            st.balloons()
        else:
            st.error(msg)
