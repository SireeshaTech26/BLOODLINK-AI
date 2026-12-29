"""Page 3: Authorised NGO Dashboard, AI Fake/Duplicate Review & Human Gate."""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
import streamlit as st

import database as db

st.set_page_config(page_title="NGO Dashboard | BloodLink AI", page_icon="🛡️", layout="wide")
db.init_db()

css_path = Path(__file__).resolve().parent.parent / "assets" / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

st.markdown(
    """
    <div class="bloodlink-hero hero-ngo">
        <h1>🛡️ Authorised NGO Verification & Coordination</h1>
        <p>Human-in-the-loop review of AI risk scores, duplicate flags, and request approvals before alerts.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

auth_user = st.session_state.get("auth_user")

tab_portal, tab_register, tab_admin = st.tabs(["🛡️ NGO Verification Console", "📝 NGO Registration", "⚙️ Admin NGO Verification"])

with tab_register:
    st.markdown("#### Register a Partner NGO")
    with st.form("ngo_reg_form"):
        r1, r2 = st.columns(2)
        with r1:
            n_name = st.text_input("NGO Name *", placeholder="e.g. SevaPulse Foundation")
            n_email = st.text_input("Official Email *", placeholder="seva@example.org")
            n_pw = st.text_input("Password *", type="password")
        with r2:
            n_reg = st.text_input("Registration Number *", placeholder="NGO-KA-2026-991")
            n_city = st.selectbox("City *", sorted(db.CITY_METADATA.keys()))
            n_off = st.text_input("Contact Officer *", placeholder="Anil Kumar")
            n_phone = st.text_input("Phone *", placeholder="+919845001199")
        if st.form_submit_button("Register NGO", use_container_width=True):
            ok, msg, _ = db.register_ngo(n_name, n_email, n_pw, n_reg, n_city, n_off, n_phone)
            if ok:
                st.success(msg)
            else:
                st.error(msg)

with tab_admin:
    st.markdown("#### Admin-Controlled NGO Verification")
    ngos = db.get_all_ngos()
    for n in ngos:
        c1, c2, c3 = st.columns([2.2, 1.0, 1.0])
        c1.write(f"**{n['name']}** (`{n['registration_number']}`) • {n['city']}, {n['state']} • Officer: {n['contact_officer']}")
        c2.write("✅ Admin Verified" if n["admin_verified"] else "⏳ Pending Admin")
        btn_lbl = "Revoke" if n["admin_verified"] else "Approve NGO"
        if c3.button(btn_lbl, key=f"adm_ngo_{n['id']}"):
            db.set_ngo_admin_verification(n["id"], not bool(n["admin_verified"]))
            st.rerun()

with tab_portal:
    if not auth_user or auth_user.get("role") != "ngo":
        st.info("Sign in as an Authorised NGO (Demo: `redshield.ngo@example.org` / `Ngo@123`).")
        with st.form("ngo_login_form"):
            ngo_email = st.text_input("NGO Email", value="redshield.ngo@example.org")
            ngo_pass = st.text_input("Password", type="password", value="Ngo@123")
            if st.form_submit_button("Sign In as NGO", use_container_width=True):
                u = db.authenticate_user(ngo_email, ngo_pass, expected_role="ngo")
                if u:
                    st.session_state["auth_user"] = u
                    st.rerun()
                else:
                    st.error("Invalid NGO credentials.")
        st.stop()

    ngo_profile = auth_user["profile"]
    if not ngo_profile.get("admin_verified"):
        st.warning("Your NGO account is pending Admin Verification. Use the 'Admin NGO Verification' tab to approve it.")
        st.stop()

    st.success(f"Authorised NGO: **{ngo_profile['name']}** (`{ngo_profile['registration_number']}`) • Officer: **{ngo_profile['contact_officer']}**")

    pending_requests = db.get_blood_requests(status="Pending NGO Verification")
    col_rev, col_audit = st.columns([1.15, 1.1])

    with col_rev:
        st.markdown("#### Review Pending Blood Requests")
        if not pending_requests:
            st.success("All requests have been reviewed!")
        else:
            req_map = {f"#{r['id']} | {r['blood_group']} ({r['urgency']}) — {r['hospital_name']}": r for r in pending_requests}
            sel_req = req_map[st.selectbox("Select Pending Request", list(req_map.keys()))]

            indicators = json.loads(sel_req.get("ai_indicators") or "[]")
            dup_flags = db.get_duplicate_flags(int(sel_req["id"]))

            st.markdown(
                f"""
                <div class="glass-card">
                    <span class="blood-pill">{sel_req['blood_group']}</span>
                    &nbsp;<strong>{sel_req['hospital_name']}</strong> ({sel_req['city']})<br>
                    <span style="color:#94A3B8;font-size:0.88rem;">
                        Case: <code>{sel_req['patient_code']}</code> • Units: <b>{sel_req['units_needed']}</b> •
                        Urgency: <b>{sel_req['urgency']}</b> • AI Risk Score: <b style="color:#FBBF24;">{sel_req['ai_risk_score']}/100</b>
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if indicators:
                st.warning("**AI Suspicious Indicators (Advisory Only — Human Review Required):**\n- " + "\n- ".join(indicators))
            if dup_flags:
                st.error("**Possible Duplicate Requests Detected:**\n" + "\n".join(
                    f"- Matches Request #{d['matched_request_id']} ({d['similarity_score']}%): {d['reason']}" for d in dup_flags
                ))

            with st.form("ngo_human_decision_form"):
                c1 = st.checkbox("Confirmed hospital license & blood bank callback")
                c2 = st.checkbox("Verified patient requisition & unit count")
                c3 = st.checkbox("Reviewed AI risk / duplicate flags & confirmed not duplicate")
                decision = st.radio("Human Verification Decision", ("Approved", "Flagged", "Rejected"), horizontal=True)
                notes = st.text_area("Verification Notes", placeholder="Confirmed directly with hospital blood bank.")
                if st.form_submit_button("Submit Human Decision", use_container_width=True):
                    ok, msg = db.submit_ngo_verification(
                        request_id=int(sel_req["id"]),
                        ngo_officer=ngo_profile["contact_officer"],
                        organization=ngo_profile["name"],
                        decision=decision,
                        checklist={"hospital_license_valid": c1, "patient_requisition_confirmed": c2, "no_duplicate_request": c3},
                        notes=notes,
                        ngo_id=int(ngo_profile["id"]),
                    )
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

    with col_audit:
        st.markdown("#### Verification & Coordination Audit Trail")
        verifs = db.get_verification_records()
        if verifs:
            df_v = pd.DataFrame(verifs)[["id", "request_id", "ngo_officer", "decision", "previous_status", "new_status", "created_at"]]
            df_v.columns = ["ID", "Req ID", "Officer", "Decision", "From", "To", "Timestamp"]
            st.dataframe(df_v, use_container_width=True, hide_index=True, height=340)

        st.markdown("#### Recent Donor Responses")
        resps = db.get_donor_responses()
        if resps:
            st.dataframe(pd.DataFrame(resps)[["request_id", "full_name", "blood_group", "response", "created_at"]], use_container_width=True, hide_index=True, height=180)
