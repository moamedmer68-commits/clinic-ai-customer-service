"""Launch a loopback-only demo, isolated from configured clinic databases and data."""
import argparse
import os
import secrets
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DEMO = ROOT / "runtime-data-demo"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-gemini", action="store_true", help="Enable paid/live Gemini calls for synthetic demo use only.")
    parser.add_argument("--staff-console", action="store_true", help="Enable the isolated local staff console with a dedicated demo key.")
    args = parser.parse_args()
    DEMO.mkdir(exist_ok=True)
    if DEMO.is_symlink() or DEMO.resolve() != DEMO:
        raise RuntimeError("Unsafe demo directory")
    for name in ("clinic_faq_phase25.json", "doctor_availability_phase25.csv"):
        target = DEMO / name
        if target.is_symlink():
            raise RuntimeError("Unsafe demo data path")
        if not target.exists():
            shutil.copyfile(ROOT / "deployment" / "demo_data" / name, target)
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    staff_key = os.getenv("DEMO_STAFF_REVIEW_TOKEN", "").strip() if args.staff_console else ""
    if args.staff_console and len(staff_key) < 24:
        raise SystemExit("Set a dedicated DEMO_STAFF_REVIEW_TOKEN of at least 24 characters in your local environment.")
    if not args.live_gemini:
        os.environ["GEMINI_API_KEY"] = ""
    elif not os.getenv("GEMINI_API_KEY", "").strip():
        raise SystemExit("Configure GEMINI_API_KEY first.")
    for name in ("demo_patient_accounts.sqlite3", "conversations.sqlite3", "handoffs.sqlite3", "pending_actions.sqlite3", "faq_index_gemini_phase25"):
        if (DEMO / name).is_symlink():
            raise RuntimeError("Unsafe demo storage path")
    os.environ.update({
        "PATIENT_DATABASE_URL": "sqlite:///" + (DEMO / "demo_patient_accounts.sqlite3").as_posix(),
        "API_ACCESS_TOKEN": secrets.token_urlsafe(32),
        "STAFF_AUTH_MODE": "legacy",  # Isolated demo does not inherit named staff configuration.
        "STAFF_REVIEW_TOKEN": staff_key,
        "PATIENT_AUTH_REQUIRED": "true",
        "ALLOW_UNAUTHENTICATED_LOCAL_DEV": "false",
        "CHECKPOINT_DB_PATH": str(DEMO / "conversations.sqlite3"),
        "HANDOFF_DB_PATH": str(DEMO / "handoffs.sqlite3"),
        "PENDING_ACTION_DB_PATH": str(DEMO / "pending_actions.sqlite3"),
        "CLINIC_FAQ_PATH": str(DEMO / "clinic_faq_phase25.json"),
        "FAQ_RAG_INDEX_PATH": str(DEMO / "faq_index_gemini_phase25"),
        "APPOINTMENT_DATABASE_URL": "",  # Never inherit a production appointment database.
        "APPOINTMENT_CSV_PATH": str(DEMO / "doctor_availability_phase25.csv"),
    })
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8003)


if __name__ == "__main__":
    main()
