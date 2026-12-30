from pathlib import Path
import pytest

from deployment.release_rehearsal import CHECKS, Probe, candidate_report, read_probe
from deployment import verify_staging_recovery


def test_corruption_and_nonempty_restore_continuity(monkeypatch, tmp_path):
    monkeypatch.setattr(verify_staging_recovery, "ROOT", tmp_path)
    assert verify_staging_recovery.main() == 0


def test_missing_scope_or_high_finding_holds_previous_release():
    checks = {name: Probe(5, 0, 0, 1.25, True) for name in CHECKS}
    candidate, previous = "a" * 40, "b" * 40
    manifest = candidate_report(candidate, previous, checks,
                                observed_rpo_minutes=3, observed_rto_minutes=41, unresolved_high=1)
    assert manifest["candidate_revision"] == candidate
    assert manifest["retained_revision"] == previous
    assert manifest["decision"] == "hold"
    assert len(manifest["controls"]) == 24
    assert manifest["controls"]["T17"] == "local_probe_passed"
    assert manifest["controls"]["T01"] == "unverified"
    assert "unresolved_high_findings" in manifest["blockers"]
    assert "recovery_budget_unverified" not in manifest["blockers"]

    over_rpo = candidate_report(candidate, previous, checks, observed_rpo_minutes=6, observed_rto_minutes=30)
    assert over_rpo["decision"] == "hold" and "recovery_budget_unverified" in over_rpo["blockers"]

    over_rto = candidate_report(candidate, previous, checks, observed_rpo_minutes=2, observed_rto_minutes=61)
    assert over_rto["decision"] == "hold" and "recovery_budget_unverified" in over_rto["blockers"]

    with pytest.raises(ValueError):
        candidate_report("short-sha", previous, checks)

    incomplete = candidate_report(candidate, previous, {"privacy_restore": Probe(0, 0, 1, 1, True)})
    assert incomplete["decision"] == "hold"
    assert incomplete["controls"]["T17"] == "unverified"
    assert "local_probe_incomplete" in incomplete["blockers"]
    assert "recovery_budget_unverified" in incomplete["blockers"]


def test_probe_parser_keeps_counts_and_drops_payloads(tmp_path: Path):
    report = tmp_path / "pytest.xml"
    report.write_text("<testsuite><testcase name='private'><failure>raw</failure></testcase>"
                      "<testcase name='passing'/><testcase><skipped/></testcase></testsuite>", encoding="utf-8")
    probe = read_probe(report, 1, 0.23454)
    assert (probe.passed, probe.failed, probe.skipped, probe.elapsed_seconds) == (1, 1, 1, 0.235)
    assert probe.status == "hold"
    assert read_probe(tmp_path / "absent.xml", 0, 2).status == "hold"
