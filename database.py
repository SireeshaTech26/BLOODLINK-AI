"""Database layer, role-based auth, validation, audit trail, and fictional demo seeding for BloodLink AI."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "database" / "bloodlink.db"
DB_PATH = Path(os.getenv("BLOODLINK_DB_PATH", str(DEFAULT_DB_PATH)))
if not DB_PATH.is_absolute():
    DB_PATH = BASE_DIR / DB_PATH

VALID_BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")
SUPPORTED_LANGUAGES = ("English", "Hindi", "Tamil", "Telugu", "Kannada")
URGENCY_LEVELS = ("Critical", "Urgent", "Routine")
ALERT_PREFERENCES = ("In-App", "WhatsApp", "SMS", "Voice")

# City -> (district, state, lat, lon)
CITY_METADATA: dict[str, tuple[str, str, float, float]] = {
    "Hyderabad": ("Hyderabad", "Telangana", 17.3850, 78.4867),
    "Bengaluru": ("Bengaluru Urban", "Karnataka", 12.9716, 77.5946),
    "Chennai": ("Chennai", "Tamil Nadu", 13.0827, 80.2707),
    "Mumbai": ("Mumbai Suburban", "Maharashtra", 19.0760, 72.8777),
    "Delhi": ("New Delhi", "Delhi", 28.6139, 77.2090),
    "Pune": ("Pune", "Maharashtra", 18.5204, 73.8567),
    "Kolkata": ("Kolkata", "West Bengal", 22.5726, 88.3639),
    "Visakhapatnam": ("Visakhapatnam", "Andhra Pradesh", 17.6868, 83.2185),
    "Mysuru": ("Mysuru", "Karnataka", 12.2958, 76.6394),
    "Coimbatore": ("Coimbatore", "Tamil Nadu", 11.0168, 76.9558),
}

CITY_COORDINATES: dict[str, tuple[float, float]] = {
    k: (v[2], v[3]) for k, v in CITY_METADATA.items()
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        260_000,
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored salt$hash string."""
    if not stored_hash or "$" not in stored_hash:
        return False
    salt, expected_digest = stored_hash.split("$", 1)
    actual_digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        260_000,
    ).hex()
    return hmac.compare_digest(actual_digest, expected_digest)


def validate_email(email: str) -> tuple[bool, str]:
    pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
    cleaned = (email or "").strip()
    if not re.match(pattern, cleaned):
        return False, "Please enter a valid email address."
    return True, ""


def validate_phone(phone: str) -> tuple[bool, str]:
    cleaned = re.sub(r"[\s\-()]", "", (phone or "").strip())
    if not re.match(r"^\+?[0-9]{10,15}$", cleaned):
        return False, "Mobile number must be 10 to 15 digits (optional + prefix)."
    return True, ""


def validate_blood_group(blood_group: str) -> tuple[bool, str]:
    if blood_group not in VALID_BLOOD_GROUPS:
        return False, f"Blood group must be one of {', '.join(VALID_BLOOD_GROUPS)}."
    return True, ""


def validate_password(password: str) -> tuple[bool, str]:
    if len(password or "") < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"[0-9]", password):
        return False, "Password must contain at least one letter and one digit."
    return True, ""


def validate_age(age: int) -> tuple[bool, str]:
    if not isinstance(age, int) or age < 18 or age > 65:
        return False, "Donor age eligibility requires 18 to 65 years."
    return True, ""


def compute_badge_tier(points: int) -> str:
    if points >= 1000:
        return "Crimson Legend"
    if points >= 500:
        return "Platinum Lifesaver"
    if points >= 250:
        return "Gold Guardian"
    if points >= 100:
        return "Silver Responder"
    return "Bronze Donor"


@contextmanager
def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _needs_schema_upgrade(cur: sqlite3.Cursor) -> bool:
    tables = {
        r[0]
        for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    required = {
        "users", "donors", "hospitals", "ngos", "blood_requests",
        "verification_records", "duplicate_request_flags", "notifications",
        "donor_responses", "donation_history", "appreciation_certificates",
        "offline_sync_queue", "ai_chat_logs",
    }
    if not required.issubset(tables):
        return True
    donor_cols = {r[1] for r in cur.execute("PRAGMA table_info(donors)").fetchall()}
    return "alert_consent" not in donor_cols


def init_db() -> None:
    """Create full relational schema and seed fictional demo records."""
    with get_connection() as conn:
        cur = conn.cursor()
        existing_tables = {
            r[0]
            for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if existing_tables and _needs_schema_upgrade(cur):
            cur.execute("PRAGMA foreign_keys = OFF;")
            for tbl in existing_tables:
                if tbl != "sqlite_sequence":
                    cur.execute(f"DROP TABLE IF EXISTS {tbl}")
            cur.execute("PRAGMA foreign_keys = ON;")

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('donor', 'hospital', 'ngo', 'admin')),
                display_name TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS donors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                phone TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                blood_group TEXT NOT NULL,
                age INTEGER NOT NULL,
                gender TEXT NOT NULL,
                city TEXT NOT NULL,
                district TEXT NOT NULL,
                state TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                is_available INTEGER NOT NULL DEFAULT 1,
                alert_consent INTEGER NOT NULL DEFAULT 1,
                alert_preference TEXT NOT NULL DEFAULT 'In-App',
                last_donation_date TEXT,
                total_donations INTEGER NOT NULL DEFAULT 0,
                points INTEGER NOT NULL DEFAULT 50,
                badge_tier TEXT NOT NULL DEFAULT 'Bronze Donor',
                preferred_language TEXT NOT NULL DEFAULT 'English',
                verified_donor INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS hospitals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                name TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                city TEXT NOT NULL,
                district TEXT NOT NULL,
                state TEXT NOT NULL,
                address TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                contact_person TEXT NOT NULL,
                phone TEXT NOT NULL,
                license_number TEXT NOT NULL,
                verified_hospital INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ngos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                name TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                registration_number TEXT NOT NULL,
                city TEXT NOT NULL,
                state TEXT NOT NULL,
                contact_officer TEXT NOT NULL,
                phone TEXT NOT NULL,
                admin_verified INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS blood_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hospital_id INTEGER NOT NULL,
                hospital_name TEXT NOT NULL,
                patient_code TEXT NOT NULL,
                blood_group TEXT NOT NULL,
                units_needed INTEGER NOT NULL,
                urgency TEXT NOT NULL,
                city TEXT NOT NULL,
                district TEXT NOT NULL,
                state TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending NGO Verification',
                ai_risk_score REAL NOT NULL DEFAULT 0.0,
                ai_indicators TEXT NOT NULL DEFAULT '[]',
                is_duplicate_flagged INTEGER NOT NULL DEFAULT 0,
                ngo_verified_by TEXT,
                ngo_notes TEXT,
                verified_at TEXT,
                client_draft_id TEXT UNIQUE,
                created_at TEXT NOT NULL,
                FOREIGN KEY (hospital_id) REFERENCES hospitals(id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS verification_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id INTEGER NOT NULL,
                ngo_id INTEGER,
                ngo_officer TEXT NOT NULL,
                organization TEXT NOT NULL,
                decision TEXT NOT NULL,
                verification_checklist TEXT NOT NULL,
                notes TEXT,
                previous_status TEXT,
                new_status TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (request_id) REFERENCES blood_requests(id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS duplicate_request_flags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id INTEGER NOT NULL,
                matched_request_id INTEGER NOT NULL,
                similarity_score REAL NOT NULL,
                reason TEXT NOT NULL,
                resolution TEXT NOT NULL DEFAULT 'Pending Review',
                reviewed_by TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (request_id) REFERENCES blood_requests(id),
                FOREIGN KEY (matched_request_id) REFERENCES blood_requests(id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id INTEGER NOT NULL,
                donor_id INTEGER NOT NULL,
                donor_name TEXT NOT NULL,
                donor_phone TEXT NOT NULL,
                channel TEXT NOT NULL,
                match_score REAL NOT NULL,
                match_explanation TEXT NOT NULL,
                distance_km REAL NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'Sent',
                human_verified_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                responded_at TEXT,
                UNIQUE(request_id, donor_id),
                FOREIGN KEY (request_id) REFERENCES blood_requests(id),
                FOREIGN KEY (donor_id) REFERENCES donors(id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS donor_responses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                notification_id INTEGER NOT NULL,
                request_id INTEGER NOT NULL,
                donor_id INTEGER NOT NULL,
                response TEXT NOT NULL CHECK(response IN ('Accepted', 'Declined')),
                notes TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (notification_id) REFERENCES notifications(id),
                FOREIGN KEY (request_id) REFERENCES blood_requests(id),
                FOREIGN KEY (donor_id) REFERENCES donors(id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS donation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                donor_id INTEGER NOT NULL,
                hospital_id INTEGER,
                hospital_name TEXT NOT NULL,
                request_id INTEGER,
                units_donated INTEGER NOT NULL DEFAULT 1,
                donation_date TEXT NOT NULL,
                is_demo INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                FOREIGN KEY (donor_id) REFERENCES donors(id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS appreciation_certificates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                donor_id INTEGER NOT NULL,
                donor_name TEXT NOT NULL,
                recognition_title TEXT NOT NULL,
                hospital_name TEXT NOT NULL,
                units_donated INTEGER NOT NULL DEFAULT 1,
                points_awarded INTEGER NOT NULL,
                certificate_code TEXT NOT NULL UNIQUE,
                issue_date TEXT NOT NULL,
                is_demo INTEGER NOT NULL DEFAULT 1,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (donor_id) REFERENCES donors(id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS offline_sync_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_draft_id TEXT NOT NULL UNIQUE,
                entity_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                sync_status TEXT NOT NULL DEFAULT 'Pending Sync',
                retry_count INTEGER NOT NULL DEFAULT 0,
                last_error TEXT,
                created_at TEXT NOT NULL,
                synced_at TEXT
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_chat_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                language TEXT NOT NULL,
                user_query TEXT NOT NULL,
                assistant_response TEXT NOT NULL,
                intent TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        if cur.execute("SELECT COUNT(*) FROM donors").fetchone()[0] == 0:
            _seed_demo_data(cur)


def _seed_demo_data(cur: sqlite3.Cursor) -> None:
    """Populate realistic fictional demonstration records."""
    now = datetime.now(timezone.utc)
    now_str = utc_now_iso()
    donor_pw = hash_password("Donor@123")
    hosp_pw = hash_password("Hospital@123")
    ngo_pw = hash_password("Ngo@123")
    admin_pw = hash_password("Admin@123")

    def days_ago(n: int) -> str:
        return (now - timedelta(days=n)).strftime("%Y-%m-%d")

    # Seed Admin user
    cur.execute(
        "INSERT INTO users (email, password_hash, role, display_name, created_at) VALUES (?, ?, 'admin', ?, ?)",
        ("admin@bloodlink.example.org", admin_pw, "BloodLink Coordinator", now_str),
    )

    fictional_donors = [
        ("Aarav Sharma", "aarav.sharma@example.org", "+919810000101", "O-", 28, "Male", "Hyderabad", "In-App", 1, days_ago(135), 6, 720, "English"),
        ("Divya Reddy", "divya.reddy@example.org", "+919810000102", "O+", 26, "Female", "Hyderabad", "WhatsApp", 1, days_ago(110), 4, 480, "Telugu"),
        ("Karthik Nair", "karthik.nair@example.org", "+919810000103", "A+", 31, "Male", "Bengaluru", "In-App", 1, days_ago(150), 8, 1050, "Kannada"),
        ("Meenakshi Sundaram", "meenakshi.s@example.org", "+919810000104", "B+", 29, "Female", "Chennai", "SMS", 1, days_ago(102), 3, 360, "Tamil"),
        ("Rohan Deshmukh", "rohan.d@example.org", "+919810000105", "AB+", 34, "Male", "Mumbai", "In-App", 1, days_ago(200), 5, 610, "Hindi"),
        ("Ananya Iyer", "ananya.iyer@example.org", "+919810000106", "A-", 24, "Female", "Hyderabad", "Voice", 1, days_ago(95), 2, 260, "English"),
        ("Vikram Rathore", "vikram.r@example.org", "+919810000107", "B-", 37, "Male", "Delhi", "SMS", 1, days_ago(180), 7, 890, "Hindi"),
        ("Sneha Kulkarni", "sneha.k@example.org", "+919810000108", "O-", 27, "Female", "Bengaluru", "WhatsApp", 1, days_ago(120), 4, 510, "Kannada"),
        ("Pranav Varma", "pranav.v@example.org", "+919810000109", "AB-", 32, "Male", "Hyderabad", "In-App", 0, days_ago(30), 3, 340, "Telugu"),
        ("Lakshmi Narayanan", "lakshmi.n@example.org", "+919810000110", "O+", 30, "Female", "Chennai", "In-App", 1, days_ago(160), 5, 590, "Tamil"),
    ]

    for name, email, phone, bg, age, gender, city, pref_ch, avail, last_don, tot, pts, lang in fictional_donors:
        dist, state, lat, lon = CITY_METADATA[city]
        cur.execute(
            "INSERT INTO users (email, password_hash, role, display_name, created_at) VALUES (?, ?, 'donor', ?, ?)",
            (email, donor_pw, name, now_str),
        )
        uid = cur.lastrowid
        cur.execute(
            """
            INSERT INTO donors (
                user_id, full_name, email, phone, password_hash, blood_group, age, gender,
                city, district, state, latitude, longitude, is_available, alert_consent,
                alert_preference, last_donation_date, total_donations, points, badge_tier,
                preferred_language, verified_donor, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                uid, name, email, phone, donor_pw, bg, age, gender,
                city, dist, state, lat + 0.01, lon - 0.01, avail, pref_ch,
                last_don, tot, pts, compute_badge_tier(pts), lang, now_str,
            ),
        )

    fictional_hospitals = [
        ("Deccan Pulse General Hospital", "deccan.pulse@example.org", "Hyderabad", "Banjara Hills Road No. 12", "Dr. Kavita Menon", "+914023301100", "TS-MED-2026-014", 1),
        ("Namma Care Medical Center", "namma.care@example.org", "Bengaluru", "Indiranagar 100ft Road", "Dr. Rajesh Hegde", "+918025204400", "KA-MED-2026-089", 1),
        ("Marina Lifeline Institute", "marina.lifeline@example.org", "Chennai", "Adyar Sardar Patel Rd", "Dr. Selvamani R.", "+914424407700", "TN-MED-2026-052", 1),
        ("Sahyadri Apex Hospital", "sahyadri.apex@example.org", "Mumbai", "Bandra West", "Dr. Farhan Qureshi", "+912226409900", "MH-MED-2026-103", 1),
    ]

    for name, email, city, addr, contact, phone, lic, ver in fictional_hospitals:
        dist, state, lat, lon = CITY_METADATA[city]
        cur.execute(
            "INSERT INTO users (email, password_hash, role, display_name, created_at) VALUES (?, ?, 'hospital', ?, ?)",
            (email, hosp_pw, name, now_str),
        )
        uid = cur.lastrowid
        cur.execute(
            """
            INSERT INTO hospitals (
                user_id, name, email, city, district, state, address, latitude, longitude,
                contact_person, phone, license_number, verified_hospital, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (uid, name, email, city, dist, state, addr, lat, lon, contact, phone, lic, ver, now_str),
        )

    fictional_ngos = [
        ("RedShield Blood Foundation", "redshield.ngo@example.org", "NGO-TS-2024-112", "Hyderabad", "Telangana", "Nadia Begum", "+919849001122", 1),
        ("HopeDrop Care Trust", "hopedrop.ngo@example.org", "NGO-KA-2024-308", "Bengaluru", "Karnataka", "Suresh Babu", "+919845003344", 1),
        ("LifeBridge Relief Society", "lifebridge.ngo@example.org", "NGO-MH-2025-044", "Mumbai", "Maharashtra", "Priya Nair", "+919820005566", 0),
    ]

    for name, email, reg_no, city, state, officer, phone, adm_ver in fictional_ngos:
        cur.execute(
            "INSERT INTO users (email, password_hash, role, display_name, created_at) VALUES (?, ?, 'ngo', ?, ?)",
            (email, ngo_pw, name, now_str),
        )
        uid = cur.lastrowid
        cur.execute(
            """
            INSERT INTO ngos (
                user_id, name, email, registration_number, city, state, contact_officer,
                phone, admin_verified, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (uid, name, email, reg_no, city, state, officer, phone, adm_ver, now_str),
        )

    fictional_requests = [
        (1, "Deccan Pulse General Hospital", "PAT-HYD-901", "O-", 2, "Critical", "Hyderabad", "Verified - Ready for Alerts", 12.0, '[]', 0, "Nadia Begum (RedShield Blood Foundation)", "Verified emergency trauma requisition #TS-901.", now_str),
        (1, "Deccan Pulse General Hospital", "PAT-HYD-902", "A+", 1, "Urgent", "Hyderabad", "Pending NGO Verification", 18.0, '[]', 0, None, None, None),
        (2, "Namma Care Medical Center", "PAT-BLR-412", "O-", 2, "Critical", "Bengaluru", "Alerts Dispatched", 10.0, '[]', 0, "Suresh Babu (HopeDrop Care Trust)", "Confirmed ICU surgical need; donor alerts authorized.", now_str),
        (3, "Marina Lifeline Institute", "PAT-CHN-204", "B+", 12, "Critical", "Chennai", "Pending NGO Verification", 74.0, '["Unusually high unit volume (12 units)", "Requires human verification"]', 0, None, None, None),
        (4, "Sahyadri Apex Hospital", "PAT-MUM-778", "AB+", 1, "Routine", "Mumbai", "Fulfilled", 8.0, '[]', 0, "Priya Nair (LifeBridge Relief Society)", "Cross-matched and fulfilled by local donor.", now_str),
    ]

    for h_id, h_name, p_code, bg, units, urg, city, status, risk, ind, dup_flag, ver_by, notes, ver_at in fictional_requests:
        dist, state, lat, lon = CITY_METADATA[city]
        cur.execute(
            """
            INSERT INTO blood_requests (
                hospital_id, hospital_name, patient_code, blood_group, units_needed,
                urgency, city, district, state, latitude, longitude, status,
                ai_risk_score, ai_indicators, is_duplicate_flagged,
                ngo_verified_by, ngo_notes, verified_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (h_id, h_name, p_code, bg, units, urg, city, dist, state, lat, lon, status, risk, ind, dup_flag, ver_by, notes, ver_at, now_str),
        )

    cur.execute(
        """
        INSERT INTO verification_records (request_id, ngo_id, ngo_officer, organization, decision, verification_checklist, notes, previous_status, new_status, created_at)
        VALUES (1, 1, 'Nadia Begum', 'RedShield Blood Foundation', 'Approved', ?, 'Verified emergency trauma requisition #TS-901.', 'Pending NGO Verification', 'Verified - Ready for Alerts', ?)
        """,
        (json.dumps({"hospital_license_valid": True, "patient_requisition_confirmed": True, "no_duplicate_request": True}), now_str),
    )
    cur.execute(
        """
        INSERT INTO verification_records (request_id, ngo_id, ngo_officer, organization, decision, verification_checklist, notes, previous_status, new_status, created_at)
        VALUES (3, 2, 'Suresh Babu', 'HopeDrop Care Trust', 'Approved', ?, 'Confirmed ICU surgical need; donor alerts authorized.', 'Pending NGO Verification', 'Alerts Dispatched', ?)
        """,
        (json.dumps({"hospital_license_valid": True, "patient_requisition_confirmed": True, "no_duplicate_request": True}), now_str),
    )

    cur.execute(
        """
        INSERT INTO notifications (
            request_id, donor_id, donor_name, donor_phone, channel,
            match_score, match_explanation, distance_km, message, is_read, status, human_verified_by, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'Sent', ?, ?)
        """,
        (
            3, 8, "Sneha Kulkarni", "+919810000108", "WhatsApp",
            95.2, "Exact O- match • 1.5 km away • Opted-in & eligible (120d cooldown passed)", 1.5,
            "[BloodLink AI DEMO] CRITICAL O- request at Namma Care Medical Center, Bengaluru (1.5 km away). Reply ACCEPT to confirm.",
            "Suresh Babu (HopeDrop Care Trust)", now_str,
        ),
    )

    cur.execute(
        """
        INSERT INTO notifications (
            request_id, donor_id, donor_name, donor_phone, channel,
            match_score, match_explanation, distance_km, message, is_read, status, human_verified_by, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'Sent', ?, ?)
        """,
        (
            1, 1, "Aarav Sharma", "+919810000101", "In-App",
            96.8, "Exact O- match • 1.4 km away • Opted-in & eligible (135d cooldown passed)", 1.4,
            "[BloodLink AI DEMO] CRITICAL O- request at Deccan Pulse General Hospital, Hyderabad (1.4 km away). Reply ACCEPT to confirm.",
            "Nadia Begum (RedShield Blood Foundation)", now_str,
        ),
    )

    demo_donations = [
        (3, 2, "Namma Care Medical Center", None, 1, days_ago(150)),
        (1, 1, "Deccan Pulse General Hospital", None, 1, days_ago(135)),
        (5, 4, "Sahyadri Apex Hospital", 5, 1, days_ago(200)),
    ]
    for d_id, h_id, h_name, req_id, units, d_date in demo_donations:
        cur.execute(
            """
            INSERT INTO donation_history (donor_id, hospital_id, hospital_name, request_id, units_donated, donation_date, is_demo, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (d_id, h_id, h_name, req_id, units, d_date, now_str),
        )

    appreciations = [
        (3, "Karthik Nair", "Platinum Lifesaver", "Namma Care Medical Center", 1, 150, "BL-DEMO-2026-8801", days_ago(150), "Thank you for your life-saving demo blood donation!"),
        (1, "Aarav Sharma", "Platinum Lifesaver", "Deccan Pulse General Hospital", 1, 150, "BL-DEMO-2026-8802", days_ago(135), "Your O- universal donor gift supported an emergency trauma case."),
        (5, "Rohan Deshmukh", "Platinum Lifesaver", "Sahyadri Apex Hospital", 1, 120, "BL-DEMO-2026-8803", days_ago(200), "Grateful for your timely AB+ donation at Sahyadri Apex Hospital."),
    ]
    for d_id, d_name, title, h_name, units, pts, code, i_date, msg in appreciations:
        cur.execute(
            """
            INSERT INTO appreciation_certificates (
                donor_id, donor_name, recognition_title, hospital_name, units_donated,
                points_awarded, certificate_code, issue_date, is_demo, message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (d_id, d_name, title, h_name, units, pts, code, i_date, msg, now_str),
        )


# ---------------------------------------------------------------------------
# Unified Authentication & Role Helpers
# ---------------------------------------------------------------------------

def authenticate_user(email: str, password: str, expected_role: str | None = None) -> dict[str, Any] | None:
    with get_connection() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE LOWER(email) = LOWER(?)",
            ((email or "").strip(),),
        ).fetchone()
        if not user or not verify_password(password, user["password_hash"]):
            return None
        if expected_role and user["role"] != expected_role:
            return None
        result = dict(user)
        if user["role"] == "donor":
            d = conn.execute("SELECT * FROM donors WHERE user_id = ?", (user["id"],)).fetchone()
            if d:
                result["profile"] = dict(d)
        elif user["role"] == "hospital":
            h = conn.execute("SELECT * FROM hospitals WHERE user_id = ?", (user["id"],)).fetchone()
            if h:
                result["profile"] = dict(h)
        elif user["role"] == "ngo":
            n = conn.execute("SELECT * FROM ngos WHERE user_id = ?", (user["id"],)).fetchone()
            if n:
                result["profile"] = dict(n)
        return result


# ---------------------------------------------------------------------------
# Donor Operations
# ---------------------------------------------------------------------------

def register_donor(
    full_name: str,
    email: str,
    phone: str,
    password: str,
    blood_group: str,
    age: int,
    gender: str,
    city: str,
    preferred_language: str = "English",
    last_donation_date: str | None = None,
    is_available: bool = True,
    alert_consent: bool = True,
    alert_preference: str = "In-App",
) -> tuple[bool, str, int | None]:
    full_name = (full_name or "").strip()
    if len(full_name) < 2:
        return False, "Full name must be at least 2 characters.", None

    for ok, err in (
        validate_email(email),
        validate_phone(phone),
        validate_password(password),
        validate_blood_group(blood_group),
        validate_age(int(age)),
    ):
        if not ok:
            return False, err, None

    if city not in CITY_METADATA:
        return False, "Please select a supported city.", None

    dist, state, lat, lon = CITY_METADATA[city]
    pw_hash = hash_password(password)
    now_str = utc_now_iso()
    clean_email = email.strip().lower()

    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO users (email, password_hash, role, display_name, created_at) VALUES (?, ?, 'donor', ?, ?)",
                (clean_email, pw_hash, full_name, now_str),
            )
            uid = cur.lastrowid
            cur.execute(
                """
                INSERT INTO donors (
                    user_id, full_name, email, phone, password_hash, blood_group, age, gender,
                    city, district, state, latitude, longitude, is_available, alert_consent,
                    alert_preference, last_donation_date, total_donations, points, badge_tier,
                    preferred_language, verified_donor, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 50, 'Bronze Donor', ?, 1, ?)
                """,
                (
                    uid, full_name, clean_email, phone.strip(), pw_hash, blood_group, int(age), gender,
                    city, dist, state, lat, lon, 1 if is_available else 0, 1 if alert_consent else 0,
                    alert_preference if alert_preference in ALERT_PREFERENCES else "In-App",
                    last_donation_date or None,
                    preferred_language if preferred_language in SUPPORTED_LANGUAGES else "English",
                    now_str,
                ),
            )
            return True, "Donor account created successfully!", cur.lastrowid
    except sqlite3.IntegrityError:
        return False, "An account with this email already exists.", None


def authenticate_donor(email: str, password: str) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM donors WHERE LOWER(email) = LOWER(?)",
            ((email or "").strip(),),
        ).fetchone()
    if row and verify_password(password, row["password_hash"]):
        return dict(row)
    return None


def get_donor_by_id(donor_id: int) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM donors WHERE id = ?", (donor_id,)).fetchone()
    return dict(row) if row else None


def get_all_donors(available_only: bool = False) -> list[dict[str, Any]]:
    query = "SELECT * FROM donors"
    if available_only:
        query += " WHERE is_available = 1"
    query += " ORDER BY points DESC, id ASC"
    with get_connection() as conn:
        rows = conn.execute(query).fetchall()
    return [dict(r) for r in rows]


def update_donor_profile(
    donor_id: int,
    phone: str,
    city: str,
    is_available: bool,
    alert_consent: bool,
    alert_preference: str,
    preferred_language: str,
) -> tuple[bool, str]:
    ok, err = validate_phone(phone)
    if not ok:
        return False, err
    if city not in CITY_METADATA:
        return False, "Unsupported city."
    dist, state, lat, lon = CITY_METADATA[city]
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE donors
            SET phone = ?, city = ?, district = ?, state = ?, latitude = ?, longitude = ?,
                is_available = ?, alert_consent = ?, alert_preference = ?, preferred_language = ?
            WHERE id = ?
            """,
            (
                phone.strip(), city, dist, state, lat, lon,
                1 if is_available else 0, 1 if alert_consent else 0,
                alert_preference if alert_preference in ALERT_PREFERENCES else "In-App",
                preferred_language if preferred_language in SUPPORTED_LANGUAGES else "English",
                donor_id,
            ),
        )
    return True, "Donor profile updated successfully."


# ---------------------------------------------------------------------------
# Hospital & NGO Operations
# ---------------------------------------------------------------------------

def get_all_hospitals() -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM hospitals ORDER BY name ASC").fetchall()
    return [dict(r) for r in rows]


def register_ngo(
    name: str,
    email: str,
    password: str,
    registration_number: str,
    city: str,
    contact_officer: str,
    phone: str,
) -> tuple[bool, str, int | None]:
    for ok, err in (validate_email(email), validate_password(password), validate_phone(phone)):
        if not ok:
            return False, err, None
    if len((name or "").strip()) < 3 or len((registration_number or "").strip()) < 4:
        return False, "NGO name and registration number are required.", None
    if city not in CITY_METADATA:
        return False, "Please select a supported city.", None
    _, state, _, _ = CITY_METADATA[city]
    pw_hash = hash_password(password)
    now_str = utc_now_iso()
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO users (email, password_hash, role, display_name, created_at) VALUES (?, ?, 'ngo', ?, ?)",
                (email.strip().lower(), pw_hash, name.strip(), now_str),
            )
            uid = cur.lastrowid
            cur.execute(
                """
                INSERT INTO ngos (user_id, name, email, registration_number, city, state, contact_officer, phone, admin_verified, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (uid, name.strip(), email.strip().lower(), registration_number.strip(), city, state, contact_officer.strip(), phone.strip(), now_str),
            )
            return True, "NGO registered! Pending admin verification before approving requests.", cur.lastrowid
    except sqlite3.IntegrityError:
        return False, "An NGO with this name or email already exists.", None


def get_all_ngos() -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM ngos ORDER BY admin_verified DESC, name ASC").fetchall()
    return [dict(r) for r in rows]


def set_ngo_admin_verification(ngo_id: int, verified: bool) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE ngos SET admin_verified = ? WHERE id = ?", (1 if verified else 0, ngo_id))


# ---------------------------------------------------------------------------
# Blood Requests, AI Risk & Duplicate Flags
# ---------------------------------------------------------------------------

def create_blood_request(
    hospital_id: int,
    patient_code: str,
    blood_group: str,
    units_needed: int,
    urgency: str,
    city_override: str | None = None,
    ai_risk_score: float = 0.0,
    ai_indicators: list[str] | None = None,
    duplicates: list[dict[str, Any]] | None = None,
    client_draft_id: str | None = None,
) -> tuple[bool, str, int | None]:
    ok, err = validate_blood_group(blood_group)
    if not ok:
        return False, err, None
    if urgency not in URGENCY_LEVELS:
        return False, "Invalid urgency level.", None
    if int(units_needed) < 1 or int(units_needed) > 20:
        return False, "Units needed must be between 1 and 20.", None
    patient_code = (patient_code or "").strip()
    if len(patient_code) < 3:
        return False, "Patient reference code must be at least 3 characters.", None

    with get_connection() as conn:
        if client_draft_id:
            existing = conn.execute(
                "SELECT id FROM blood_requests WHERE client_draft_id = ?", (client_draft_id,)
            ).fetchone()
            if existing:
                return True, f"Already synced as Request #{existing['id']} (duplicate prevented).", existing["id"]

        hosp = conn.execute("SELECT * FROM hospitals WHERE id = ?", (hospital_id,)).fetchone()
        if not hosp:
            return False, "Selected hospital not found.", None

        city = city_override if city_override in CITY_METADATA else hosp["city"]
        dist, state, lat, lon = CITY_METADATA[city]
        now_str = utc_now_iso()
        dup_flag = 1 if duplicates else 0

        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO blood_requests (
                hospital_id, hospital_name, patient_code, blood_group, units_needed,
                urgency, city, district, state, latitude, longitude, status,
                ai_risk_score, ai_indicators, is_duplicate_flagged, client_draft_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending NGO Verification', ?, ?, ?, ?, ?)
            """,
            (
                hosp["id"], hosp["name"], patient_code, blood_group, int(units_needed),
                urgency, city, dist, state, lat, lon,
                round(float(ai_risk_score), 1), json.dumps(ai_indicators or []), dup_flag,
                client_draft_id, now_str,
            ),
        )
        req_id = cur.lastrowid

        for dup in (duplicates or []):
            cur.execute(
                """
                INSERT INTO duplicate_request_flags (request_id, matched_request_id, similarity_score, reason, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (req_id, int(dup["matched_request_id"]), float(dup["similarity_score"]), dup["reason"], now_str),
            )

        return True, "Blood request submitted. Awaiting human NGO verification before alerts.", req_id


def get_blood_requests(status: str | None = None, hospital_id: int | None = None) -> list[dict[str, Any]]:
    query = "SELECT * FROM blood_requests"
    clauses, params = [], []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if hospital_id is not None:
        clauses.append("hospital_id = ?")
        params.append(hospital_id)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY id DESC"
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_duplicate_flags(request_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection() as conn:
        if request_id is not None:
            rows = conn.execute(
                "SELECT * FROM duplicate_request_flags WHERE request_id = ? ORDER BY id DESC", (request_id,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM duplicate_request_flags ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def submit_ngo_verification(
    request_id: int,
    ngo_officer: str,
    organization: str,
    decision: str,
    checklist: dict[str, bool],
    notes: str = "",
    ngo_id: int | None = None,
) -> tuple[bool, str]:
    ngo_officer = (ngo_officer or "").strip()
    organization = (organization or "").strip()
    if len(ngo_officer) < 2 or len(organization) < 2:
        return False, "NGO Officer name and Organization are required."
    if decision not in ("Approved", "Rejected", "Flagged"):
        return False, "Invalid verification decision."
    if decision == "Approved" and not all(checklist.values()):
        return False, "All human verification checklist items must be confirmed before approving."

    new_status = {
        "Approved": "Verified - Ready for Alerts",
        "Rejected": "Rejected",
        "Flagged": "Pending NGO Verification",
    }[decision]
    verifier_label = f"{ngo_officer} ({organization})"
    now_str = utc_now_iso()

    with get_connection() as conn:
        req = conn.execute("SELECT * FROM blood_requests WHERE id = ?", (request_id,)).fetchone()
        if not req:
            return False, "Blood request not found."
        prev_status = req["status"]
        conn.execute(
            """
            INSERT INTO verification_records (
                request_id, ngo_id, ngo_officer, organization, decision,
                verification_checklist, notes, previous_status, new_status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (request_id, ngo_id, ngo_officer, organization, decision, json.dumps(checklist), notes.strip(), prev_status, new_status, now_str),
        )
        conn.execute(
            """
            UPDATE blood_requests
            SET status = ?, ngo_verified_by = ?, ngo_notes = ?, verified_at = ?
            WHERE id = ?
            """,
            (new_status, verifier_label, notes.strip(), now_str, request_id),
        )
        conn.execute(
            "UPDATE duplicate_request_flags SET resolution = ?, reviewed_by = ? WHERE request_id = ?",
            (f"Human {decision}", verifier_label, request_id),
        )
    return True, f"Request #{request_id} marked '{new_status}' by {verifier_label}."


def get_verification_records(request_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection() as conn:
        if request_id is not None:
            rows = conn.execute(
                "SELECT * FROM verification_records WHERE request_id = ? ORDER BY id DESC", (request_id,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM verification_records ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Notifications & Donor Responses
# ---------------------------------------------------------------------------

def create_notification(
    request_id: int,
    donor_id: int,
    donor_name: str,
    donor_phone: str,
    channel: str,
    match_score: float,
    match_explanation: str,
    distance_km: float,
    message: str,
    human_verified_by: str,
) -> tuple[bool, int | None]:
    """Insert notification with duplicate alert prevention (UNIQUE(request_id, donor_id))."""
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO notifications (
                    request_id, donor_id, donor_name, donor_phone, channel,
                    match_score, match_explanation, distance_km, message,
                    is_read, status, human_verified_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'Sent', ?, ?)
                """,
                (
                    request_id, donor_id, donor_name, donor_phone, channel,
                    round(float(match_score), 1), match_explanation, round(float(distance_km), 2),
                    message, human_verified_by, utc_now_iso(),
                ),
            )
            conn.execute(
                "UPDATE blood_requests SET status = 'Alerts Dispatched' WHERE id = ? AND status = 'Verified - Ready for Alerts'",
                (request_id,),
            )
            return True, cur.lastrowid
    except sqlite3.IntegrityError:
        return False, None


def get_notifications(request_id: int | None = None, donor_id: int | None = None, unread_only: bool = False) -> list[dict[str, Any]]:
    query = "SELECT * FROM notifications"
    clauses, params = [], []
    if request_id is not None:
        clauses.append("request_id = ?")
        params.append(request_id)
    if donor_id is not None:
        clauses.append("donor_id = ?")
        params.append(donor_id)
    if unread_only:
        clauses.append("is_read = 0")
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY id DESC"
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def mark_notification_read(notification_id: int) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,))


def mark_all_notifications_read(donor_id: int) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE donor_id = ?", (donor_id,))


def respond_to_notification(notification_id: int, response_status: str, notes: str = "") -> tuple[bool, str]:
    if response_status not in ("Accepted", "Declined"):
        return False, "Invalid response."
    now_str = utc_now_iso()
    with get_connection() as conn:
        notif = conn.execute("SELECT * FROM notifications WHERE id = ?", (notification_id,)).fetchone()
        if not notif:
            return False, "Notification not found."
        conn.execute(
            "UPDATE notifications SET status = ?, is_read = 1, responded_at = ? WHERE id = ?",
            (response_status, now_str, notification_id),
        )
        conn.execute(
            """
            INSERT INTO donor_responses (notification_id, request_id, donor_id, response, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (notification_id, notif["request_id"], notif["donor_id"], response_status, notes.strip(), now_str),
        )
    return True, f"Notification #{notification_id} marked as {response_status}."


def get_donor_responses(request_id: int | None = None) -> list[dict[str, Any]]:
    query = """
        SELECT dr.*, d.full_name, d.blood_group, d.city, d.phone
        FROM donor_responses dr
        JOIN donors d ON d.id = dr.donor_id
    """
    params: list[Any] = []
    if request_id is not None:
        query += " WHERE dr.request_id = ?"
        params.append(request_id)
    query += " ORDER BY dr.id DESC"
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Appreciation, Donation History & Offline Sync Queue
# ---------------------------------------------------------------------------

def record_donation_and_appreciate(
    donor_id: int,
    hospital_name: str,
    units_donated: int = 1,
    custom_message: str = "",
    request_id: int | None = None,
) -> tuple[bool, str, str | None]:
    if units_donated < 1 or units_donated > 3:
        return False, "Units donated must be between 1 and 3.", None

    points_awarded = units_donated * 150
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cert_code = f"BL-DEMO-{datetime.now(timezone.utc).strftime('%Y')}-{secrets.randbelow(9000) + 1000}"
    now_str = utc_now_iso()

    with get_connection() as conn:
        donor = conn.execute("SELECT * FROM donors WHERE id = ?", (donor_id,)).fetchone()
        if not donor:
            return False, "Donor not found.", None

        new_points = int(donor["points"]) + points_awarded
        new_total = int(donor["total_donations"]) + 1
        new_tier = compute_badge_tier(new_points)

        conn.execute(
            """
            UPDATE donors
            SET total_donations = ?, points = ?, badge_tier = ?, last_donation_date = ?, is_available = 0
            WHERE id = ?
            """,
            (new_total, new_points, new_tier, today_str, donor_id),
        )

        hosp = conn.execute("SELECT id FROM hospitals WHERE name = ?", (hospital_name,)).fetchone()
        hosp_id = hosp["id"] if hosp else None
        conn.execute(
            """
            INSERT INTO donation_history (donor_id, hospital_id, hospital_name, request_id, units_donated, donation_date, is_demo, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (donor_id, hosp_id, hospital_name, request_id, units_donated, today_str, now_str),
        )

        msg = custom_message.strip() or f"Heartfelt thanks for your demo contribution of {units_donated} unit(s) at {hospital_name}!"
        conn.execute(
            """
            INSERT INTO appreciation_certificates (
                donor_id, donor_name, recognition_title, hospital_name, units_donated,
                points_awarded, certificate_code, issue_date, is_demo, message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (donor_id, donor["full_name"], new_tier, hospital_name, units_donated, points_awarded, cert_code, today_str, msg, now_str),
        )

        if request_id is not None:
            conn.execute("UPDATE blood_requests SET status = 'Fulfilled' WHERE id = ?", (request_id,))

    return True, f"Recorded demo donation & issued certificate {cert_code} (+{points_awarded} pts).", cert_code


def get_appreciation_certificates(donor_id: int | None = None) -> list[dict[str, Any]]:
    with get_connection() as conn:
        if donor_id is not None:
            rows = conn.execute(
                "SELECT * FROM appreciation_certificates WHERE donor_id = ? ORDER BY id DESC", (donor_id,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM appreciation_certificates ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def get_donation_history(donor_id: int | None = None) -> list[dict[str, Any]]:
    query = """
        SELECT dh.*, d.full_name, d.blood_group
        FROM donation_history dh
        JOIN donors d ON d.id = dh.donor_id
    """
    params: list[Any] = []
    if donor_id is not None:
        query += " WHERE dh.donor_id = ?"
        params.append(donor_id)
    query += " ORDER BY dh.id DESC"
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_leaderboard(limit: int = 10) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, full_name, blood_group, city, total_donations, points, badge_tier, preferred_language
            FROM donors
            ORDER BY points DESC, total_donations DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def enqueue_offline_draft(client_draft_id: str, entity_type: str, payload: dict[str, Any]) -> tuple[bool, str]:
    try:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO offline_sync_queue (client_draft_id, entity_type, payload_json, sync_status, created_at)
                VALUES (?, ?, ?, 'Pending Sync', ?)
                """,
                (client_draft_id, entity_type, json.dumps(payload), utc_now_iso()),
            )
        return True, f"Saved offline draft '{client_draft_id}' (Pending Sync — not yet submitted)."
    except sqlite3.IntegrityError:
        return False, "Draft already queued."


def get_offline_queue() -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM offline_sync_queue ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def update_offline_queue_item(item_id: int, status: str, error: str | None = None) -> None:
    now_str = utc_now_iso()
    with get_connection() as conn:
        if status == "Synced":
            conn.execute(
                "UPDATE offline_sync_queue SET sync_status = 'Synced', synced_at = ?, last_error = NULL WHERE id = ?",
                (now_str, item_id),
            )
        else:
            conn.execute(
                "UPDATE offline_sync_queue SET sync_status = ?, retry_count = retry_count + 1, last_error = ? WHERE id = ?",
                (status, error, item_id),
            )


def log_ai_interaction(session_id: str, language: str, user_query: str, assistant_response: str, intent: str) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO ai_chat_logs (session_id, language, user_query, assistant_response, intent, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id, language, user_query, assistant_response, intent, utc_now_iso()),
        )


def get_dashboard_metrics() -> dict[str, int]:
    with get_connection() as conn:
        total_donors = conn.execute("SELECT COUNT(*) FROM donors").fetchone()[0]
        available_donors = conn.execute("SELECT COUNT(*) FROM donors WHERE is_available = 1 AND alert_consent = 1").fetchone()[0]
        pending_verif = conn.execute("SELECT COUNT(*) FROM blood_requests WHERE status = 'Pending NGO Verification'").fetchone()[0]
        active_requests = conn.execute("SELECT COUNT(*) FROM blood_requests WHERE status IN ('Pending NGO Verification', 'Verified - Ready for Alerts', 'Alerts Dispatched')").fetchone()[0]
        fulfilled_requests = conn.execute("SELECT COUNT(*) FROM blood_requests WHERE status = 'Fulfilled'").fetchone()[0]
        alerts_sent = conn.execute("SELECT COUNT(*) FROM notifications").fetchone()[0]
        unread_alerts = conn.execute("SELECT COUNT(*) FROM notifications WHERE is_read = 0").fetchone()[0]
        certificates_issued = conn.execute("SELECT COUNT(*) FROM appreciation_certificates").fetchone()[0]

    return {
        "total_donors": total_donors,
        "available_donors": available_donors,
        "pending_verifications": pending_verif,
        "active_requests": active_requests,
        "fulfilled_requests": fulfilled_requests,
        "alerts_sent": alerts_sent,
        "unread_alerts": unread_alerts,
        "certificates_issued": certificates_issued,
    }
