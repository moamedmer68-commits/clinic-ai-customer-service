"""Pluggable notification dispatcher for escalated handoff cases (G06-01).

Modes (controlled by HANDOFF_NOTIFICATION_MODE):
  - disabled (default): no notification sent; queue persistence only.
  - local_outbox: writes privacy-minimized JSONL notifications for local synthetic demos/tests.
  - webhook: sends a privacy-minimized JSON POST to HANDOFF_WEBHOOK_URL.
  - slack: sends a privacy-minimized Slack incoming-webhook message to HANDOFF_WEBHOOK_URL.
"""
from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _mode() -> str:
    return os.getenv("HANDOFF_NOTIFICATION_MODE", "disabled").strip().lower()


def support_policy() -> dict[str, Any]:
    """Return configured clinic support policy metadata (never fabricates commitments)."""
    raw_sla = os.getenv("SUPPORT_SLA_MINUTES", "").strip()
    sla_minutes = int(raw_sla) if raw_sla.isdigit() and int(raw_sla) > 0 else None
    return {
        "business_hours": os.getenv("SUPPORT_BUSINESS_HOURS", "").strip() or None,
        "sla_minutes": sla_minutes,
        "owner_team": os.getenv("SUPPORT_OWNER_TEAM", "").strip() or None,
        "notification_mode": _mode(),
    }


def _minimal_payload(case: dict[str, Any]) -> dict[str, Any]:
    return {
        "event": "handoff_created",
        "case_id": case.get("case_id", ""),
        "status": case.get("status", "pending"),
        "trigger": case.get("trigger", ""),
        "created_at": case.get("created_at") or datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def build_slack_payload(case: dict[str, Any]) -> dict[str, Any]:
    """Build a privacy-minimized Slack webhook payload (no raw patient PII)."""
    minimal = _minimal_payload(case)
    policy = support_policy()
    sla_note = f" | Target SLA: {policy['sla_minutes']}m" if policy["sla_minutes"] else ""
    team_note = f" | Team: {policy['owner_team']}" if policy["owner_team"] else ""
    return {
        "text": (
            f"Clinic handoff case `{minimal['case_id']}` ({minimal['status']}) "
            f"trigger=`{minimal['trigger']}`{team_note}{sla_note}. "
            "Review details in the internal staff console."
        )
    }


def notify_handoff_created(case: dict[str, Any]) -> bool:
    """Dispatch a privacy-minimized handoff notification. Returns True if dispatched."""
    mode = _mode()
    if mode == "disabled" or not mode:
        return False

    payload = _minimal_payload(case)
    if mode == "local_outbox":
        outbox = Path(os.getenv("HANDOFF_OUTBOX_PATH", "runtime-data-demo/handoff_outbox.jsonl"))
        outbox.parent.mkdir(parents=True, exist_ok=True)
        with outbox.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
        return True

    if mode in {"webhook", "slack"}:
        url = os.getenv("HANDOFF_WEBHOOK_URL", "").strip()
        if not url.startswith(("https://", "http://")):
            return False
        body = build_slack_payload(case) if mode == "slack" else payload
        data = json.dumps(body).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        token = os.getenv("HANDOFF_WEBHOOK_TOKEN", "").strip()
        if token and mode == "webhook":
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=5) as resp:
            return 200 <= getattr(resp, "status", 0) < 300

    return False
