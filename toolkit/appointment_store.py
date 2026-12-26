"""Opt-in transactional appointment store. CSV remains an explicit legacy/demo path."""
from __future__ import annotations

from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any, Literal, Sequence

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    func,
    insert,
    select,
    update,
)
from sqlalchemy.engine import Engine, Row

metadata = MetaData()
slots = Table(
    "appointment_slots", metadata,
    Column("doctor_name", String(80), primary_key=True),
    Column("starts_at", DateTime(timezone=False), primary_key=True),
    Column("specialization", String(40), nullable=False),
    Column("patient_id", Integer, nullable=True),
    CheckConstraint("patient_id IS NULL OR patient_id BETWEEN 1000000 AND 99999999",
                    name="valid_appointment_patient"),
)


@lru_cache(maxsize=4)
def engine_for(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True)


def initialize(engine: Engine) -> None:
    metadata.create_all(engine)


def import_initial_slots(engine: Engine, rows: Sequence[dict[str, Any]]) -> None:
    """One-time import; refuse to replace any existing schedule."""
    with engine.begin() as conn:
        if conn.scalar(select(func.count()).select_from(slots)):
            raise ValueError("Appointment store is not empty")
        if not rows:
            raise ValueError("Appointment import is empty")
        conn.execute(insert(slots), rows)


def available(engine: Engine, day: str, column: Any, value: str) -> Sequence[Row[Any]]:
    start = datetime.strptime(day, "%d-%m-%Y")
    with engine.connect() as conn:
        return conn.execute(select(slots.c.starts_at, slots.c.doctor_name, slots.c.specialization)
                            .where(slots.c.starts_at >= start, slots.c.starts_at < start + timedelta(days=1),
                                   slots.c.patient_id.is_(None), column == value)
                            .order_by(slots.c.doctor_name, slots.c.starts_at)).all()


def _slot(doctor: str, when: str) -> tuple[Any, Any]:
    return (slots.c.doctor_name == doctor, slots.c.starts_at == datetime.strptime(when, "%d-%m-%Y %H:%M"))


def book(engine: Engine, doctor: str, when: str, patient: int) -> bool:
    with engine.begin() as conn:
        result = conn.execute(update(slots).where(*_slot(doctor, when), slots.c.patient_id.is_(None))
                              .values(patient_id=patient))
        return result.rowcount == 1


def cancel(engine: Engine, doctor: str, when: str, patient: int) -> bool:
    with engine.begin() as conn:
        result = conn.execute(update(slots).where(*_slot(doctor, when), slots.c.patient_id == patient)
                              .values(patient_id=None))
        return result.rowcount == 1


class _MoveRejected(Exception):
    pass


def reschedule(engine: Engine, doctor: str, old: str, new: str, patient: int) -> Literal["success", "missing", "unavailable"]:
    if old == new:
        return "unavailable"
    try:
        with engine.begin() as conn:
            released = conn.execute(update(slots).where(*_slot(doctor, old), slots.c.patient_id == patient)
                                    .values(patient_id=None))
            if released.rowcount != 1:
                return "missing"
            reserved = conn.execute(update(slots).where(*_slot(doctor, new), slots.c.patient_id.is_(None))
                                    .values(patient_id=patient))
            if reserved.rowcount != 1:
                raise _MoveRejected()
    except _MoveRejected:
        return "unavailable"  # The context manager rolls back the release.
    return "success"
