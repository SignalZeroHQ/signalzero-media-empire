"""Lightweight zero-cost run-health recorder and optional Windows toast notifier."""
from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from .config import OUTPUT_DIR

STATUS_FILE = OUTPUT_DIR / "last_run_status.json"


def record_run_status(status: str, summary: str, details: Optional[Dict[str, Any]] = None) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "status": status,
        "summary": summary,
        "details": details or {},
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        STATUS_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def notify_windows(title: str, message: str) -> None:
    """Non-blocking Windows notification (no third-party packages; silently skipped off-Windows)."""
    if os.name != "nt":
        return
    if os.getenv("DISABLE_TOAST_ALERTS", "").strip().lower() in ("1", "true", "yes"):
        return
    safe_title = title.replace("'", " ").replace('"', " ")[:80]
    safe_msg = message.replace("'", " ").replace('"', " ")[:200]
    ps_script = (
        f"try {{ "
        f"[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null; "
        f"$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
        f"$n = $t.GetElementsByTagName('text'); "
        f"$n.Item(0).AppendChild($t.CreateTextNode('{safe_title}')) > $null; "
        f"$n.Item(1).AppendChild($t.CreateTextNode('{safe_msg}')) > $null; "
        f"$toast = [Windows.UI.Notifications.ToastNotification]::new($t); "
        f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('SignalZero').Show($toast) "
        f"}} catch {{ }}"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
    except Exception:
        pass
