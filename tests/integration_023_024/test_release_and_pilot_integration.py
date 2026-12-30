"""Cross-feature integration checks between Feature 023 (release rehearsal) and Feature 024 (pilot validation)."""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

from deployment.pilot_scorecard import assess
from deployment.release_rehearsal import CHECKS, Probe, candidate_report
from tests.validate_pilot.test_scorecard import sample


def test_release_and_pilot_chain_share_revision_and_single_linear_alembic_head():
    root = Path(__file__).resolve().parents[2]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert len(heads) == 1
    assert "020_connect_approved_channel" in {rev.revision for rev in script.walk_revisions()}

    candidate = "a" * 40
    previous = "b" * 40
    passing_probes = {name: Probe(3, 0, 0, 0.5, True) for name in CHECKS}
    release_manifest = candidate_report(
        candidate,
        previous,
        passing_probes,
        observed_rpo_minutes=2,
        observed_rto_minutes=25,
        unresolved_high=0,
    )
    assert release_manifest["decision"] == "hold"
    assert release_manifest["candidate_revision"] == candidate
    assert release_manifest["retained_revision"] == previous

    pilot_wave = sample(7, 50, clinics=1).model_copy(update={"revision": candidate, "previous": previous})
    pilot_report = assess(pilot_wave)
    assert pilot_report["revision"] == release_manifest["candidate_revision"]
    assert pilot_report["retained_revision"] == release_manifest["retained_revision"]
    assert pilot_report["status"] == "eligible_for_owner_review"
    assert pilot_report["owner_signoff"] == "OPEN"
    assert pilot_report["approval_to_expand"] is False

    # Any incident freezes new pilot exposure and retains the exact previous release revision.
    stopped = assess(pilot_wave.model_copy(update={"incidents": ["false_receipt"]}))
    assert stopped["status"] == "stop"
    assert stopped["freeze_new_exposure"] is True
    assert stopped["retained_revision"] == release_manifest["retained_revision"]
