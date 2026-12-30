"""Page 12: Profile & Settings — Account, Consent & Session Management."""

from __future__ import annotations

import streamlit as st

import database as db
import ui_components as ui

ui.init_page("Profile & Settings | BloodLink AI", active_nav="Profile & Settings")

ui.render_hero(
    badge="Account & Preferences",
    title="Profile & Platform Settings",
    subtitle="Manage your active session, donor alert consent, preferred language, and notification channels.",
)

auth_user = st.session_state.get("auth_user")
donor_id = st.session_state.get("donor_id")

if not auth_user and not donor_id:
    ui.render_empty_state(
        "No Active Session",
        "Sign in via Donor Auth, Hospital Portal, or NGO & Admin to manage your profile and settings.",
        "users",
    )
    c1, c2, c3 = st.columns(3)
    if c1.button("Go to Donor Auth", width="stretch"):
        st.switch_page("pages/1_Donor_Registration.py")
    if c2.button("Go to Hospital Portal", width="stretch"):
        st.switch_page("pages/2_Hospital_Dashboard.py")
    if c3.button("Go to NGO & Admin", width="stretch"):
        st.switch_page("pages/3_NGO_Dashboard.py")
    ui.render_footer()
    st.stop()

role = auth_user["role"] if auth_user else "donor"
display_name = auth_user["display_name"] if auth_user else "Donor Session"

with st.container(border=True):
    st.markdown(f"#### Active Account: {display_name} (`{role.upper()}`)")
    if role == "donor" or donor_id:
        d_id = donor_id or auth_user["profile"]["id"]
        donor = db.get_donor_by_id(d_id)
        if donor:
            with st.form("profile_settings_form"):
                c1, c2 = st.columns(2)
                with c1:
                    phone = st.text_input("Mobile Number", value=donor["phone"])
                    city = st.selectbox("City", sorted(db.CITY_METADATA.keys()), index=sorted(db.CITY_METADATA.keys()).index(donor["city"]))
                    pref_lang = st.selectbox("Preferred Language", db.SUPPORTED_LANGUAGES, index=db.SUPPORTED_LANGUAGES.index(donor["preferred_language"]))
                with c2:
                    alert_pref = st.selectbox("Alert Channel Preference", db.ALERT_PREFERENCES, index=db.ALERT_PREFERENCES.index(donor.get("alert_preference", "In-App")))
                    is_avail = st.checkbox("Available for emergency blood donation", value=bool(donor["is_available"]))
                    consent = st.checkbox("Consent to receive human-verified alerts", value=bool(donor.get("alert_consent", 1)))
                if st.form_submit_button("Update Profile & Settings", width="stretch"):
                    ok, msg = db.update_donor_profile(donor["id"], phone, city, is_avail, consent, alert_pref, pref_lang)
                    if ok:
                        st.session_state["flash_success"] = msg
                        st.rerun()
                    else:
                        st.error(msg)
    else:
        prof = auth_user.get("profile", {})
        st.json({k: v for k, v in prof.items() if k != "password_hash"})

    if st.button("Sign Out of Current Session", width="stretch"):
        st.session_state.pop("auth_user", None)
        st.session_state.pop("donor_id", None)
        st.session_state["flash_success"] = "Signed out cleanly."
        st.rerun()

ui.render_footer()
