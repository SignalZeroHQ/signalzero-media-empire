"""Automated Daily, Weekly, and Monthly report generator."""
from typing import Dict, Any
from .budget import FinancialController
from .database import get_conn, utc_now


def generate_report(report_type: str = "DAILY") -> Dict[str, Any]:
    report_type = report_type.upper()
    fc = FinancialController()
    fin = fc.get_summary()
    with get_conn() as conn:
        trends_total = conn.execute("SELECT COUNT(*) FROM trends").fetchone()[0]
        trends_skipped = conn.execute("SELECT COUNT(*) FROM trends WHERE safety_status != 'SAFE'").fetchone()[0]
        assets_ok = conn.execute("SELECT COUNT(*) FROM media_assets WHERE qc_passed = 1").fetchone()[0]
        posts_staged = conn.execute("SELECT COUNT(*) FROM publishing_queue WHERE status = 'STAGED_AWAITING_OAUTH'").fetchone()[0]
        posts_pub = conn.execute("SELECT COUNT(*) FROM publishing_queue WHERE status = 'PUBLISHED'").fetchone()[0]
        failed_ops = conn.execute("SELECT COUNT(*) FROM agent_logs WHERE status = 'ERROR'").fetchone()[0]

        md = (
            f"# {report_type} Autonomous Media Report ({utc_now()})\n\n"
            f"- **Operating Expenditure:** INR {fin['operating_cost_inr']:.2f} (Hard Cap: INR {fin['hard_budget_limit_inr']:.2f})\n"
            f"- **Blocked Paid Attempts:** INR {fin['blocked_spend_attempts_inr']:.2f}\n"
            f"- **Realized Paid Revenue:** INR {fin['revenue_paid_inr']:.2f}\n"
            f"- **Pending / Approved Commissions:** INR {fin['revenue_pending_inr']:.2f} / INR {fin['revenue_approved_inr']:.2f}\n"
            f"- **Net Realized Profit:** INR {fin['net_profit_realized_inr']:.2f}\n\n"
            f"## Production & Distribution\n"
            f"- Trends discovered: {trends_total} (Sensitive auto-skipped: {trends_skipped})\n"
            f"- QC-passed media assets rendered: {assets_ok}\n"
            f"- Posts staged awaiting OAuth: {posts_staged}\n"
            f"- Posts confirmed published via API: {posts_pub}\n"
            f"- Failed workflows logged: {failed_ops}\n\n"
            f"## Status Note\n"
            f"Live views, subscribers, and ad revenue remain 0 until owner OAuth tokens are connected.\n"
        )
        cur = conn.execute(
            "INSERT INTO reports (report_type, content_md, created_at) VALUES (?, ?, ?)",
            (report_type, md, utc_now()),
        )
        return {"id": cur.lastrowid, "report_type": report_type, "content_md": md}
