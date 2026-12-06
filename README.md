# AC Dashboard — Practice (D1)

Minimal static Assetto Corsa practice-lap dashboard. No backend, account, or runtime dependency.

## Run locally (Windows / PowerShell)

From this repository root:

```powershell
py -3 scripts/build_index.py
py -3 -m http.server 8000
```

Open `http://localhost:8000/site/`. Keep the server running while using the dashboard; opening `index.html` directly will not work because browsers block local JSON fetches.

## Add new practice data

Copy the recorder's practice session folder into `data/practice/` while preserving its date / track / session structure. Then rebuild:

```powershell
py -3 scripts/build_index.py
```

Commit and push. The GitHub Actions workflow validates the dataset, creates `index.json`, and deploys the static site to GitHub Pages.

## Current scope

- Practice tab only. Race is deliberately marked as coming later.
- Session filters: date, track, car.
- Best lap, lap count, session count, first-to-latest improvement, lap progression.
- Lap table with deltas and sector times; lap detail panel.
- Compare two laps using speed, throttle, brake, or RPM against distance.
- Telemetry is loaded lazily; optional/missing channels are handled without breaking the page.

## Data handling

The supplied Spa / RSS Formula Hybrid 2026 practice session is included as the initial sample dataset. The dashboard only publishes files committed under `data/`. **GitHub Pages is publicly reachable**; do not push telemetry you want to keep private.

## Validation

```powershell
py -3 scripts/build_index.py
py -3 -m unittest discover -s tests -v
```

The index builder checks JSON parsing, schema version 1, practice/session consistency, duplicate session/lap IDs, required telemetry columns, sample count and row widths, lap times, and a 10 MB per-file ceiling. The recorder's canonical JSON Schema remains the source of truth; copy its schema into this repo and tighten validation when the canonical schema evolves.
