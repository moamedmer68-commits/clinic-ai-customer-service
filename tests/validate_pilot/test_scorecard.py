from datetime import date, timedelta

from deployment.pilot_scorecard import Cohort, Journey, assess


def sample(days, count, *, extras=0, lost=0, clinics=1):
    items = [Journey(journey=f"synthetic-journey-{index}", locale="ar-EG" if index % 2 else "en-EG",
                     outcome="confirmed", receipt=f"synthetic-receipt-{index}") for index in range(count)]
    for offset in range(extras + lost):
        items.append(Journey(journey=f"synthetic-loss-{offset}", locale="ar-EG" if offset % 2 else "en-EG",
                             outcome="lost" if offset < lost else "interrupted"))
    return Cohort(environment="synthetic", revision="a" * 40, previous="b" * 40, clinics=clinics,
                  stable_days=[date(2026, 12, 1) + timedelta(days=index) for index in range(days)], journeys=items,
                  incidents=[], import_reconciled=True, rollback_rehearsed=True, manual_cash=True)


def test_wave_duration_volume_and_review_are_independent():
    six = assess(sample(6, 60))
    seven_short = assess(sample(7, 49))
    seven_full = assess(sample(7, 50))
    assert six["status"] == seven_short["status"] == "hold"
    assert not six["gates"]["seven_stable_days"] and six["gates"]["fifty_distinct_confirmations"]
    assert seven_short["gates"]["seven_stable_days"] and not seven_short["gates"]["fifty_distinct_confirmations"]
    assert seven_full["status"] == "eligible_for_owner_review"
    assert not seven_full["approval_to_expand"] and seven_full["owner_signoff"] == "OPEN"
    assert [assess(sample(7, 50, clinics=n))["next_candidate_clinics"] for n in (1, 3, 10)] == [3, 10, None]


def test_lost_slots_and_interrupted_journeys_use_distinct_denominators():
    result = assess(sample(7, 63, extras=27, lost=10))
    assert result["metrics"]["raw_completion"] == 0.63
    assert result["metrics"]["eligible_completion"] == 0.70
    assert result["metrics"]["lost_slot_rate"] == 0.10
    assert result["metrics"]["interrupted"] == 27
    assert result["status"] == "hold"  # The separate per-language unaided threshold still applies.
    assert assess(sample(7, 3))["metrics"] == {"suppressed": True}


def test_repeated_or_false_receipt_requires_reconciliation():
    wave = sample(7, 50)
    wave.journeys.append(wave.journeys[0])
    assert assess(wave)["metrics"]["confirmed"] == 50
    wave.journeys.append(wave.journeys[0].model_copy(update={"receipt": "synthetic-receipt-other"}))
    failed = assess(wave)
    assert failed["status"] == "stop" and failed["incidents"] == ["false_receipt"]
    assert failed["freeze_new_exposure"] and failed["reopen_requires_reconciliation"]
    assert failed["retained_revision"] == "b" * 40
    assert not failed["approval_to_expand"]
