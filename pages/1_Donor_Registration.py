"""Page 1: Secure Donor Registration, Login, Consent & Profile."""

from __future__ import annotations

from datetime import date
import streamlit as st

import database as db
import ui_components as ui

ui.init_page("Donor Registration | BloodLink AI", active_nav="Donor Auth")

ui.render_hero(
    badge="Donor Onboarding",
    title="Donor Registration & Secure Login",
    subtitle="Register with age eligibility (18+), location mapping, availability, and explicit alert consent.",
    variant="donor",
)

tab_login, tab_register = st.tabs(["Donor Sign In", "New Donor Registration"])

with tab_login:
    ui.render_html("<div class='saas-card'><h4>Sign In to Your Donor Account</h4><p>Use your registered email and password to manage your profile and alerts.</p></div>")
    with st.form("donor_login_form"):
        login_email = st.text_input("Email Address", placeholder="aarav.sharma@example.org")
        login_password = st.text_input("Password", type="password", placeholder="Donor@123")
        submitted_login = st.form_submit_button("Sign In", width="stretch")

    if submitted_login:
        with st.spinner("Verifying credentials..."):
            user = db.authenticate_user(login_email, login_password, expected_role="donor")
        if user and user.get("profile"):
            st.session_state["auth_user"] = user
            st.session_state["donor_id"] = user["profile"]["id"]
            st.session_state["flash_success"] = f"Welcome back, {user['display_name']}! You are now signed in."
            st.rerun()
        else:
            st.error("Invalid donor credentials. Demo account: `aarav.sharma@example.org` / `Donor@123`.")

    if st.session_state.get("donor_id"):
        if st.button("Open Donor Dashboard", width="stretch"):
            st.switch_page("pages/4_Donor_Dashboard.py")

with tab_register:
    ui.render_html("<div class='saas-card'><h4>Create Verified Donor Profile</h4><p>All passwords are securely hashed with PBKDF2-HMAC-SHA256.</p></div>")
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
        st.caption(f"Location mapping: {city}, District: {dist_preview}, State: {state_preview}")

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

        submitted_reg = st.form_submit_button("Register as Donor", width="stretch")

    if submitted_reg:
        with st.spinner("Creating donor account..."):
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
            st.success(f"{msg} You are now signed in (+50 welcome points).")
            st.balloons()
        else:
            st.error(msg)

ui.render_footer()
