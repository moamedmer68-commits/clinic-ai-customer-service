from datetime import datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import text

from .test_publication import hours, slots


def test_explicit_closure_clears_offers_and_supports_safe_status_lookup(schedule_env):
    env, (branch, _), day = schedule_env
    path = branch["path"]
    published = env.call("PUT", path + "/hours", branch["owner"], data=hours(branch, day),
                         headers={"If-Match": '"1"'})
    assert published.status_code == 200, published.text
    with env.db.writer.begin() as db:
        for index, status in enumerate(("held", "confirmed", "checked_in", "in_service")):
            begin = datetime.combine(day, time(9), ZoneInfo("Africa/Cairo")) + timedelta(minutes=30 * index)
            db.execute(text("""
                INSERT INTO schedule_fixture_commitments (clinic_id, branch_id, assignment_id, busy_from, busy_until, status)
                VALUES (:clinic, :branch, :assignment, :begin, :end, :status)
            """), dict(clinic=branch["clinic"], branch=branch["branch"], assignment=branch["assignment"],
                         begin=begin, end=begin + timedelta(minutes=25), status=status))
    change = {"kind": "emergency", "reason_code": "operational_closure",
              "starts_local": f"{day}T09:00", "ends_local": f"{day}T12:00"}
    preview = env.call("POST", path + "/exceptions/preview", branch["owner"], data=change)
    assert preview.status_code == 200, preview.text
    assert preview.json()["affected_count"] == 4
    key = uuid4().hex
    result = env.call("POST", path + "/exceptions", branch["owner"], key=key,
                      headers={"If-Match": '"2"'}, data={**change, "preview_id": preview.json()["preview_id"]})
    assert result.status_code == 200, result.text
    assert env.call("GET", slots(branch, day)).json()["items"] == []
    assert len(result.json()["cases"]) == 4
    assert len({case["owner_id"] for case in result.json()["cases"]}) == 1
    outcome = env.call("GET", path + "/exceptions", branch["owner"])
    assert outcome.status_code == 200 and outcome.json()["items"][0]["id"] == result.json()["id"]
    reopened = env.call("POST", path + "/exceptions/" + result.json()["id"] + "/reopen", branch["owner"],
                        data={}, headers={"If-Match": '"3"'})
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["cases"] == result.json()["cases"]
    assert len(env.call("GET", slots(branch, day)).json()["items"]) == 2
