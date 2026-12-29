from uuid import uuid4

import pytest

from tests.run_clinic_shift.conftest import (
    clinic_shift_env, directory_env, identity_postgres, migrate, fetch_slots, terms_from_slot,
)


@pytest.fixture
def finance_env(monkeypatch, request):
    monkeypatch.setenv("SANDBOX_PAYMENTS_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_PAYMENTS_SIGNING_SECRET", uuid4().hex)
    env, branches, day = request.getfixturevalue("clinic_shift_env")
    migrate(env.db, "upgrade", "head")
    return env, branches["a1_doc1"], day


def create_hold(env, branch, day):
    slot = fetch_slots(env, branch, day)[0]
    hold = env.call("POST", branch["path"] + "/holds", "patient_p", data={
        **terms_from_slot(branch, slot), "slot_id": slot["id"], "source": "online",
    })
    assert hold.status_code == 201, hold.text
    return hold.json()["receipt"]


def open_checkout(env, branch, hold, key="synthetic_checkout"):
    response = env.call("POST", branch["path"] + "/checkout", "patient_p", key=key, data={
        "hold_id": hold["id"], "expected_amount_minor": (hold["amount_minor"] + 1) // 2,
        "agreed_to_terms": True,
    }, headers={"If-Match": '"' + str(hold["version"]) + '"'})
    assert response.status_code in (200, 201), response.text
    return response.json()


def simulate(env, checkout, outcome):
    response = env.call("POST", "/me/payments/" + checkout["id"] + "/simulate", "patient_p",
                        data={"outcome": outcome})
    assert response.status_code == 200, response.text
    return response.json()
