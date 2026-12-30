"""Automated unit & AppTest suite for BloodLink AI."""

from __future__ import annotations

import glob
from pathlib import Path
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent

from streamlit.testing.v1 import AppTest

import ai_assistant
import database as db
import fraud_detection
import matching
import notifications
import offline_sync


class TestBloodLinkBackend(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        db.init_db()

    def test_seeded_metrics_and_auth(self) -> None:
        metrics = db.get_dashboard_metrics()
        self.assertGreaterEqual(metrics["total_donors"], 10)
        self.assertIsNotNone(db.authenticate_user("aarav.sharma@example.org", "Donor@123", "donor"))
        self.assertIsNotNone(db.authenticate_user("deccan.pulse@example.org", "Hospital@123", "hospital"))
        self.assertIsNotNone(db.authenticate_user("redshield.ngo@example.org", "Ngo@123", "ngo"))
        self.assertIsNotNone(db.authenticate_user("admin@bloodlink.example.org", "Admin@123", "admin"))
        self.assertIsNone(db.authenticate_user("aarav.sharma@example.org", "WrongPass", "donor"))

    def test_matching_and_fraud_detection(self) -> None:
        hosp = db.get_all_hospitals()[0]
        donors = db.get_all_donors()
        reqs = db.get_blood_requests()
        verified_req = [r for r in reqs if r["status"] == "Verified - Ready for Alerts"][0]

        ranked = matching.rank_donors_for_request(verified_req, donors, max_distance_km=200.0)
        self.assertGreaterEqual(len(ranked), 1)
        self.assertIn("match_explanation", ranked[0])

        risk = fraud_detection.analyze_request_risk(hosp, "PAT-HYD-901", "O-", 12, "Critical", "Delhi", reqs)
        self.assertGreaterEqual(risk["risk_score"], 60.0)
        self.assertGreaterEqual(len(risk["possible_duplicates"]), 1)

    def test_human_verification_gate_for_alerts(self) -> None:
        reqs = db.get_blood_requests()
        pending = [r for r in reqs if r["status"] == "Pending NGO Verification"][0]
        verified = [r for r in reqs if r["status"] == "Verified - Ready for Alerts"][0]

        ok_pending, _ = notifications.can_dispatch_alerts(pending)
        ok_verified, _ = notifications.can_dispatch_alerts(verified)
        self.assertFalse(ok_pending)
        self.assertTrue(ok_verified)

    def test_life_ai_multilingual_and_guardrail(self) -> None:
        for lang in ("English", "Hindi", "Tamil", "Telugu", "Kannada"):
            res = ai_assistant.ask_life_ai("How do smart alerts work?", language=lang, session_id="unittest")
            self.assertEqual(res["language"], lang)
            self.assertTrue(bool(res["reply"]))

        guard = ai_assistant.ask_life_ai("Can you diagnose my anemia?", language="English", session_id="unittest")
        self.assertEqual(guard["intent"], "medical_guardrail")

    def test_offline_draft_and_sync(self) -> None:
        hosp = db.get_all_hospitals()[0]
        ok, _, draft_id = offline_sync.save_request_draft_offline(hosp["id"], "PAT-UNIT-99", "A+", 1, "Routine", hosp["city"])
        self.assertTrue(ok)
        self.assertTrue(draft_id.startswith("DRAFT-"))
        res = offline_sync.sync_offline_queue()
        self.assertGreaterEqual(res["synced"], 1)


class TestBloodLinkPages(unittest.TestCase):
    def test_all_13_pages_render_without_exceptions_or_raw_html(self) -> None:
        targets = [ROOT_DIR / "app.py"] + sorted((ROOT_DIR / "pages").glob("*.py"))
        self.assertEqual(len(targets), 13)
        for page in targets:
            with self.subTest(page=page.name):
                at = AppTest.from_file(str(page), default_timeout=15)
                at.run()
                self.assertFalse(at.exception, f"Exception in {page.name}: {at.exception}")
                for md in at.markdown:
                    self.assertNotIn("```", md.value)
                    self.assertNotIn("<div", md.value)
                    self.assertNotIn("<svg", md.value)


if __name__ == "__main__":
    unittest.main()
