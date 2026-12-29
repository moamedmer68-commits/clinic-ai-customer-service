"""Explicitly invoked fixture for the local receptionist Playwright journey."""

import json
import os
from pathlib import Path
from threading import Thread
from time import monotonic, sleep

import uvicorn


def test_serve_browser_fixture(integrated_reception):
    env, data, _ = integrated_reception
    run_dir = Path(os.environ["CAREDESK_RECEPTION_RUN_DIR"])
    browser_origin = os.environ["CAREDESK_RECEPTION_BROWSER_ORIGIN"]
    for service in (env.app.state.grounded_reception, env.app.state.booking_authority):
        service.trusted_origins |= {browser_origin}

    server = uvicorn.Server(uvicorn.Config(
        env.app, host="127.0.0.1", port=8024, lifespan="off", access_log=False,
    ))
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = monotonic() + 10
        while not server.started and thread.is_alive() and monotonic() < deadline:
            sleep(0.1)
        assert server.started, "Disposable browser API did not start"

        session = {}
        for key, actor_name in (("patient", "patient_p"), ("staff", "owner_b")):
            actor = env.actors[actor_name]
            session[key] = {"token": actor.token, "csrf": actor.csrf}
        session["clinic"] = data["clinic_b"]
        session_path = run_dir / "synthetic-session.json"
        staging_path = session_path.with_suffix(".tmp")
        staging_path.write_text(json.dumps(session), encoding="utf-8")
        staging_path.replace(session_path)

        deadline = monotonic() + 120
        while not (run_dir / "browser-done").exists() and monotonic() < deadline:
            sleep(0.25)
        assert (run_dir / "browser-done").exists(), "Browser timed out before completing the live journey"
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        (run_dir / "synthetic-session.json").unlink(missing_ok=True)
