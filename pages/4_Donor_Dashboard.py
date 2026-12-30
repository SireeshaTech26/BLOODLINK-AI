"""Page 4: Donor Dashboard, Profile Editing, Smart Notifications & Voice Readout."""

from __future__ import annotations

import streamlit as st

import database as db
import matching
import ui_components as ui
import voice_assistant

ui.init_page("Donor Dashboard | BloodLink AI", active_nav="Donor Portal")

ui.render_hero(
    badge="Donor Portal",
    title="Donor Dashboard & Notifications",
    subtitle="Manage your profile, alert consent, unread notifications, and LIFE AI voice readout.",
    variant="donor",
)

donor_id = st.session_state.get("donor_id")
all_donors = db.get_all_donors()

if not donor_id:
    st.warning("Sign in on **Donor Auth** or load a fictional demo donor session below:")
    demo_map = {f"{d['full_name']} ({d['blood_group']} — {d['city']})": d["id"] for d in all_donors}
    chosen = st.selectbox("Demo Donor Account", list(demo_map.keys()))
    if st.button("Load Demo Donor Session"):
        st.session_state["donor_id"] = demo_map[chosen]
        st.rerun()
    ui.render_footer()
    st.stop()

donor = db.get_donor_by_id(donor_id)
if not donor:
    st.error("Donor record not found.")
    ui.render_footer()
    st.stop()

eligible, elig_msg = matching.check_eligibility(donor)
all_notifs = db.get_notifications(donor_id=donor["id"])
unread_notifs = [n for n in all_notifs if not n["is_read"]]

s1, s2, s3, s4 = st.columns(4)
with s1:
    ui.render_stat_card("Blood Group", donor["blood_group"], f"{donor['city']}, {donor['state']}", "activity")
with s2:
    ui.render_stat_card("Unread Alerts", len(unread_notifs), f"Total alerts: {len(all_notifs)}", "bell")
with s3:
    ui.render_stat_card("Impact Points", donor["points"], donor["badge_tier"], "award")
with s4:
    ui.render_stat_card("Operational Status", "Ready" if eligible else "Paused", elig_msg, "shield")

ui.render_html("<div style='height:12px;'></div>")

latest_msg = all_notifs[0]["message"] if all_notifs else ""
unread_combined = " ... ".join(n["message"] for n in unread_notifs) if unread_notifs else ""
voice_lang = st.selectbox(
    "LIFE AI Notification Voice Language",
    db.SUPPORTED_LANGUAGES,
    index=db.SUPPORTED_LANGUAGES.index(donor["preferred_language"]) if donor["preferred_language"] in db.SUPPORTED_LANGUAGES else 0,
)
voice_assistant.render_voice_widget(
    language=voice_lang,
    text_to_speak=latest_msg,
    latest_notification_text=latest_msg,
    all_unread_text=unread_combined,
    show_mic=False,
)

col_prof, col_notifs = st.columns([0.95, 1.45])

with col_prof:
    st.markdown("#### Edit Donor Profile & Consent")
    with st.form("donor_profile_edit_form"):
        phone_val = st.text_input("Mobile Number", value=donor["phone"])
        city_val = st.selectbox("City", sorted(db.CITY_METADATA.keys()), index=sorted(db.CITY_METADATA.keys()).index(donor["city"]))
        avail_val = st.checkbox("Available for donation", value=bool(donor["is_available"]))
        consent_val = st.checkbox("Consent to receive verified blood alerts", value=bool(donor.get("alert_consent", 1)))
        pref_ch = st.selectbox("Alert Preference", db.ALERT_PREFERENCES, index=db.ALERT_PREFERENCES.index(donor.get("alert_preference", "In-App")))
        pref_lang = st.selectbox("Preferred Language", db.SUPPORTED_LANGUAGES, index=db.SUPPORTED_LANGUAGES.index(donor["preferred_language"]))
        if st.form_submit_button("Save Profile Changes", width="stretch"):
            ok, msg = db.update_donor_profile(donor["id"], phone_val, city_val, avail_val, consent_val, pref_ch, pref_lang)
            if ok:
                st.session_state["flash_success"] = msg
                st.rerun()
            else:
                st.error(msg)

with col_notifs:
    h_col1, h_col2 = st.columns([2, 1])
    h_col1.markdown("#### Notifications & Alert History")
    if unread_notifs and h_col2.button("Mark All Read", width="stretch"):
        db.mark_all_notifications_read(donor["id"])
        st.rerun()

    if not all_notifs:
        ui.render_empty_state("No Notifications", "Verified blood alerts matched to you will appear here.", "bell")
    else:
        for n in all_notifs:
            unread_badge = "<span class='notif-pill'>NEW UNREAD</span> " if not n["is_read"] else ""
            ui.render_html(
                f"""
                <div class="saas-card">
                    {unread_badge}<strong style="color:#101A2C;">Alert #{n['id']}</strong> • {n['channel']} •
                    Match: <b>{n['match_score']}%</b> ({n['distance_km']} km)<br>
                    <p style="color:#101A2C;margin:0.45rem 0;">{n['message']}</p>
                    <span style="color:#52607A;font-size:0.8rem;">
                        Why matched: {n['match_explanation']}<br>
                        Status: <b>{n['status']}</b> • Verified by: {n['human_verified_by']} • {n['created_at']}
                    </span>
                </div>
                """
            )
            b1, b2, b3 = st.columns([1, 1, 1])
            if n["status"] == "Sent":
                if b1.button("Accept", key=f"acc_{n['id']}"):
                    db.respond_to_notification(n["id"], "Accepted")
                    st.rerun()
                if b2.button("Decline", key=f"dec_{n['id']}"):
                    db.respond_to_notification(n["id"], "Declined")
                    st.rerun()
            if not n["is_read"]:
                if b3.button("Mark Read", key=f"read_{n['id']}"):
                    db.mark_notification_read(n["id"])
                    st.rerun()

ui.render_footer()
