# ac-dashboard

A static web dashboard for the laps recorded by `ac-recorder`. It is plain HTML, CSS and JavaScript
with no framework and no backend: the data is JSON files in this repository, and publishing is a
`git push`. Practice only for now; Race is marked "soon".

The page shows a summary, lap progression, a sortable lap table with deltas and sector times, and
telemetry charts (speed, throttle, brake, gear, steering, engine) for up to **three laps compared**
over distance, with a shared cursor, live values, and the position on a track map. It works on a phone.

## Run locally

```powershell
. .\scripts\dev.ps1                  # creates .venv, installs requirements, activates it (leading dot!)
python scripts\build_index.py        # validates data\ and writes index.json
python -m http.server 8000           # then open http://localhost:8000/
```

```bash
source scripts/dev.sh                # bash / WSL / Linux
```

Opening `site/index.html` as a file does not work: browsers block `fetch` from `file://`. If PowerShell
blocks the script: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

## Add laps and publish

1. Copy the recorder's session folder(s) from its `data\` into this repo's `data\`, keeping the layout
   `data\practice\<date>\<track>\session_<id>\` (`session.json` and the `lap_*.json` files).
2. `python scripts\build_index.py` — fails with the file name if anything is wrong.
3. `git add data` · `git commit` · `git push`. The workflow runs the tests, validates, and deploys to
   GitHub Pages (Settings → Pages → Source: **GitHub Actions**, once).

`index.json` is generated and not committed.

**Everything under `data\` becomes public.** GitHub Pages sites are public even when the repository
is private (unless your plan offers private Pages). Lap files contain the car, track and driving
inputs; the recorder never stores the player name. Check what you commit.

## How it fits together

```
data/      lap and session files from the recorder (published as they are)
schema/    the recorder's JSON Schemas (copy; the recorder repo is the source of truth)
scripts/   build_index.py (validate + index.json)   dev.ps1 / dev.sh (environment)
site/      index.html  styles.css  app.js  fonts/   (the dashboard itself)
tests/     python -m unittest discover -s tests
```

`build_index.py` checks every file against the schemas, the schema version (1), that laps belong to
their session, unique ids, sample counts and row widths, the required channels and a 10 MB size limit.
It also computes each lap's top speed so the page does not have to download every lap to fill the table.
When the recorder's schema changes, copy its `schema\` folder here.

The page loads `index.json` first and a lap file only when the lap is selected. Fonts (DM Sans, DM Mono,
SIL Open Font License) are served from `site/fonts/`; the page makes no third-party requests.
