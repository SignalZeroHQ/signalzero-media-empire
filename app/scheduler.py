"""Lightweight zero-cost Python scheduler (no paid cloud cron needed)."""
import time
from datetime import datetime
from .pipeline import run_autonomous_cycle
from .reporting import generate_report


def run_scheduler_loop(interval_hours: int = 24) -> None:
    print(f"[{datetime.now().isoformat()}] Starting Autonomous AI Media Empire scheduler (interval={interval_hours}h, INR 0.00 cap)")
    while True:
        try:
            res = run_autonomous_cycle(use_live_rss=True)
            print(f"[{datetime.now().isoformat()}] Cycle status: {res.get('status')}")
            generate_report("DAILY")
        except Exception as exc:
            print(f"[{datetime.now().isoformat()}] Cycle error (recovering safely): {exc}")
        time.sleep(interval_hours * 3600)


if __name__ == "__main__":
    run_scheduler_loop()
