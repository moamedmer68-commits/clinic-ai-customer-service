"""Opt-in transactional appointment store. CSV remains an explicit legacy/demo path."""
from datetime import datetime, timedelta
from functools import lru_cache

from sqlalchemy import (CheckConstraint, Column, DateTime, Integer, MetaData, String,
                        Table, create_engine, insert, select, update, func)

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
def engine_for(url: str):
    return create_engine(url, pool_pre_ping=True)


def initialize(engine):
    metadata.create_all(engine)


def import_initial_slots(engine, rows):
    """One-time import; refuse to replace any existing schedule."""
    with engine.begin() as conn:
        if conn.scalar(select(func.count()).select_from(slots)):
            raise ValueError("Appointment store is not empty")
        if not rows:
            raise ValueError("Appointment import is empty")
        conn.execute(insert(slots), rows)


def available(engine, day, column, value):
    start = datetime.strptime(day, "%d-%m-%Y")
    with engine.connect() as conn:
        return conn.execute(select(slots.c.starts_at, slots.c.doctor_name, slots.c.specialization)
                            .where(slots.c.starts_at >= start, slots.c.starts_at < start + timedelta(days=1),
                                   slots.c.patient_id.is_(None), column == value)
                            .order_by(slots.c.doctor_name, slots.c.starts_at)).all()


def _slot(doctor, when):
    return (slots.c.doctor_name == doctor, slots.c.starts_at == datetime.strptime(when, "%d-%m-%Y %H:%M"))


def book(engine, doctor, when, patient):
    with engine.begin() as conn:
        result = conn.execute(update(slots).where(*_slot(doctor, when), slots.c.patient_id.is_(None))
                              .values(patient_id=patient))
        return result.rowcount == 1


def cancel(engine, doctor, when, patient):
    with engine.begin() as conn:
        result = conn.execute(update(slots).where(*_slot(doctor, when), slots.c.patient_id == patient)
                              .values(patient_id=None))
        return result.rowcount == 1


class _MoveRejected(Exception):
    pass


def reschedule(engine, doctor, old, new, patient):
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
