"""AI Donor Matching Engine with Consent, Alert Preferences & Explanations."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

BLOOD_COMPATIBILITY: dict[str, tuple[str, ...]] = {
    "O-": ("O-",),
    "O+": ("O+", "O-"),
    "A-": ("A-", "O-"),
    "A+": ("A+", "A-", "O+", "O-"),
    "B-": ("B-", "O-"),
    "B+": ("B+", "B-", "O+", "O-"),
    "AB-": ("AB-", "A-", "B-", "O-"),
    "AB+": ("AB+", "AB-", "A+", "A-", "B+", "B-", "O+", "O-"),
}

URGENCY_WEIGHTS: dict[str, float] = {
    "Critical": 1.0,
    "Urgent": 0.85,
    "Routine": 0.70,
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance between two coordinates in kilometers."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return r * 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def days_since_donation(last_donation_date: str | None) -> int | None:
    if not last_donation_date:
        return None
    try:
        dt = datetime.strptime(last_donation_date[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        return max(0, (datetime.now(timezone.utc) - dt).days)
    except ValueError:
        return None


def check_eligibility(donor: dict[str, Any]) -> tuple[bool, str]:
    """Check operational availability, consent, age, and 90-day spacing."""
    if not donor.get("alert_consent", 1):
        return False, "No alert consent"
    if not donor.get("is_available"):
        return False, "Marked unavailable"
    age = int(donor.get("age", 0))
    if age < 18 or age > 65:
        return False, "Age outside 18-65"
    days = days_since_donation(donor.get("last_donation_date"))
    if days is not None and days < 90:
        return False, f"Cooldown ({90 - days}d left)"
    return True, "Eligible & Consented"


def rank_donors_for_request(
    request_row: dict[str, Any],
    donors_list: list[dict[str, Any]],
    max_distance_km: float = 150.0,
    include_ineligible: bool = False,
    preferred_channel: str | None = None,
    top_n: int = 15,
) -> list[dict[str, Any]]:
    """
    Score and rank compatible donors using:
    - Exact / compatible blood group (25%)
    - Location proximity (35%)
    - Availability, consent & recency (20%)
    - Donor history & responsiveness (10%)
    - Alert preference & urgency alignment (10%)
    """
    target_bg = request_row["blood_group"]
    compatible_groups = BLOOD_COMPATIBILITY.get(target_bg, (target_bg,))
    req_lat = float(request_row["latitude"])
    req_lon = float(request_row["longitude"])
    urgency = request_row.get("urgency", "Urgent")
    urgency_factor = URGENCY_WEIGHTS.get(urgency, 0.85)

    ranked: list[dict[str, Any]] = []

    for donor in donors_list:
        donor_bg = donor.get("blood_group", "")
        if donor_bg not in compatible_groups:
            continue

        eligible, elig_reason = check_eligibility(donor)
        if not eligible and not include_ineligible:
            continue

        dist_km = haversine_km(req_lat, req_lon, float(donor["latitude"]), float(donor["longitude"]))
        if dist_km > max_distance_km:
            continue

        proximity_ratio = max(0.0, 1.0 - (dist_km / max(max_distance_km, 1.0)))
        proximity_score = 35.0 * (proximity_ratio ** 0.75)

        is_exact = donor_bg == target_bg
        compatibility_score = 25.0 if is_exact else 18.5

        days = days_since_donation(donor.get("last_donation_date"))
        if not eligible:
            recency_score = 2.0
        elif days is None:
            recency_score = 18.0
        else:
            recency_score = min(20.0, 12.0 + (min(days, 365) - 90) / 275.0 * 8.0)

        total_donations = int(donor.get("total_donations", 0))
        reliability_score = min(10.0, 3.0 + total_donations * 1.1)

        alert_pref = donor.get("alert_preference", "In-App")
        pref_bonus = 2.0 if (not preferred_channel or preferred_channel == "Donor Preferred" or preferred_channel == alert_pref) else 0.5
        urgency_score = (8.0 * urgency_factor + pref_bonus) if eligible else 3.0

        total_score = round(
            proximity_score + compatibility_score + recency_score + reliability_score + urgency_score,
            1,
        )

        match_type = "Exact Match" if is_exact else "Compatible"
        recency_txt = "First-time donor" if days is None else f"{days}d since last donation"
        explanation = (
            f"{match_type} ({donor_bg} -> {target_bg}) • "
            f"{round(dist_km, 1)} km away • "
            f"Prefers {alert_pref} • "
            f"{recency_txt}"
        )

        ranked.append(
            {
                "donor_id": donor["id"],
                "full_name": donor["full_name"],
                "blood_group": donor_bg,
                "compatibility_type": match_type,
                "city": donor["city"],
                "phone": donor["phone"],
                "preferred_language": donor.get("preferred_language", "English"),
                "alert_preference": alert_pref,
                "alert_consent": bool(donor.get("alert_consent", 1)),
                "distance_km": round(dist_km, 2),
                "eligible": eligible,
                "eligibility_note": elig_reason,
                "total_donations": total_donations,
                "points": int(donor.get("points", 0)),
                "match_score": min(99.9, total_score),
                "match_explanation": explanation,
                "score_breakdown": {
                    "proximity": round(proximity_score, 1),
                    "compatibility": round(compatibility_score, 1),
                    "recency": round(recency_score, 1),
                    "reliability": round(reliability_score, 1),
                    "urgency_pref": round(urgency_score, 1),
                },
            }
        )

    ranked.sort(key=lambda x: (x["eligible"], x["match_score"], -x["distance_km"]), reverse=True)
    return ranked[:top_n]
