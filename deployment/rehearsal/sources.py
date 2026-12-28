"""Read explicit synthetic source snapshots without legacy application side effects."""

import csv
import hashlib
import io
import sqlite3
from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from deployment.rehearsal.manifest import Manifest, Source, digest_document


CSV_COLUMNS = {"doctor_name", "specialization", "date_slot", "is_available", "patient_to_attend"}
SQL_SOURCES = {
    "appointment_slots": ("appointment_slots", ("doctor_name", "specialization", "starts_at", "patient_id"), "doctor_name, starts_at"),
    "patient_accounts": ("patient_accounts", ("id", "full_name", "email", "phone", "status", "patient_id"), "id"),
    "pending_actions": ("pending_appointment_actions", ("action_id", "status", "expires_at"), "action_id"),
}
MAX_SNAPSHOT_SIZE = 32 * 1024 * 1024
MAX_ROWS = 50_000


class SourceError(ValueError):
    pass


@dataclass(frozen=True)
class LegacyRow:
    source: Source
    key: str
    values: dict

    @property
    def digest(self) -> str:
        return digest_document(self.values)


def file_digest(path: Path) -> str:
    with path.open("rb") as stream:
        if path.stat().st_size > MAX_SNAPSHOT_SIZE:
            raise SourceError("source_unavailable")
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_csv(source: Source, path: Path) -> tuple[LegacyRow, ...]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        content = stream.read(MAX_SNAPSHOT_SIZE + 1)
    if len(content) > MAX_SNAPSHOT_SIZE:
        raise SourceError("source_unavailable")
    reader = csv.reader(io.StringIO(content, newline=""), strict=True)
    header = next(reader, [])
    if set(header) != CSV_COLUMNS or len(header) != len(CSV_COLUMNS):
        raise SourceError("source_unavailable")
    rows = []
    while len(rows) <= MAX_ROWS:
        line = reader.line_num + 1
        values = next(reader, None)
        if values is None:
            return tuple(rows)
        if len(values) != len(header):
            raise SourceError("source_unavailable")
        rows.append(LegacyRow(source, str(line), dict(zip(header, values, strict=True))))
    raise SourceError("source_unavailable")


def sql_rows(source: Source, rows, fields: tuple[str, ...]) -> tuple[LegacyRow, ...]:
    result = []
    for record in rows:
        if len(result) >= MAX_ROWS:
            raise SourceError("source_unavailable")
        values = dict(zip(fields, record, strict=True))
        if source.relation == "appointment_slots":
            starts = values["starts_at"]
            if isinstance(starts, datetime):
                values["starts_at"] = starts.isoformat(sep=" ")
            source_key = f"{values['doctor_name']}|{values['starts_at']}"
        elif source.relation == "patient_accounts":
            source_key = str(values["id"])
        else:
            source_key = str(values.pop("action_id"))
        result.append(LegacyRow(source, source_key, values))
    return tuple(result)


def read_sqlite(source: Source, path: Path) -> tuple[LegacyRow, ...]:
    if any(path.with_name(path.name + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise SourceError("source_unavailable")
    name, fields, order = SQL_SOURCES[source.relation]
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro&immutable=1", uri=True)) as connection:
        connection.execute("PRAGMA trusted_schema = OFF")
        connection.execute("PRAGMA query_only = ON")
        cursor = connection.execute(f"SELECT {', '.join(fields)} FROM {name} ORDER BY {order}")
        return sql_rows(source, cursor, fields)


def postgres_digest(rows: tuple[LegacyRow, ...]) -> str:
    return digest_document([[row.key, row.values] for row in rows])


def read_legacy_postgres(source: Source, engine: Engine) -> tuple[LegacyRow, ...]:
    url = engine.url
    if (
        url.drivername != "postgresql+psycopg" or url.host != "caredesk-002-pg"
        or url.port not in (None, 5432) or url.database != "caredesk_002_legacy"
        or url.username != "rehearsal_legacy_reader" or url.query
    ):
        raise SourceError("source_unavailable")
    name, fields, order = SQL_SOURCES[source.relation]
    with engine.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        version, marker, safe = connection.exec_driver_sql("""
            SELECT current_setting('server_version_num')::int, current_setting('caredesk.rehearsal', true),
                NOT (rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls OR rolinherit)
            FROM pg_roles WHERE rolname = current_user AND current_user = 'rehearsal_legacy_reader'
                AND current_database() = 'caredesk_002_legacy'
        """).one()
        if not 160000 <= version < 170000 or marker != "synthetic-002" or not safe:
            raise SourceError("source_unavailable")
        records = connection.exec_driver_sql(f"SELECT {', '.join(fields)} FROM public.{name} ORDER BY {order}")
        return sql_rows(source, records, fields)


def read_source(source: Source, item: Path | Engine) -> tuple[LegacyRow, ...]:
    try:
        if source.backend == "postgresql" and isinstance(item, Engine):
            rows = read_legacy_postgres(source, item)
            digest = postgres_digest(rows)
        elif isinstance(item, Path) and source.backend in {"csv", "sqlite"}:
            if not item.is_file() or file_digest(item) != source.digest:
                raise SourceError("source_changed")
            rows = read_csv(source, item) if source.backend == "csv" else read_sqlite(source, item)
            digest = file_digest(item)
        else:
            raise SourceError("source_unavailable")
        if digest != source.digest:
            raise SourceError("source_changed")
        return rows
    except (OSError, csv.Error, UnicodeError, sqlite3.Error, SQLAlchemyError, KeyError) as error:
        raise SourceError("source_unavailable") from error


def read_inventory(manifest: Manifest, inputs: Mapping[str, Path | Engine]) -> tuple[LegacyRow, ...]:
    if set(inputs) != {source.id for source in manifest.sources}:
        raise SourceError("source_unavailable")
    return tuple(row for source in manifest.sources for row in read_source(source, inputs[source.id]))
