"""Explicit operator-only staff provisioning; passwords are never command arguments."""
import argparse
import getpass
import os
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
from patient_accounts import make_engine
from security_controls import initialize_security_tables, security_session_factory
from support import staff_auth


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create", "disable"])
    parser.add_argument("username")
    parser.add_argument("--role", choices=sorted(staff_auth.ROLES))
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    url = os.getenv("PATIENT_DATABASE_URL", "").strip()
    if not url:
        raise SystemExit("Explicit PATIENT_DATABASE_URL required")
    if args.action == "create":
        if not args.role or not sys.stdin.isatty():
            raise SystemExit("Role and interactive terminal required")
        password = getpass.getpass("Staff password: ")
        if password != getpass.getpass("Confirm password: "):
            raise SystemExit("Passwords do not match")
    engine = make_engine(url)
    try:
        initialize_security_tables(engine)
        with security_session_factory(engine)() as db:
            if args.action == "create":
                staff_auth.provision(db, args.username, password, args.role)
                print("STAFF_CREATED")
            elif staff_auth.disable(db, args.username):
                print("STAFF_DISABLED")
            else:
                raise ValueError("Unknown staff account")
    except Exception as exc:
        print("STAFF_OPERATION_FAILED", type(exc).__name__)
        return 1
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
