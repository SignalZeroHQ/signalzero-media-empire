"""Automated validation tests for Autonomous AI Media Empire acceptance criteria."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from app.budget import FinancialController, BudgetViolationError
from app.config import OUTPUT_DIR
from app.database import init_db, get_conn
from app.agents import TrendIntelligenceAgent, PublishingAgent, VideoProductionAgent
from app.main import app


class TestMediaEmpire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()

    def test_zero_budget_hard_block(self):
        fc = FinancialController(limit_inr=0.0)
        with self.assertRaises(BudgetViolationError):
            fc.assert_free("expensive_provider", 1.0, "Should be blocked immediately")
        allowed, _ = fc.check_operation("free_ffmpeg", 0.0, "Free local render")
        self.assertTrue(allowed)

    def test_sensitive_topic_auto_excluded(self):
        agent = TrendIntelligenceAgent(FinancialController())
        status, reason = agent._safety_gate("Buy this stock for guaranteed return before election", "Insider tip")
        self.assertEqual(status, "SKIPPED_SENSITIVE")
        self.assertIsNotNone(reason)

    def test_rendered_media_and_qc(self):
        mp4 = OUTPUT_DIR / "sample_short_9x16.mp4"
        srt = OUTPUT_DIR / "sample_short_9x16.srt"
        if mp4.exists() and srt.exists():
            qc = VideoProductionAgent().run_qc(mp4, srt, "9:16")
            self.assertTrue(qc["passed"], f"QC failed: {qc}")
            self.assertEqual(qc["resolution"], "1080x1920")

    def test_duplicate_publish_prevention(self):
        pub = PublishingAgent(FinancialController())
        with get_conn() as conn:
            asset = conn.execute("SELECT id FROM media_assets LIMIT 1").fetchone()
        if asset:
            p1 = pub.stage_post("signalzero", asset["id"], "youtube_shorts", "Dup Test", "Caption", ["#AI"])
            p2 = pub.stage_post("signalzero", asset["id"], "youtube_shorts", "Dup Test", "Caption", ["#AI"])
            self.assertEqual(p1["id"], p2["id"])
            self.assertEqual(p1["status"], "STAGED_AWAITING_OAUTH")

    def test_fastapi_dashboard_endpoint(self):
        client = TestClient(app)
        r = client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["hard_budget_limit_inr"], 0.0)
        d = client.get("/api/dashboard")
        self.assertEqual(d.status_code, 200)
        body = d.json()
        self.assertIn("financials", body)
        self.assertIn("brands", body)
        self.assertEqual(body["financials"]["operating_cost_inr"], 0.0)


if __name__ == "__main__":
    unittest.main()
