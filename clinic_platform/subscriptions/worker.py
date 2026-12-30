"""Explicit one-batch renewal rehearsal against the marked sandbox database."""

import argparse
import json
import os
from uuid import uuid4

from clinic_platform.billing.sandbox import SandboxAdapter
from clinic_platform.billing.service import BillingError
from clinic_platform.identity.routes import start_account_lifecycle

from .service import SubscriptionService


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outcome", choices=("captured", "failed"), required=True)
    parser.add_argument("--limit", type=int, default=25, choices=range(1, 101), metavar="1..100")
    args = parser.parse_args()
    flags = (
        "ACCOUNT_LIFECYCLE", "CLINIC_DIRECTORY", "DOCTOR_INVENTORY", "BOOKING_AUTHORITY",
        "CLINIC_SHIFT", "SANDBOX_PAYMENTS", "SUBSCRIPTIONS",
    )
    if any(os.getenv(f"{flag}_ENABLED", "").strip().lower() != "true" for flag in flags):
        parser.error("The subscription sandbox and its backend dependencies must be enabled.")
    secret = os.getenv("SANDBOX_PAYMENTS_SIGNING_SECRET", "").strip()
    if len(secret) < 32:
        parser.error("Configure the sandbox signing secret before rehearsing renewals.")
    identity = start_account_lifecycle(None)
    if identity is None:
        parser.error("Configure the restricted disposable account database.")
    try:
        service = SubscriptionService(identity.engine, identity.trusted_origins, SandboxAdapter(secret))
        results = service.run_sandbox_renewals(outcome=args.outcome, limit=args.limit, request_id=str(uuid4()))
        print(json.dumps({"processed": len(results), "statuses": [item["status"] for item in results]}))
    except BillingError as exc:
        parser.exit(1, f"Sandbox renewal failed ({exc.code}).\n")
    finally:
        identity.close()


if __name__ == "__main__":
    main()
