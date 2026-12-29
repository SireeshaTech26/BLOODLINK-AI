"""AI Fake Blood Request Detector & Duplicate Request Detection (Human Review Assisted)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def _parse_ts(ts_str: str | None) -> datetime | None:
    if not ts_str:
        return None
    try:
        return datetime.strptime(ts_str[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def detect_duplicate_requests(
    hospital_id: int,
    patient_code: str,
    blood_group: str,
    city: str,
    existing_requests: list[dict[str, Any]],
    window_hours: int = 24,
) -> list[dict[str, Any]]:
    """Identify potential duplicate blood requests using metadata and TF-IDF similarity."""
    if not existing_requests:
        return []

    now = datetime.now(timezone.utc)
    candidate_sig = f"{hospital_id} {patient_code.strip().upper()} {blood_group} {city.strip().lower()}"
    corpus = [candidate_sig]
    active_rows: list[dict[str, Any]] = []

    for req in existing_requests:
        if req.get("status") in ("Fulfilled", "Rejected"):
            continue
        sig = f"{req.get('hospital_id')} {str(req.get('patient_code', '')).strip().upper()} {req.get('blood_group')} {str(req.get('city', '')).strip().lower()}"
        corpus.append(sig)
        active_rows.append(req)

    if not active_rows:
        return []

    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
    matrix = vec.fit_transform(corpus)
    sims = cosine_similarity(matrix[0:1], matrix[1:]).flatten()

    duplicates: list[dict[str, Any]] = []
    for req, sim_score in zip(active_rows, sims):
        reasons: list[str] = []
        same_patient = str(req.get("patient_code", "")).strip().upper() == patient_code.strip().upper()
        same_hosp_bg = int(req.get("hospital_id", -1)) == int(hospital_id) and req.get("blood_group") == blood_group

        req_dt = _parse_ts(req.get("created_at"))
        hours_apart = ((now - req_dt).total_seconds() / 3600.0) if req_dt else 0.0

        if same_patient:
            reasons.append("Identical patient reference code")
        if same_hosp_bg and hours_apart <= window_hours:
            reasons.append(f"Same hospital & blood group ({blood_group}) within {window_hours}h")
        if sim_score >= 0.72:
            reasons.append(f"High text similarity ({round(float(sim_score) * 100, 1)}%)")

        if reasons:
            duplicates.append(
                {
                    "matched_request_id": int(req["id"]),
                    "similarity_score": round(float(sim_score) * 100, 1),
                    "reason": "; ".join(reasons),
                }
            )

    duplicates.sort(key=lambda d: d["similarity_score"], reverse=True)
    return duplicates


def analyze_request_risk(
    hospital_row: dict[str, Any],
    patient_code: str,
    blood_group: str,
    units_needed: int,
    urgency: str,
    city: str,
    existing_requests: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Evaluate suspicious indicators for a blood request.
    NOTE: Never auto-declares a request fake; always requires authorised human review.
    """
    score = 5.0
    indicators: list[str] = []

    if not hospital_row.get("verified_hospital", 1):
        score += 35.0
        indicators.append("Unverified hospital license/profile")

    if city and hospital_row.get("city") and city.strip().lower() != hospital_row["city"].strip().lower():
        score += 22.0
        indicators.append(f"Location mismatch: request city ({city}) != hospital city ({hospital_row['city']})")

    if int(units_needed) >= 8:
        score += 28.0
        indicators.append(f"Unusually high unit volume ({units_needed} units)")
    elif int(units_needed) >= 5 and urgency == "Critical":
        score += 12.0
        indicators.append("High-volume Critical request requires priority verification")

    cleaned_code = (patient_code or "").strip().upper()
    if len(cleaned_code) < 5 or cleaned_code in ("TEST", "12345", "AAAA", "XXXX"):
        score += 25.0
        indicators.append("Generic or incomplete patient requisition code")

    # Check repeated requests from same hospital in recent history
    hosp_recent = [
        r for r in existing_requests
        if int(r.get("hospital_id", -1)) == int(hospital_row["id"])
        and r.get("status") not in ("Fulfilled", "Rejected")
    ]
    if len(hosp_recent) >= 3:
        score += 15.0
        indicators.append(f"Repeated active requests from {hospital_row['name']} ({len(hosp_recent)} open)")

    duplicates = detect_duplicate_requests(
        hospital_id=int(hospital_row["id"]),
        patient_code=patient_code,
        blood_group=blood_group,
        city=city,
        existing_requests=existing_requests,
    )
    if duplicates:
        score += 30.0
        indicators.append(f"Possible duplicate of Request #{duplicates[0]['matched_request_id']}")

    risk_score = min(98.0, round(score, 1))
    if risk_score >= 60:
        risk_level = "High"
    elif risk_score >= 30:
        risk_level = "Moderate"
    else:
        risk_level = "Low"

    return {
        "risk_score": risk_score,
        "risk_level": risk_level,
        "indicators": indicators,
        "possible_duplicates": duplicates,
        "recommendation": "Requires authorised NGO human verification before any donor alerts are issued.",
    }
