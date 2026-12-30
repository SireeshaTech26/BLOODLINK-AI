"""Page 7: Donor Appreciation System, Milestones & Demo Certificates."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import database as db
import ui_components as ui

ui.init_page("Appreciation | BloodLink AI", active_nav="Appreciation")

ui.render_hero(
    badge="Donor Recognition",
    title="Donor Appreciation & Demo Certificates",
    subtitle="Recognition badges, contribution milestones, and watermarked fictional demo certificates.",
)

donors = db.get_all_donors()
hospitals = db.get_all_hospitals()
requests_list = db.get_blood_requests()

col_lb, col_award = st.columns([1.2, 1.0])

with col_lb:
    st.markdown("#### Donor Contribution Leaderboard")
    leaderboard = db.get_leaderboard(limit=10)
    if leaderboard:
        df_lb = pd.DataFrame(leaderboard)[
            ["full_name", "blood_group", "city", "total_donations", "points", "badge_tier"]
        ]
        df_lb.columns = ["Donor", "Blood", "City", "Demo Donations", "Points", "Badge"]
        st.dataframe(df_lb, width="stretch", hide_index=True, height=300)
    else:
        ui.render_empty_state("No Leaderboard Data", "Registered donors will appear here.", "award")

    st.markdown("#### Milestone Progress (Next Tier)")
    top_d = donors[0] if donors else None
    if top_d:
        pts = int(top_d["points"])
        next_goal = 1000 if pts < 1000 else 1500
        st.progress(min(1.0, pts / next_goal), text=f"{top_d['full_name']}: {pts}/{next_goal} pts ({top_d['badge_tier']})")

with col_award:
    st.markdown("#### Issue Demo Appreciation Certificate")
    with st.form("appreciation_form"):
        donor_opts = {f"{d['full_name']} ({d['blood_group']} — {d['city']})": d["id"] for d in donors}
        chosen_donor = st.selectbox("Select Donor", list(donor_opts.keys()))
        chosen_hosp = st.selectbox("Hospital", [h["name"] for h in hospitals])
        units = st.number_input("Units Donated (Demo)", min_value=1, max_value=3, value=1, step=1)
        req_opts = {"None (General Demo Record)": None}
        for r in requests_list:
            if r["status"] != "Fulfilled":
                req_opts[f"#{r['id']} {r['blood_group']} — {r['hospital_name']}"] = r["id"]
        chosen_req = st.selectbox("Linked Request (Optional)", list(req_opts.keys()))
        custom_msg = st.text_input("Appreciation Note", placeholder="Thank you for your life-saving contribution!")
        if st.form_submit_button("Award Points & Issue Demo Certificate", width="stretch"):
            ok, msg, _ = db.record_donation_and_appreciate(
                donor_id=donor_opts[chosen_donor],
                hospital_name=chosen_hosp,
                units_donated=int(units),
                custom_message=custom_msg,
                request_id=req_opts[chosen_req],
            )
            if ok:
                st.success(msg)
                st.balloons()
            else:
                st.error(msg)

st.markdown("---")
st.markdown("#### Digital Appreciation Certificates (Demo Records)")
certs = db.get_appreciation_certificates()
if certs:
    cols = st.columns(min(3, len(certs)))
    for idx, item in enumerate(certs[:3]):
        with cols[idx]:
            ui.render_html(
                f"""
                <div class="cert-card">
                    <div class="cert-watermark">DEMO CERTIFICATE</div>
                    <div style="font-size:0.74rem;letter-spacing:0.12em;color:#D4AF37;font-weight:700;">
                        BLOODLINK AI • CERTIFICATE OF APPRECIATION
                    </div>
                    <h3 style="margin:0.5rem 0;color:#101A2C;">{item['donor_name']}</h3>
                    <div style="color:#D7263D;font-weight:700;font-size:0.9rem;">{item['recognition_title']}</div>
                    <p style="color:#52607A;font-size:0.86rem;margin:0.45rem 0;">{item['message']}</p>
                    <div style="margin-top:0.8rem;font-size:0.78rem;color:#52607A;">
                        Hospital: <b style="color:#101A2C;">{item['hospital_name']}</b> • Issued: <b>{item['issue_date']}</b><br>
                        Ref: <code>{item['certificate_code']}</code> • <b style="color:#101A2C;">+{item['points_awarded']} pts</b>
                    </div>
                </div>
                """
            )
else:
    ui.render_empty_state("No Certificates Yet", "Issued demo appreciation certificates will appear here.", "award")

st.markdown("#### Fictional Demo Donation History")
hist = db.get_donation_history()
if hist:
    df_h = pd.DataFrame(hist)[["id", "full_name", "blood_group", "hospital_name", "units_donated", "donation_date"]]
    df_h.columns = ["ID", "Donor", "Blood", "Hospital", "Units", "Date (Demo)"]
    st.dataframe(df_h, width="stretch", hide_index=True)
else:
    ui.render_empty_state("No Donation History", "Demo donation records will appear here.", "activity")

ui.render_footer()
