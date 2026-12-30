"""Page 3: Authorised NGO Dashboard, AI Fake/Duplicate Review & Admin Verification."""

from __future__ import annotations

import json
import pandas as pd
import streamlit as st

import database as db
import ui_components as ui

ui.init_page("NGO & Admin Dashboard | BloodLink AI", active_nav="NGO & Admin")

ui.render_hero(
    badge="Human-in-the-Loop Governance",
    title="Authorised NGO & Admin Verification",
    subtitle="Review AI risk indicators, inspect duplicate request flags, and authorise verified blood alerts.",
    variant="ngo",
)

auth_user = st.session_state.get("auth_user")

tab_portal, tab_register, tab_admin = st.tabs(["NGO Verification Console", "NGO Registration", "Admin NGO Verification"])

with tab_register:
    ui.render_html("<div class='saas-card'><h4>Register a Partner NGO</h4><p>New NGOs require Admin verification before approving blood requests.</p></div>")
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
        if st.form_submit_button("Register NGO", width="stretch"):
            ok, msg, _ = db.register_ngo(n_name, n_email, n_pw, n_reg, n_city, n_off, n_phone)
            if ok:
                st.success(msg)
            else:
                st.error(msg)

with tab_admin:
    ui.render_html("<div class='saas-card'><h4>Admin-Controlled NGO Verification</h4><p>Authorise or revoke NGO verification privileges.</p></div>")
    ngos = db.get_all_ngos()
    for n in ngos:
        c1, c2, c3 = st.columns([2.4, 1.0, 1.0])
        c1.write(f"**{n['name']}** (`{n['registration_number']}`) — {n['city']}, {n['state']} (Officer: {n['contact_officer']})")
        c2.write("Verified" if n["admin_verified"] else "Pending Admin")
        btn_lbl = "Revoke" if n["admin_verified"] else "Approve NGO"
        if c3.button(btn_lbl, key=f"adm_ngo_{n['id']}", width="stretch"):
            db.set_ngo_admin_verification(n["id"], not bool(n["admin_verified"]))
            st.rerun()

with tab_portal:
    if not auth_user or auth_user.get("role") != "ngo":
        st.info("Sign in as an Authorised NGO (Demo: `redshield.ngo@example.org` / `Ngo@123`).")
        with st.form("ngo_login_form"):
            ngo_email = st.text_input("NGO Email", value="redshield.ngo@example.org")
            ngo_pass = st.text_input("Password", type="password", value="Ngo@123")
            if st.form_submit_button("Sign In as NGO", width="stretch"):
                with st.spinner("Authenticating NGO..."):
                    u = db.authenticate_user(ngo_email, ngo_pass, expected_role="ngo")
                if u:
                    st.session_state["auth_user"] = u
                    st.rerun()
                else:
                    st.error("Invalid NGO credentials.")
        ui.render_footer()
        st.stop()

    ngo_profile = auth_user["profile"]
    if not ngo_profile.get("admin_verified"):
        st.warning("Your NGO account is pending Admin Verification. Use the 'Admin NGO Verification' tab to approve it.")
        ui.render_footer()
        st.stop()

    st.success(f"Authorised NGO: **{ngo_profile['name']}** (`{ngo_profile['registration_number']}`) — Officer: **{ngo_profile['contact_officer']}**")

    pending_requests = db.get_blood_requests(status="Pending NGO Verification")
    col_rev, col_audit = st.columns([1.15, 1.1])

    with col_rev:
        st.markdown("#### Review Pending Blood Requests")
        if not pending_requests:
            ui.render_empty_state("Queue Clear", "All blood requests have been reviewed by an NGO officer.", "shield")
        else:
            req_map = {f"#{r['id']} | {r['blood_group']} ({r['urgency']}) — {r['hospital_name']}": r for r in pending_requests}
            sel_req = req_map[st.selectbox("Select Pending Request", list(req_map.keys()))]

            indicators = json.loads(sel_req.get("ai_indicators") or "[]")
            dup_flags = db.get_duplicate_flags(int(sel_req["id"]))

            ui.render_html(
                f"""
                <div class="saas-card">
                    <span class="blood-badge">{sel_req['blood_group']}</span>
                    &nbsp;<strong style="color:#101A2C;">{sel_req['hospital_name']}</strong> ({sel_req['city']})<br>
                    <span style="color:#52607A;font-size:0.86rem;">
                        Case: <code>{sel_req['patient_code']}</code> • Units: <b>{sel_req['units_needed']}</b> •
                        Urgency: <b>{sel_req['urgency']}</b> • AI Risk Score: <b>{sel_req['ai_risk_score']}/100</b>
                    </span>
                </div>
                """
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
                if st.form_submit_button("Submit Human Decision", width="stretch"):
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
                        st.session_state["flash_success"] = msg
                        st.rerun()
                    else:
                        st.error(msg)

    with col_audit:
        st.markdown("#### Verification Audit Trail")
        verifs = db.get_verification_records()
        if verifs:
            df_v = pd.DataFrame(verifs)[["id", "request_id", "ngo_officer", "decision", "previous_status", "new_status", "created_at"]]
            df_v.columns = ["ID", "Req ID", "Officer", "Decision", "From", "To", "Timestamp"]
            st.dataframe(df_v, width="stretch", hide_index=True, height=320)
        else:
            ui.render_empty_state("No Verification Records", "Human verification decisions will be logged here.", "shield")

        st.markdown("#### Coordinated Donor Responses")
        resps = db.get_donor_responses()
        if resps:
            st.dataframe(pd.DataFrame(resps)[["request_id", "full_name", "blood_group", "response", "created_at"]], width="stretch", hide_index=True, height=180)
        else:
            ui.render_empty_state("No Donor Responses", "Donor responses will appear here once alerts are answered.", "bell")

ui.render_footer()
