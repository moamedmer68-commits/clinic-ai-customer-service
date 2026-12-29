def test_reception_journey_with_governed_support(integrated_reception):
    env, data, _ = integrated_reception
    clinics = env.call("GET", "/directory/clinics?q=Maadi")
    assert clinics.status_code == 200, clinics.text
    clinic = next(item for item in clinics.json()["items"] if item["id"] == data["clinic_b"])
    branch_id = data["branch_b1"]
    assert branch_id in {branch["id"] for branch in clinic["branches"]}

    path = f"/clinics/{clinic['id']}"
    started = env.call("POST", path + "/conversations", "patient_p", data={"branch_id": branch_id, "locale": "en-EG"})
    assert started.status_code == 201, started.text
    conversation = started.json()["conversation"]
    thread = path + f"/conversations/{conversation['id']}"

    slots = env.call(
        "POST", thread + "/messages", "patient_p",
        data={"body": "Show available slots for Dr. Sara tomorrow", "client_ref": "journey-availability"},
        headers={"If-Match": f'"{conversation["version"]}"'},
    )
    assert slots.status_code == 200, slots.text
    availability = slots.json()
    slot = next(candidate for candidate in availability["candidates"] if candidate.get("slot_id"))
    assert slot["doctor_id"] == data["b1_shared"]["doctor_id"]
    assert slot["branch_id"] == branch_id

    staged = env.call(
        "POST", thread + "/messages", "patient_p",
        data={"body": "Book this slot", "client_ref": "journey-stage", "selected_slot_id": slot["slot_id"]},
        headers={"If-Match": f'"{availability["conversation"]["version"]}"'},
    )
    assert staged.status_code == 200, staged.text
    action = staged.json()["pending_action"]
    assert action["quote"]["amount_minor"] == 40000
    assert env.call("GET", "/me/appointments", "patient_p").json()["items"] == []

    confirmed = env.call(
        "POST", path + f"/branches/{branch_id}/actions/{action['id']}/decision", "patient_p",
        data={"decision": "confirm", "conversation_version": action["conversation_version"]},
        headers={"If-Match": f'"{action["expected_version"]}"'}, key="integrated-journey-confirm",
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["outcome"] == "executed"
    reference = confirmed.json()["action"]["outcome_ref"]
    assert reference.startswith("CD-")
    visits = env.call("GET", "/me/appointments", "patient_p")
    assert visits.status_code == 200, visits.text
    assert reference in visits.text

    handed_off = env.call(
        "POST", thread + "/handoff", "patient_p",
        data={"summary": "Synthetic administrative booking follow-up", "branch_id": branch_id, "trigger": "human_requested"},
    )
    assert handed_off.status_code == 201, handed_off.text
    case_ref = handed_off.json()["case_reference"]
    cases = env.call("GET", f"/support/cases?clinic_id={clinic['id']}&branch_id={branch_id}", "owner_b")
    assert cases.status_code == 200, cases.text
    assert case_ref in cases.text

    queue = env.call("GET", path + "/handoffs", "owner_b")
    assert queue.status_code == 200, queue.text
    ticket = next(row for row in queue.json()["items"] if row["public_reference"] == case_ref)
    assert ticket["status"] == "pending"
    acknowledged = env.call(
        "POST", path + f"/handoffs/{ticket['id']}/acknowledge", "owner_b",
        data={"status": "acknowledged"}, headers={"If-Match": f'"{ticket["version"]}"'},
    )
    assert acknowledged.status_code == 200, acknowledged.text
    assert acknowledged.json()["ticket"]["status"] == "acknowledged"
