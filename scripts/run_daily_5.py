"""Runs up to N public Shorts cycles per day with safe spacing & upload-limit protection (INR 0.00)."""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Run multiple daily public Shorts cycles.")
    parser.add_argument("--count", type=int, default=5, help="Number of Shorts to produce & publish (default 5)")
    parser.add_argument("--gap-minutes", type=float, default=2.0, help="Pause between runs in minutes (default 2)")
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default="public")
    args = parser.parse_args()

    py_exe = sys.executable
    script = str(ROOT / "scripts" / "run_cycle.py")
    total = max(1, min(10, args.count))

    for idx in range(1, total + 1):
        print(f"\n========== DAILY SHORT {idx}/{total} (privacy={args.privacy}) ==========", flush=True)
        proc = subprocess.run(
            [py_exe, script, "--privacy", args.privacy],
            cwd=str(ROOT),
            text=True,
            capture_output=False,
        )
        if proc.returncode != 0:
            print(f"[DAILY_5] Cycle {idx} exited with code {proc.returncode}; continuing safely.", flush=True)
        if idx < total and args.gap_minutes > 0:
            print(f"[DAILY_5] Waiting {args.gap_minutes} min before next Short...", flush=True)
            time.sleep(args.gap_minutes * 60)

    print(f"\n[DAILY_5] Completed {total} scheduled runs.", flush=True)


if __name__ == "__main__":
    main()
