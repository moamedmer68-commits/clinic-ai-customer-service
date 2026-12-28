from uuid import uuid4

import pytest

from clinic_platform.identity.sessions import IdentityError
from clinic_platform.workplace_grants.service import WorkplaceGrantService
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN


def test_synthetic_download_stream_and_job_recheck_on_the_second_pool(workplace):
    w = workplace
    replica = WorkplaceGrantService(w.db.replica, frozenset({TRUSTED_ORIGIN}))

    def authorize(clinic=w.clinic, branch=w.east):
        return replica.execute("check_access", raw_token=w.staff["dual"].token, request_id=uuid4().hex,
                               clinic_id=clinic, branch_id=branch, permission="roster.read")

    queued = {operation: authorize for operation in ("download", "stream", "job")}
    for checkpoint in queued.values():
        assert checkpoint() == {"allowed": True}
    member, grant = w.grants["dual", w.clinic]
    result = w.call("PATCH", f"{w.members}/{member}", "owner", data={"action": "revoke", "grant_id": str(grant)},
                    headers={"If-Match": '"1"'})
    assert result.status_code == 200, result.json()
    for checkpoint in queued.values():
        with pytest.raises(IdentityError) as error:
            checkpoint()
        assert error.value.code in {"forbidden", "not_found"}
    assert authorize(w.other_clinic, w.other_east) == {"allowed": True}
