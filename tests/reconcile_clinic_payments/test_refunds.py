from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import text

from tests.reconcile_clinic_payments.conftest import create_hold, open_checkout, simulate
from tests.run_clinic_shift.conftest import set_session_mfa


def test_refund_is_bounded_and_requires_distinct_fresh_reviewer(finance_env):
    env, branch, day = finance_env
    checkout = open_checkout(env, branch, create_hold(env, branch, day))
    simulate(env, checkout, "captured")
    receipt = env.call("POST", "/me/payments/" + checkout["id"] + "/confirm", "patient_p").json()["receipt_no"]
    with env.db.writer.begin() as db:
        original_id = db.scalar(text("SELECT id FROM payments WHERE receipt_no=:receipt"), {"receipt": receipt})
    cash_refund = env.call("POST", branch["path"] + f"/payments/{original_id}/refund", "manager_a",
                           data={"amount_minor": 1, "reason": "synthetic guard"})
    assert cash_refund.status_code == 409, cash_refund.text
    full = checkout["amount_minor"]
    path = branch["path"] + "/refunds"
    partial = env.call("POST", path, "manager_a", key="refund_first", data={
        "checkout_id": checkout["id"], "amount_minor": full // 2, "reason_code": "duplicate_charge",
    })
    assert partial.status_code == 201, partial.text
    refund = partial.json()
    target = path + "/" + refund["id"] + "/approve"
    headers = {"If-Match": '"1"'}
    set_session_mfa(env, "manager_a", fresh=True)
    assert env.call("POST", target, "manager_a", headers=headers).status_code == 403
    set_session_mfa(env, "accountant_a", fresh=False)
    assert env.call("POST", target, "accountant_a", headers=headers).status_code == 403
    set_session_mfa(env, "accountant_a", fresh=True)
    done = env.call("POST", target, "accountant_a", headers=headers)
    assert done.status_code == 200, done.text
    assert done.json()["state"] == "settled"
    assert done.json()["original_receipt_no"] == receipt
    excessive = env.call("POST", path, "manager_a", data={
        "checkout_id": checkout["id"], "amount_minor": full, "reason_code": "duplicate_charge",
    })
    assert excessive.status_code == 409, excessive.text


def test_competing_refunds_reserve_the_capture_once(finance_env):
    env, branch, day = finance_env
    checkout = open_checkout(env, branch, create_hold(env, branch, day))
    simulate(env, checkout, "captured")
    assert env.call("POST", "/me/payments/" + checkout["id"] + "/confirm", "patient_p").status_code == 200
    path = branch["path"] + "/refunds"

    def request(actor):
        return env.call("POST", path, actor, data={
            "checkout_id": checkout["id"], "amount_minor": checkout["amount_minor"] * 3 // 4,
            "reason_code": "approved_adjustment",
        }).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(request, ("receptionist_a", "manager_a")))
    assert sorted(outcomes) == [201, 409]


def test_compensation_balance_lock_10000_minus_3000_settled_minus_2000_reserved_refuses_5001(finance_env):
    env, branch, day = finance_env
    hold = create_hold(env, branch, day)
    checkout = open_checkout(env, branch, hold, key="comp_lock_checkout")
    assert checkout["amount_minor"] == 10000
    simulate(env, checkout, "captured")
    confirmed = env.call("POST", "/me/payments/" + checkout["id"] + "/confirm", "patient_p")
    assert confirmed.status_code == 200, confirmed.text
    receipt = confirmed.json()["receipt_no"]
    path = branch["path"] + "/refunds"

    # 1. Request and settle 3,000 minor units
    r1 = env.call("POST", path, "manager_a", key="comp_3000", data={
        "checkout_id": checkout["id"], "amount_minor": 3000, "reason_code": "approved_adjustment",
    })
    assert r1.status_code == 201, r1.text
    set_session_mfa(env, "receptionist_a", fresh=True)
    assert env.call("POST", f"{path}/{r1.json()['id']}/approve", "receptionist_a",
                    headers={"If-Match": '"1"'}).status_code == 403
    set_session_mfa(env, "accountant_a", fresh=True)
    settled_r1 = env.call("POST", f"{path}/{r1.json()['id']}/approve", "accountant_a",
                          headers={"If-Match": '"1"'})
    assert settled_r1.status_code == 200, settled_r1.text
    assert settled_r1.json()["state"] == "settled"
    assert settled_r1.json()["original_receipt_no"] == receipt

    # 2. Reserve 2,000 minor units (unapproved/pending)
    r2 = env.call("POST", path, "manager_a", key="comp_2000", data={
        "checkout_id": checkout["id"], "amount_minor": 2000, "reason_code": "cancellation",
    })
    assert r2.status_code == 201, r2.text

    # 3. Competing 5,001 request must be refused (10,000 - 3,000 settled - 2,000 reserved = 5,000 available)
    too_large = env.call("POST", path, "receptionist_a", key="comp_5001", data={
        "checkout_id": checkout["id"], "amount_minor": 5001, "reason_code": "approved_adjustment",
    })
    assert too_large.status_code == 409, too_large.text
    assert too_large.json()["error"]["code"] == "over_refund"

    # 4. Exact remaining 5,000 request succeeds and leaves 0 refundable
    r3 = env.call("POST", path, "receptionist_a", key="comp_5000", data={
        "checkout_id": checkout["id"], "amount_minor": 5000, "reason_code": "approved_adjustment",
    })
    assert r3.status_code == 201, r3.text
    settled_r2 = env.call("POST", f"{path}/{r2.json()['id']}/approve", "accountant_a",
                          headers={"If-Match": '"1"'})
    settled_r3 = env.call("POST", f"{path}/{r3.json()['id']}/approve", "accountant_a",
                          headers={"If-Match": '"1"'})
    assert settled_r2.status_code == 200 and settled_r3.status_code == 200
    assert settled_r2.json()["original_receipt_no"] == receipt
    assert settled_r3.json()["original_receipt_no"] == receipt

    # 5. Any further refund (1 minor unit) is refused
    zero_left = env.call("POST", path, "manager_a", key="comp_1", data={
        "checkout_id": checkout["id"], "amount_minor": 1, "reason_code": "duplicate_charge",
    })
    assert zero_left.status_code == 409, zero_left.text


def test_late_capture_review_refund_clears_exception(finance_env):
    env, branch, day = finance_env
    hold = create_hold(env, branch, day)
    checkout = open_checkout(env, branch, hold, key="late_refund_checkout")
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE appointments SET hold_expires_at=clock_timestamp()-interval '1 minute' WHERE id=:id"),
                   {"id": hold["id"]})
    assert simulate(env, checkout, "captured")["state"] == "review"
    path = branch["path"] + "/refunds"
    req = env.call("POST", path, "manager_a", key="late_refund_req", data={
        "checkout_id": checkout["id"], "amount_minor": checkout["amount_minor"], "reason_code": "expired_hold",
    })
    assert req.status_code == 201, req.text
    set_session_mfa(env, "accountant_a", fresh=True)
    settled = env.call("POST", f"{path}/{req.json()['id']}/approve", "accountant_a", headers={"If-Match": '"1"'})
    assert settled.status_code == 200, settled.text
    assert settled.json()["state"] == "settled"
    report = env.call("GET", branch["path"] + "/settlements", "accountant_a")
    assert report.status_code == 200, report.text
    assert report.json()["refunded_minor"] == checkout["amount_minor"]
    assert report.json()["exceptions"] == []
