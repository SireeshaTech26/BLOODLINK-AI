"""Shared SaaS UI Components, SVG Icons, Navbar, Sidebar & Footer for BloodLink AI."""

from __future__ import annotations

from pathlib import Path
import streamlit as st

import database as db

LOGO_SVG = """
<svg width="36" height="36" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect width="36" height="36" rx="10" fill="#101A2C"/>
  <path d="M18 6C18 6 9.5 15.2 9.5 21.2C9.5 25.9 13.3 29.5 18 29.5C22.7 29.5 26.5 25.9 26.5 21.2C26.5 15.2 18 6 18 6Z" fill="#D7263D"/>
  <path d="M12.5 21.5H15.2L16.8 18L19.1 24.5L20.8 21.5H23.5" stroke="#FFFFFF" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="28" cy="8" r="3" fill="#D4AF37"/>
</svg>
"""

HEARTBEAT_SVG = """
<span class="heartbeat-svg">
<svg width="26" height="26" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
  <path d="M12 21.35L10.55 20.03C5.4 15.36 2 12.28 2 8.5C2 5.42 4.42 3 7.5 3C9.24 3 10.91 3.81 12 5.09C13.09 3.81 14.76 3 16.5 3C19.58 3 22 5.42 22 8.5C22 12.28 18.6 15.36 13.45 20.04L12 21.35Z" fill="#D7263D"/>
  <path d="M5.5 11.5H8.8L10.3 8.5L12.7 14.5L14.4 11.5H18.5" stroke="#FFFFFF" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
</span>
"""

ICONS: dict[str, str] = {
    "users": '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#101A2C" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    "activity": '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#D7263D" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
    "bell": '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#D4AF37" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>',
    "award": '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#D4AF37" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="7"/><polyline points="8.21 13.89 7 23 12 20 17 23 15.79 13.88"/></svg>',
    "shield": '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#D4AF37" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>',
    "mic": '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#D7263D" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/></svg>',
    "wifi": '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#101A2C" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.55a11 11 0 0 1 14.08 0"/><path d="M1.42 9a16 16 0 0 1 21.16 0"/><path d="M8.53 16.11a6 6 0 0 1 6.95 0"/><line x1="12" y1="20" x2="12.01" y2="20"/></svg>',
    "hospital": '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#101A2C" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 21h18"/><path d="M5 21V7l8-4v18"/><path d="M19 21V11l-6-4"/><path d="M9 9v0"/><path d="M9 12v0"/><path d="M9 15v0"/><path d="M9 18v0"/></svg>',
}


def render_html(raw_html: str) -> None:
    """Render HTML directly via st.html so Markdown never displays source code."""
    cleaned = " ".join(line.strip() for line in raw_html.splitlines() if line.strip())
    st.html(cleaned)


def init_page(page_title: str, active_nav: str = "Home") -> dict[str, int]:
    """Configure page, inject CSS, render fixed sidebar and top navigation bar."""
    st.set_page_config(
        page_title=page_title,
        page_icon="🩸",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    db.init_db()

    css_path = Path(__file__).resolve().parent / "assets" / "styles.css"
    if css_path.exists():
        css_clean = "\n".join(line.strip() for line in css_path.read_text(encoding="utf-8").splitlines() if line.strip())
        st.html(f"<style>{css_clean}</style>")

    metrics = db.get_dashboard_metrics()

    with st.sidebar:
        st.html(
            f'<div style="display:flex;align-items:center;gap:10px;padding-bottom:10px;border-bottom:1px solid rgba(212,175,55,0.28);margin-bottom:12px;">'
            f'{LOGO_SVG}'
            f'<div><div style="font-weight:800;font-size:1.05rem;color:#FFFFFF;letter-spacing:-0.01em;">BLOODLINK AI</div>'
            f'<div style="font-size:0.72rem;color:#D4AF37;">Healthcare AI Platform</div></div></div>'
        )

        if metrics["unread_alerts"] > 0:
            st.html(f"<div class='notif-pill' style='margin-bottom:10px;'>{metrics['unread_alerts']} Unread Demo Alert(s)</div>")

        auth_user = st.session_state.get("auth_user")
        if auth_user:
            st.html(
                f'<div style="background:rgba(255,255,255,0.08);border:1px solid rgba(212,175,55,0.35);border-radius:10px;padding:10px 12px;margin-bottom:10px;">'
                f'<div style="font-size:0.7rem;text-transform:uppercase;color:#D4AF37;font-weight:700;">Signed In ({auth_user["role"]})</div>'
                f'<div style="font-size:0.9rem;font-weight:700;color:#FFFFFF;">{auth_user["display_name"]}</div></div>'
            )
            if st.button("Sign Out", key="sidebar_signout", width="stretch"):
                st.session_state.pop("auth_user", None)
                st.session_state.pop("donor_id", None)
                st.rerun()
        else:
            st.caption("Demo Accounts:\n• Donor: `aarav.sharma@example.org` / `Donor@123`\n• Hospital: `deccan.pulse@example.org` / `Hospital@123`\n• NGO: `redshield.ngo@example.org` / `Ngo@123`")

        st.markdown("---")
        st.caption("Simulated Healthcare Demo Environment")

    # Top Navigation Bar
    render_html(
        f"""
        <div class="saas-navbar">
            <div class="saas-brand">
                {LOGO_SVG}
                <span>BLOODLINK AI</span>
                <span class="saas-tag">Intelligent Blood Donation Coordination</span>
            </div>
            <div style="display:flex;align-items:center;gap:14px;font-size:0.84rem;color:#52607A;">
                <span>Active Section: <strong style="color:#101A2C;">{active_nav}</strong></span>
                <span class="gold-pill">Human-Verified Network</span>
            </div>
        </div>
        """
    )

    nav_cols = st.columns(5)
    nav_targets = [
        ("app.py", "Command Center"),
        ("pages/1_Donor_Registration.py", "Donor Auth"),
        ("pages/2_Hospital_Dashboard.py", "Hospital Portal"),
        ("pages/3_NGO_Dashboard.py", "NGO & Admin"),
        ("pages/6_LIFE_AI.py", "LIFE AI Voice"),
    ]
    for idx, (target_page, target_label) in enumerate(nav_targets):
        with nav_cols[idx]:
            try:
                st.page_link(target_page, label=target_label)
            except Exception:
                st.caption(target_label)

    if st.session_state.get("flash_success"):
        st.success(st.session_state.pop("flash_success"))
    if st.session_state.get("flash_warning"):
        st.warning(st.session_state.pop("flash_warning"))

    return metrics


def render_hero(badge: str, title: str, subtitle: str, variant: str = "default", show_heartbeat: bool = False) -> None:
    cls_extra = {
        "donor": "saas-hero-donor",
        "hospital": "saas-hero-hospital",
        "ngo": "saas-hero-ngo",
    }.get(variant, "")
    hb = f"{HEARTBEAT_SVG} " if show_heartbeat else ""
    render_html(
        f"""
        <div class="saas-hero {cls_extra}">
            <div class="hero-badge">{badge}</div>
            <h1>{hb}{title}</h1>
            <p>{subtitle}</p>
        </div>
        """
    )


def render_stat_card(label: str, value: str | int, sub: str, icon_key: str) -> None:
    icon = ICONS.get(icon_key, "")
    render_html(
        f"""
        <div class="stat-card">
            <div class="stat-header">
                <span class="stat-label">{label}</span>
                {icon}
            </div>
            <div class="stat-value">{value}</div>
            <div class="stat-sub">{sub}</div>
        </div>
        """
    )


def render_empty_state(title: str, description: str, icon_key: str = "bell") -> None:
    icon = ICONS.get(icon_key, "")
    render_html(
        f"""
        <div class="empty-state">
            {icon}
            <h4>{title}</h4>
            <p style="margin:0;font-size:0.88rem;">{description}</p>
        </div>
        """
    )


def render_footer() -> None:
    render_html(
        """
        <div class="saas-footer">
            <div><strong style="color:#FFFFFF;">BLOODLINK AI</strong> — Intelligent Blood Donation Coordination Through AI.</div>
            <div>Human-Verified Alerts • Multilingual LIFE AI • Fictional Demo Environment</div>
        </div>
        """
    )
