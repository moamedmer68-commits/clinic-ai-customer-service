from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from uuid import uuid4

from sqlalchemy import text


def hours(branch, day, opens="09:00", closes="12:00"):
    return {"assignment_id": branch["assignment"], "zone": "Africa/Cairo", "rules": [{
        "weekday": day.isoweekday(), "opens": opens, "closes": closes, "valid_from": day.isoformat(),
    }]}


def slots(branch, day):
    return branch["path"] + "/slots?" + urlencode({
        "service_id": branch["service"], "start_date": day.isoformat(), "end_date": day.isoformat(),
    })


def test_racing_publication_keeps_one_winner_without_foreign_facts(schedule_env):
    env, branches, day = schedule_env

    def publish(branch):
        return env.call("PUT", branch["path"] + "/hours", branch["owner"], data=hours(branch, day),
                        headers={"If-Match": '"1"'})

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(publish, branches))
    assert sorted(response.status_code for response in results) == [200, 409]
    winner, loser = sorted(zip(branches, results), key=lambda pair: pair[1].status_code)
    assert winner[0]["clinic"] not in loser[1].text
    assert winner[0]["branch"] not in loser[1].text
    result = env.call("GET", slots(winner[0], day))
    assert result.status_code == 200, result.text
    assert len(result.json()["items"]) == 6
    assert result.json()["items"][0]["amount_minor"] == 27500
    assert env.call("GET", slots(loser[0], day)).json()["items"] == []


def test_fail_closed_replay_and_public_withdrawal(schedule_env):
    env, (branch, other), day = schedule_env
    path = branch["path"] + "/hours"
    key = uuid4().hex
    data = hours(branch, day)
    headers = {"If-Match": '"1"'}
    first = env.call("PUT", path, branch["owner"], data=data, headers=headers, key=key)
    assert first.status_code == 200, first.text
    assert env.call("PUT", path, branch["owner"], data=data, headers=headers, key=key).json() == first.json()
    assert env.call("PUT", path, branch["owner"], data=data, headers=headers).status_code == 412
    missing = env.call("GET", other["path"] + "/hours", branch["owner"])
    absent = env.call("GET", f"/clinics/{uuid4()}/branches/{uuid4()}/hours", branch["owner"])
    assert missing.status_code == absent.status_code == 404
    assert missing.json()["error"]["code"] == absent.json()["error"]["code"]
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE verifications SET expires_at=clock_timestamp() WHERE branch_id=:branch"),
                   {"branch": branch["branch"]})
    assert env.call("GET", slots(branch, day)).status_code == 404


def test_revoked_grant_denies_next_read_and_audit_failure_blocks_disclosure(schedule_env):
    env, (branch, _), day = schedule_env
    path = branch["path"] + "/hours"
    env.seed_clinic_role("manager_a", branch["clinic"], "clinic_manager", branch["branch"])
    first = env.call("PUT", path, "manager_a", data=hours(branch, day), headers={"If-Match": '"1"'})
    assert first.status_code == 200, first.text
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE user_roles SET revoked_at=clock_timestamp() WHERE user_id=:actor AND branch_id=:branch"),
                   {"actor": env.actors["manager_a"].id, "branch": branch["branch"]})
    assert env.call("GET", path, "manager_a").status_code == 404
    with env.db.writer.begin() as db:
        assert db.scalar(text("SELECT count(*) FROM schedule_audit WHERE result='deny' AND clinic_id IS NULL")) == 1
        db.execute(text("ALTER TABLE schedule_audit ADD CONSTRAINT synthetic_audit_outage CHECK (false) NOT VALID"))
    assert env.call("GET", path, branch["owner"]).status_code == 503
