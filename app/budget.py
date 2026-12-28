"""Absolute INR 0.00 Financial Controller and Quota Guard."""
from typing import Dict, Any, Tuple
from .config import HARD_BUDGET_LIMIT_INR, ALLOW_PAID_API
from .database import get_conn, utc_now, log_agent


class BudgetViolationError(RuntimeError):
    """Raised whenever an operation attempts to incur > INR 0.00 cost."""


class FinancialController:
    """Enforces the non-negotiable INR 0.00 hard spending limit."""

    def __init__(self, limit_inr: float = HARD_BUDGET_LIMIT_INR):
        self.limit_inr = limit_inr

    def check_operation(self, provider: str, estimated_cost_inr: float, description: str) -> Tuple[bool, str]:
        """Returns (allowed, reason). Blocks ANY cost > 0.00."""
        if estimated_cost_inr > 0.0 or (self.limit_inr == 0.0 and estimated_cost_inr > self.limit_inr):
            reason = (
                f"BLOCKED by INR 0.00 hard cap: '{provider}' ({description}) "
                f"would cost INR {estimated_cost_inr:.2f}. Switch to a free alternative or skip."
            )
            with get_conn() as conn:
                conn.execute(
                    "INSERT INTO financial_ledger (entry_type, provider, description, amount_inr, status, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    ("EXPENSE", provider, description, estimated_cost_inr, "BLOCKED", utc_now()),
                )
            log_agent("FINANCIAL_CONTROLLER", "check_operation", "BLOCKED", {"provider": provider, "cost_inr": estimated_cost_inr, "reason": reason})
            return False, reason

        return True, "ALLOWED (INR 0.00 verified free operation)"

    def assert_free(self, provider: str, estimated_cost_inr: float, description: str) -> None:
        allowed, reason = self.check_operation(provider, estimated_cost_inr, description)
        if not allowed:
            raise BudgetViolationError(reason)

    def consume_quota(self, resource_key: str, amount: float = 1.0) -> Tuple[bool, str]:
        """Tracks free-tier quota consumption and stops before exceeding limits."""
        with get_conn() as conn:
            row = conn.execute("SELECT * FROM quota_usage WHERE resource_key = ?", (resource_key,)).fetchone()
            if not row:
                return False, f"Unknown resource key: {resource_key}"
            if row["cost_inr"] > 0.0 and not ALLOW_PAID_API:
                return False, f"Resource {resource_key} is paid — blocked."
            new_used = row["used_today"] + amount
            if new_used > row["daily_limit"]:
                log_agent("FINANCIAL_CONTROLLER", "consume_quota", "BLOCKED", {"resource": resource_key, "limit": row["daily_limit"], "attempted": new_used})
                return False, f"Free quota exhausted for {resource_key} ({row['used_today']}/{row['daily_limit']} {row['unit']}). Task queued/paused."
            conn.execute(
                "UPDATE quota_usage SET used_today = ?, updated_at = ? WHERE resource_key = ?",
                (new_used, utc_now(), resource_key),
            )
        return True, f"Quota OK: {new_used}/{row['daily_limit']} {row['unit']}"

    def get_summary(self) -> Dict[str, Any]:
        """Strictly separates estimated, pending, approved, and actually paid revenue."""
        with get_conn() as conn:
            rows = conn.execute("SELECT entry_type, status, SUM(amount_inr) as total FROM financial_ledger GROUP BY entry_type, status").fetchall()
            totals = {
                "operating_cost_inr": 0.0,
                "blocked_spend_attempts_inr": 0.0,
                "revenue_estimated_inr": 0.0,
                "revenue_pending_inr": 0.0,
                "revenue_approved_inr": 0.0,
                "revenue_paid_inr": 0.0,
            }
            for r in rows:
                et, st, val = r["entry_type"], r["status"], float(r["total"] or 0.0)
                if et == "EXPENSE" and st == "BLOCKED":
                    totals["blocked_spend_attempts_inr"] += val
                elif et == "EXPENSE":
                    totals["operating_cost_inr"] += val
                elif et == "REVENUE_ESTIMATED":
                    totals["revenue_estimated_inr"] += val
                elif et == "REVENUE_PENDING":
                    totals["revenue_pending_inr"] += val
                elif et == "REVENUE_APPROVED":
                    totals["revenue_approved_inr"] += val
                elif et == "REVENUE_PAID" and st == "VERIFIED_PAID":
                    totals["revenue_paid_inr"] += val

            totals["hard_budget_limit_inr"] = self.limit_inr
            totals["net_profit_realized_inr"] = totals["revenue_paid_inr"] - totals["operating_cost_inr"]
            return totals
