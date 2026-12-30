"""Evaluate a synthetic pilot wave and record a hold, review or stop decision."""

from argparse import ArgumentParser
from datetime import date, timedelta
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


NEXT_COHORT = {1: 3, 3: 10, 10: None}
INCIDENTS = ("isolation", "overlap", "false_receipt")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Journey(Strict):
    journey: str = Field(pattern=r"^synthetic-[a-z0-9_-]{1,64}$")
    locale: Literal["ar-EG", "en-EG"]
    outcome: Literal["confirmed", "lost", "interrupted", "abandoned"]
    receipt: str | None = Field(default=None, pattern=r"^synthetic-[a-z0-9_-]{1,64}$")
    assisted: bool = False


class Cohort(Strict):
    environment: Literal["synthetic"]
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    previous: str = Field(pattern=r"^[0-9a-f]{40}$")
    clinics: Literal[1, 3, 10]
    stable_days: list[date]
    journeys: list[Journey]
    incidents: list[Literal["isolation", "overlap", "false_receipt"]]
    import_reconciled: bool
    rollback_rehearsed: bool
    manual_cash: bool
    optional_assistance: bool = False


def consecutive_days(days):
    dates = sorted(set(days))
    streak = 0
    previous = None
    for day in dates:
        streak = streak + 1 if previous is not None and day == previous + timedelta(days=1) else 1
        previous = day
    return streak


def divided(numerator, denominator):
    return round(numerator / denominator, 4) if denominator else None


def assess(wave: Cohort):
    journeys = {}
    receipts = {}
    incidents = set(wave.incidents)
    for item in wave.journeys:
        previous = journeys.get(item.journey)
        if (item.outcome == "confirmed") != (item.receipt is not None) or (previous and previous != item):
            incidents.add("false_receipt")
        if item.receipt:
            if item.receipt in receipts and receipts[item.receipt] != item.journey:
                incidents.add("false_receipt")
            receipts[item.receipt] = item.journey
        journeys.setdefault(item.journey, item)

    distinct = list(journeys.values())
    confirmations = sum(item.outcome == "confirmed" and item.receipt is not None for item in distinct)
    lost = sum(item.outcome == "lost" for item in distinct)
    eligible = len(distinct) - lost
    stable = consecutive_days(wave.stable_days)
    languages = {}
    language_ready = True
    for locale in ("ar-EG", "en-EG"):
        cohort = [item for item in distinct if item.locale == locale and item.outcome != "lost"]
        confirmed_unaided = sum(item.outcome == "confirmed" and item.receipt and not item.assisted
                               for item in cohort if item.receipt is not None)
        ready = len(cohort) >= 5 and confirmed_unaided * 10 >= len(cohort) * 9
        language_ready = language_ready and ready
        languages[locale] = {"suppressed": len(cohort) < 5, "unaided_completion": (
            divided(confirmed_unaided, len(cohort)) if len(cohort) >= 5 else None
        )}

    gates = {
        "seven_stable_days": stable >= 7,
        "fifty_distinct_confirmations": confirmations >= 50,
        "eligible_completion_target": eligible > 0 and confirmations * 10 >= eligible * 7,
        "unaided_completion_per_language": language_ready,
        "import_reconciled": wave.import_reconciled,
        "rollback_rehearsed": wave.rollback_rehearsed,
        "manual_cash_and_optional_assistance_off": wave.manual_cash and not wave.optional_assistance,
    }
    metrics_visible = len(distinct) >= 5
    status = "stop" if incidents else "eligible_for_owner_review" if all(gates.values()) else "hold"
    return {
        "environment": wave.environment,
        "revision": wave.revision,
        "retained_revision": wave.previous,
        "clinics": wave.clinics,
        "next_candidate_clinics": NEXT_COHORT[wave.clinics],
        "status": status,
        "owner_signoff": "OPEN",
        "approval_to_expand": False,
        "stable_days": stable,
        "gates": gates,
        "incidents": [item for item in INCIDENTS if item in incidents],
        "metrics": {"suppressed": not metrics_visible, "starts": len(distinct), "confirmed": confirmations,
            "raw_completion": divided(confirmations, len(distinct)),
            "eligible_completion": divided(confirmations, eligible), "lost_slot_rate": divided(lost, len(distinct)),
            "assisted_completed": sum(item.outcome == "confirmed" and item.assisted for item in distinct),
            "interrupted": sum(item.outcome == "interrupted" for item in distinct)} if metrics_visible else {"suppressed": True},
        "language_metrics": languages,
        "freeze_new_exposure": bool(incidents),
        "reopen_requires_reconciliation": bool(incidents),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wave", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    try:
        wave = Cohort.model_validate_json(args.wave.read_text(encoding="utf-8"))
    except (OSError, ValidationError):
        parser.error("Use a valid synthetic pilot manifest.")
    if args.evidence.exists():
        parser.error("Choose a new evidence file.")
    report = assess(wave)
    with args.evidence.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(f"Synthetic pilot decision: {report['status']}. Candidate expansion remains on hold.")
    return int(report["status"] == "stop")


if __name__ == "__main__":
    raise SystemExit(main())
