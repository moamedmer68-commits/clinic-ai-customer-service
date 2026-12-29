"""Offline delivery adapter. SQL owns all deduplication, consent, and attempt state."""

from dataclasses import dataclass
from typing import Literal


SimulatedOutcome = Literal["delivered", "rejected", "uncertain", "reconciled", "unresolved"]


@dataclass(frozen=True)
class SimulatedDelivery:
    outcome: SimulatedOutcome = "delivered"
