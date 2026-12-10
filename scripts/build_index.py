#!/usr/bin/env python3
"""Validate the practice lap files under data/ and write index.json (what the dashboard loads).

    python scripts/build_index.py

Exit code 0 = ready to publish, 1 = at least one file is wrong (each problem is printed with its path).

Checks: strict JSON, the recorder's JSON Schemas (schema/), schema_version 1, session/lap consistency,
unique session and lap ids, sample count and row widths, required channels, and a size limit.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SCHEMA = ROOT / "schema"
INDEX = ROOT / "index.json"

SUPPORTED_SCHEMA_VERSIONS = {1}
MAX_FILE_BYTES = 10 * 1024 * 1024
REQUIRED_CHANNELS = ("elapsed_ms", "distance_m", "speed_kmh")


class BuildError(Exception):
    """A data file that must be fixed before publishing."""


def _reject_constant(name: str):
    raise ValueError(f"non-standard JSON constant {name}")


def load(path: Path):
    if path.stat().st_size > MAX_FILE_BYTES:
        raise BuildError(f"{path.relative_to(ROOT)}: larger than {MAX_FILE_BYTES // 1024 // 1024} MB")
    try:
        return json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_constant)
    except (OSError, ValueError) as exc:
        raise BuildError(f"{path.relative_to(ROOT)}: invalid JSON: {exc}") from exc


def make_validators(schema_dir: Path) -> dict:
    import jsonschema  # a dependency of the build only (requirements.txt)

    validators = {}
    for name in ("session", "lap"):
        schema = json.loads((schema_dir / f"{name}.schema.json").read_text(encoding="utf-8"))
        cls = jsonschema.validators.validator_for(schema)
        cls.check_schema(schema)
        validators[name] = cls(schema)
    return validators


def check_schema(validator, doc, path: Path) -> None:
    errors = sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path))
    if errors:
        e = errors[0]
        where = "/".join(str(p) for p in e.absolute_path) or "(root)"
        more = f" (+{len(errors) - 1} more)" if len(errors) > 1 else ""
        raise BuildError(f"{path.relative_to(ROOT)}: schema: {where}: {e.message[:160]}{more}")


def check_version(doc, path: Path) -> None:
    version = doc.get("schema_version") if isinstance(doc, dict) else None
    if version not in SUPPORTED_SCHEMA_VERSIONS:
        raise BuildError(f"{path.relative_to(ROOT)}: unsupported schema_version {version!r}")


def lap_entry(lap_file: Path, session: dict, validators: dict) -> dict:
    rel = lap_file.relative_to(ROOT).as_posix()
    doc = load(lap_file)
    check_version(doc, lap_file)
    check_schema(validators["lap"], doc, lap_file)

    lap, columns, samples = doc["lap"], doc["columns"], doc["samples"]
    if doc["session"].get("session_id") != session["session_id"] or doc["session"].get("type") != "practice":
        raise BuildError(f"{rel}: session metadata does not match session.json")
    if lap["sample_count"] != len(samples) or len(samples) < 2:
        raise BuildError(f"{rel}: sample_count does not match the samples")
    if any(len(row) != len(columns) for row in samples):
        raise BuildError(f"{rel}: a sample row is not as wide as columns")
    missing = [c for c in REQUIRED_CHANNELS if c not in columns]
    if missing:
        raise BuildError(f"{rel}: missing required channels {missing}")
    if not isinstance(lap["lap_time_ms"], (int, float)) or lap["lap_time_ms"] <= 0:
        raise BuildError(f"{rel}: invalid lap_time_ms")

    speed = columns.index("speed_kmh")
    speeds = [row[speed] for row in samples if isinstance(row[speed], (int, float))]
    return {
        "lap_id": lap["lap_id"],
        "file": rel,
        "number": lap.get("number"),
        "run": lap.get("run"),
        "lap_time_ms": lap["lap_time_ms"],
        "sector_times_ms": lap.get("sector_times_ms"),
        "sample_count": len(samples),
        "completed_at": lap.get("completed_at"),
        "top_speed_kmh": round(max(speeds), 1) if speeds else None,
        "validity": lap.get("validity", {}),
        "session_id": session["session_id"],
        "track": session["track"],
        "layout": session.get("layout"),
        "car": session["car"],
        "date": (session.get("started_at") or "")[:10],
    }


def build() -> dict:
    validators = make_validators(SCHEMA)
    sessions, laps = [], []
    session_ids: set[str] = set()
    lap_ids: set[str] = set()

    for session_file in sorted(DATA.glob("practice/**/session.json")):
        doc = load(session_file)
        check_version(doc, session_file)
        check_schema(validators["session"], doc, session_file)
        session = doc["session"]
        if session["session_id"] in session_ids:
            raise BuildError(f"{session_file.relative_to(ROOT)}: duplicate session_id {session['session_id']}")
        if session["type"] != "practice":
            raise BuildError(f"{session_file.relative_to(ROOT)}: under practice/ but type is {session['type']!r}")
        session_ids.add(session["session_id"])

        session_laps = []
        for lap_file in sorted(session_file.parent.glob("lap_*.json")):
            entry = lap_entry(lap_file, session, validators)
            if entry["lap_id"] in lap_ids:
                raise BuildError(f"{lap_file.relative_to(ROOT)}: duplicate lap_id {entry['lap_id']}")
            lap_ids.add(entry["lap_id"])
            session_laps.append(entry)

        sessions.append({
            "session_id": session["session_id"], "type": "practice", "track": session["track"],
            "layout": session.get("layout"), "car": session["car"], "started_at": session["started_at"],
            "file": session_file.relative_to(ROOT).as_posix(), "lap_count": len(session_laps),
            "best_lap_ms": min((x["lap_time_ms"] for x in session_laps), default=None),
            "laps": session_laps,
        })
        laps.extend(session_laps)

    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "sessions": sessions,
        "laps": laps,
    }


def main() -> int:
    try:
        index = build()
    except BuildError as exc:
        print(f"BUILD FAILED: {exc}", file=sys.stderr)
        return 1
    INDEX.write_text(json.dumps(index, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Indexed {len(index['sessions'])} practice session(s) and {len(index['laps'])} lap(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
