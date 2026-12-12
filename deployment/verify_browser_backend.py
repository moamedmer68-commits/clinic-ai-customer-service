"""Run browser/API acceptance with disposable synthetic storage and no model calls."""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise SystemExit("npm is required")
    with tempfile.TemporaryDirectory(prefix="caredesk-browser-") as tmp:
        path = Path(tmp)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = dict(os.environ)
        env.update({
            "GEMINI_API_KEY": "", "API_ACCESS_TOKEN": "synthetic-browser-test",
            "STAFF_REVIEW_TOKEN": "", "PATIENT_AUTH_REQUIRED": "true",
            "ALLOW_UNAUTHENTICATED_LOCAL_DEV": "false", "APPOINTMENT_DATABASE_URL": "",
            "PATIENT_DATABASE_URL": "sqlite:///" + (path / "accounts.sqlite3").as_posix(),
            "CHECKPOINT_DB_PATH": str(path / "checkpoints.sqlite3"),
            "HANDOFF_DB_PATH": str(path / "handoffs.sqlite3"),
            "PENDING_ACTION_DB_PATH": str(path / "pending.sqlite3"),
            "CLINIC_FAQ_PATH": str(path / "faq.json"),
            "FAQ_RAG_INDEX_PATH": str(path / "faq_index"),
            "APPOINTMENT_CSV_PATH": str(path / "schedule.csv"),
            "CAREDESK_TEST_API_PORT": str(port), "CAREDESK_ISOLATED_BROWSER_TEST": "1",
        })
        api = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app",
                                "--host", "127.0.0.1", "--port", str(port)],
                               cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if api.poll() is not None:
                    raise RuntimeError("Isolated API exited")
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health/live", timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(.25)
            else:
                raise RuntimeError("Isolated API did not start")
            return subprocess.run([npm, "run", "test:ui", "--", "isolated-backend.spec.ts"],
                                  cwd=ROOT / "frontend", env=env, timeout=120).returncode
        finally:
            api.terminate()
            try:
                api.wait(timeout=10)
            except subprocess.TimeoutExpired:
                api.kill()
                api.wait()


if __name__ == "__main__":
    raise SystemExit(main())
