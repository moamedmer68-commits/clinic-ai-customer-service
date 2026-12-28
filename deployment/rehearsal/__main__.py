"""Run a protected, explicitly configured synthetic preview or import."""

import argparse
import json
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError

from deployment.rehearsal.import_batch import BatchError, apply_batch
from deployment.rehearsal.manifest import ManifestError, verify_manifest
from deployment.rehearsal.preview import preview_batch
from deployment.rehearsal.sources import SourceError, read_inventory
from deployment.rehearsal.validate import compile_plan


def private_path(path: str, root: Path) -> Path:
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root) or resolved == root:
        raise ValueError("protected_path_required")
    return resolved


def strict_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("invalid_manifest")
    return result


def read_json(path: Path):
    with path.open(encoding="utf-8") as stream:
        data = stream.read(1_000_001)
    if len(data) > 1_000_000:
        raise ValueError("invalid_manifest")
    return json.loads(data, object_pairs_hook=strict_object)


def run() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--config", required=True, help="Path to protected relative JSON configuration")
    parser.add_argument("--output", required=True, help="New protected relative JSON evidence file")
    parser.add_argument("--locale", choices=("ar", "en"), default="en")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--review-digest")
    arguments = parser.parse_args()
    if arguments.apply != bool(arguments.review_digest):
        parser.error("--apply requires an explicit --review-digest, and preview takes no review digest")

    allowed_root = Path(__file__).resolve().parents[2] / "dev" / "test-artifacts" / "pytest"
    scratch = arguments.scratch.resolve()
    if not scratch.is_relative_to(allowed_root) or scratch == allowed_root:
        parser.error("choose a protected directory under dev/test-artifacts/pytest")

    engines = []
    correlation = uuid4()
    try:
        config = read_json(private_path(arguments.config, scratch))
        output = private_path(arguments.output, scratch)
        if output.exists() or not output.parent.is_dir():
            raise ValueError("protected_path_required")
        with private_path(config["key"], scratch).open("rb") as stream:
            key = bytes.fromhex(stream.read(129).decode("ascii").strip())
        manifest = verify_manifest(read_json(private_path(config["manifest"], scratch)), key)
        mapping = read_json(private_path(config["mapping"], scratch))

        def database(url):
            engine = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 3})
            engines.append(engine)
            return engine

        paths = {source: private_path(path, scratch) for source, path in config["files"].items()}
        if config.get("legacy_databases"):
            if paths.keys() & config["legacy_databases"].keys():
                raise ValueError("invalid_manifest")
            paths.update({source: database(url) for source, url in config["legacy_databases"].items()})
        plan = compile_plan(manifest, read_inventory(manifest, paths), mapping)
        engine, audit = database(config["target_url"]), database(config["audit_url"])
        evidence = (
            apply_batch(engine, audit, plan, arguments.review_digest, request_id=correlation)
            if arguments.apply
            else preview_batch(engine, audit, plan, locale=arguments.locale, request_id=correlation)
        )
        with output.open("x", encoding="utf-8") as stream:
            json.dump(evidence, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        print(f"rehearsal_evidence_recorded correlation={correlation}")
        return 0
    except (ManifestError, SourceError, BatchError, KeyError, OSError, TypeError, ValueError, RuntimeError, SQLAlchemyError):
        print(f"rehearsal_unavailable correlation={correlation}")
        return 1
    finally:
        for engine in engines:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(run())
