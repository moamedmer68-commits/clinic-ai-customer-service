"""Run selected synthetic release checks and write a revision-bound evidence manifest."""

from argparse import ArgumentParser
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
REVISION = re.compile(r"[0-9a-f]{40}")
REQUIRED_CONTROLS = tuple(f"T{number:02d}" for number in range(1, 25))

CHECKS = {
    "backup_integrity": ("tests/rehearse_recovery/test_release_manifest.py::test_corruption_and_nonempty_restore_continuity",),
    "release_canary": ("tests/rehearse_recovery/test_release_canary.py",),
    "privacy_restore": (
        "tests/fulfil_privacy_rights/test_erasure_holds_restore.py"
        "::test_us3_erasure_active_visit_partial_hold_restore_replay_and_hold_release",
    ),
    "booking_offline_budget": ("tests/reserve_and_move_visits/test_performance.py",),
    "staff_support_outage": ("tests/govern_support_cases/test_case_intake.py",),
    "payment_and_queue_replay": ("tests/integration_015_016",),
    "calendar_disconnect": ("tests/integration_021_022",),
}

CONTROL_COVERAGE = {
    "T10": ("release_canary", "booking_offline_budget", "staff_support_outage"),
    "T11": ("payment_and_queue_replay",),
    "T14": ("release_canary",),
    "T17": ("backup_integrity", "privacy_restore"),
    "T24": ("calendar_disconnect",),
}


@dataclass(frozen=True)
class Probe:
    passed: int
    failed: int
    skipped: int
    elapsed_seconds: float
    complete: bool

    @property
    def status(self):
        return "pass" if self.complete and self.passed > 0 and not self.failed and not self.skipped else "hold"


def candidate_report(candidate, previous, checks, *, observed_rpo_minutes=None, observed_rto_minutes=None,
                     unresolved_high=0):
    if not REVISION.fullmatch(candidate) or not REVISION.fullmatch(previous):
        raise ValueError("Use full lowercase Git commit IDs for both candidates.")
    controls = {
        number: "local_probe_passed" if number in CONTROL_COVERAGE and
        all(name in checks and checks[name].status == "pass" for name in CONTROL_COVERAGE[number])
        else "unverified" for number in REQUIRED_CONTROLS
    }
    recovery_observed = (
        observed_rpo_minutes is not None and observed_rto_minutes is not None
        and 0 <= observed_rpo_minutes <= 5 and 0 <= observed_rto_minutes <= 60
    )
    blockers = ["production_clearance_open", "full_scope_and_staging_evidence_open"]
    if any(probe.status != "pass" for probe in checks.values()) or set(checks) != set(CHECKS):
        blockers.append("local_probe_incomplete")
    if not recovery_observed:
        blockers.append("recovery_budget_unverified")
    if unresolved_high:
        blockers.append("unresolved_high_findings")
    return {
        "manifest_version": 1,
        "environment": "synthetic",
        "candidate_revision": candidate,
        "retained_revision": previous,
        "decision": "hold",
        "controls": controls,
        "checks": {name: {**asdict(probe), "status": probe.status} for name, probe in checks.items()},
        "recovery": {"observed_rpo_minutes": observed_rpo_minutes, "observed_rto_minutes": observed_rto_minutes},
        "blockers": blockers,
    }


def read_probe(report: Path, returncode: int, elapsed: float) -> Probe:
    try:
        root = ElementTree.parse(report).getroot()
    except (OSError, ElementTree.ParseError):
        return Probe(0, 0, 0, round(elapsed, 3), False)

    cases = list(root.iter("testcase"))
    failed = sum(case.find("failure") is not None or case.find("error") is not None for case in cases)
    skipped = sum(case.find("skipped") is not None for case in cases)
    return Probe(len(cases) - failed - skipped, failed, skipped, round(elapsed, 3), returncode == 0)


def run_checks() -> dict[str, Probe]:
    env = {key: value for key, value in os.environ.items() if key not in {
        "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "DATABASE_URL",
    }}
    env.update(PYTHON_DOTENV_DISABLED="1", PYTHONDONTWRITEBYTECODE="1")
    evidence = {}
    with TemporaryDirectory(prefix="caredesk-release-") as scratch:
        for name, targets in CHECKS.items():
            started = monotonic()
            report = Path(scratch) / f"{name}.xml"
            result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                     f"--junitxml={report}", *targets], cwd=ROOT, env=env, check=False)
            evidence[name] = read_probe(report, result.returncode, monotonic() - started)
    return evidence


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--previous", required=True)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    if any(not REVISION.fullmatch(value) for value in (args.candidate, args.previous)):
        parser.error("Both revisions must be full lowercase Git commit IDs.")
    if args.evidence.exists():
        parser.error("Choose a new evidence file.")
    results = run_checks()
    manifest = candidate_report(args.candidate, args.previous, results)
    with args.evidence.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    print(f"Synthetic release decision: hold. Evidence: {args.evidence}")
    return int(any(result.status != "pass" for result in results.values()))


if __name__ == "__main__":
    sys.exit(main())
