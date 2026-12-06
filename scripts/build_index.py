#!/usr/bin/env python3
"""Validate practice lap JSON files and build the static dashboard index."""
from pathlib import Path
import json, sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
MAX_FILE_BYTES = 10 * 1024 * 1024

def load(path):
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f"{path}: exceeds {MAX_FILE_BYTES} byte limit")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"{path}: invalid JSON: {exc}") from exc

def main():
    laps_out, sessions_out = [], []
    lap_ids, session_ids = set(), set()
    for session_file in sorted(DATA.glob("practice/**/session.json")):
        meta = load(session_file)
        s = meta.get("session", {})
        sid = s.get("session_id")
        if not sid or sid in session_ids:
            raise ValueError(f"{session_file}: missing or duplicate session_id {sid!r}")
        session_ids.add(sid)
        session_laps = []
        for lap_file in sorted(session_file.parent.glob("lap_*.json")):
            lap_data = load(lap_file)
            lap = lap_data.get("lap", {})
            sess = lap_data.get("session", {})
            lid = lap.get("lap_id")
            if lap_data.get("schema_version") != 1:
                raise ValueError(f"{lap_file}: unsupported schema_version")
            if sess.get("session_id") != sid or sess.get("type") != "practice":
                raise ValueError(f"{lap_file}: session metadata mismatch")
            if not lid or lid in lap_ids:
                raise ValueError(f"{lap_file}: missing or duplicate lap_id {lid!r}")
            lap_ids.add(lid)
            cols, samples = lap_data.get("columns"), lap_data.get("samples")
            if not isinstance(cols, list) or not isinstance(samples, list):
                raise ValueError(f"{lap_file}: columns and samples must be arrays")
            if lap.get("sample_count") != len(samples) or len(samples) < 2:
                raise ValueError(f"{lap_file}: sample_count does not match samples")
            if any(not isinstance(row, list) or len(row) != len(cols) for row in samples):
                raise ValueError(f"{lap_file}: sample row width does not match columns")
            required = ("elapsed_ms", "distance_m", "speed_kmh")
            if any(c not in cols for c in required):
                raise ValueError(f"{lap_file}: missing required telemetry columns")
            if not isinstance(lap.get("lap_time_ms"), (int, float)) or lap["lap_time_ms"] <= 0:
                raise ValueError(f"{lap_file}: invalid lap_time_ms")
            rel = lap_file.relative_to(ROOT).as_posix()
            item = {
                "lap_id": lid, "file": rel, "number": lap.get("number"),
                "run": lap.get("run"), "lap_time_ms": lap["lap_time_ms"],
                "sector_times_ms": lap.get("sector_times_ms"),
                "sample_count": len(samples), "completed_at": lap.get("completed_at"),
                "validity": lap.get("validity", {}), "session_id": sid,
                "track": s.get("track"), "layout": s.get("layout"),
                "car": s.get("car"), "date": (s.get("started_at") or "")[:10],
            }
            laps_out.append(item)
            session_laps.append(item)
        sessions_out.append({
            "session_id": sid, "type": "practice", "track": s.get("track"),
            "layout": s.get("layout"), "car": s.get("car"),
            "started_at": s.get("started_at"), "file": session_file.relative_to(ROOT).as_posix(),
            "lap_count": len(session_laps),
            "best_lap_ms": min((x["lap_time_ms"] for x in session_laps), default=None),
            "laps": session_laps,
        })
    index = {"schema_version": 1, "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
             "sessions": sessions_out, "laps": laps_out}
    (ROOT / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    print(f"Indexed {len(sessions_out)} practice sessions and {len(laps_out)} laps.")

if __name__ == "__main__":
    try: main()
    except Exception as exc:
        print(f"BUILD FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
