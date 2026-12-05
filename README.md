# 🧭 Petro Job Scout

**An AI agent that runs your job search every morning: it searches, scores every opening 0-100, prepares a tailored CV and cover letter for the best ones, and records everything in a tracker by itself. You review and press "Apply". The agent never sends an application for you.**

**ES:** Un agente que busca trabajo cada mañana por ti: busca ofertas, las puntúa de 0 a 100 explicando el encaje y las brechas, prepara CV y carta a la medida de las mejores y **registra todo solo** en un panel con recordatorios de seguimiento. Tú revisas y decides dónde aplicar.

![Flujo](docs/flujo.png)

Built for an engineer looking for oil & gas roles (plan B: project management and root-cause analysis), but the focus is just a file (`data/candidate/focus.json`), so it works for any profession.

## What is new on top of the base project

This repo starts from the MIT-licensed [Observable Job Agent](https://github.com/jamwithai/observable-job-agent) (release `part3.0`: LangGraph agent, ranking, tailoring, fabrication validator, Opik tracing, 140 tests). Its original README is kept in [`docs/UPSTREAM_README.md`](docs/UPSTREAM_README.md). What this project adds (all in `src/job_scout/tracker/`):

| Piece | What it does |
|---|---|
| **Automatic tracker** (`store.py`) | SQLite table nobody types into. Jobs enter as *nueva*, become *preparada* when the agent writes the CV + letter, *aplicada* when you press Apply. Re-finding a job never resets your progress (idempotent upsert); every change is kept in an event log. |
| **Daily run** (`daily.py`) | Search → rank → record → prepare the top matches → refresh the dashboard. One search per *focus* (main roles, then plan B). Caps: at most 3 prepared packs/day (cost control). A failed run is logged and shown in red, never silent. |
| **Dashboard** (`dashboard.py`) | Local page: ready to review, in progress, found, metrics (response rate), and **follow-up reminders** for applications with no answer after 10 days. Buttons work only from `127.0.0.1` with a per-session token. |
| **Claude support** | `SCOUT_MODEL=anthropic:...` with your own `ANTHROPIC_API_KEY`. |
| **Windows installer** | `scripts/install_windows.ps1 [-Schedule]` installs everything and schedules the 7:30 AM run. |

## Where the jobs come from (checked with real searches on 4 Dec 2026)

| Source | Needs | What it gave |
|---|---|---|
| **JSearch** (OpenWeb Ninja; Google-for-Jobs aggregator, so it surfaces postings that originate on LinkedIn, Indeed, company sites, staffing firms…) | API key | **Real oil & gas jobs**: 10 results for "reservoir engineer oil and gas" (remote) and 10 for "ingeniero de petróleos" in Colombia (Manpower, Wood, SierraCol, LHR…). With the English query "petroleum engineer in Colombia" it returned **0**: query language matters (the agent is now told to search in the local language, and `focus.json` uses Spanish roles). |
| **Adzuna** | free key | Implemented; **no data for Colombia** (it is skipped there). Useful for other countries. |
| **Remotive** | none | Works, but it is remote tech jobs: for oil & gas it only adds noise (copywriters, developers); the ranker scores them low and the 50-point floor drops them. |
| Offline cache | none | ~247 sample jobs (mostly tech) so the app runs without keys. |

So: **3 live sources + 1 offline cache; for petroleum, practically one (JSearch)**. Direct access to LinkedIn, Indeed or Upwork is not used (their terms forbid it).

## Install (Windows)

Step-by-step guide for non-technical users (Spanish): **[INSTALAR.md](INSTALAR.md)**.

1. Download this repository (Code → Download ZIP) and unzip it, or `git clone` it.
2. Open PowerShell in that folder and run: `.\scripts\install_windows.ps1 -Schedule`
   It installs [uv](https://docs.astral.sh/uv/) (which brings the right Python), the dependencies, creates `.env` and opens it so **you** paste your `ANTHROPIC_API_KEY` there. No key is ever asked for or stored by the script.
3. Open the app once and upload your CV: `uv run python -m job_scout.app`
4. Edit `data/candidate/focus.json` (the installer copies it from `data/focus.example.json`) with the roles you want.
5. First search: `uv run python -m job_scout.tracker.daily` · Your dashboard: `uv run python -m job_scout.tracker.dashboard`

Optional keys that add sources: `JSEARCH_API_KEY`, `ADZUNA_APP_ID/ADZUNA_APP_KEY` (see `.env.example`). Without them, Remotive (remote jobs) and the offline cache still work.

## Honest limits

- **It does not auto-apply, on purpose.** LinkedIn, Indeed and Upwork forbid automated access in their terms, and sending a CV nobody reviewed to real companies is a bad idea. The agent prepares; you apply.
- **No LinkedIn API for searching jobs** exists for individuals (the job APIs are partner-only). Coverage comes from JSearch/Adzuna/Remotive, which aggregate other sources; how well they cover oil & gas roles in a given country has to be checked with a real search.
- **Cost:** each daily run calls the LLM (search, ranking, up to 3 tailoring runs). It uses *your* API key; set the cap with `--max-prepare`, and a cheaper model for the search step with `SCOUT_FETCH_MODEL`.
- **Not built yet:** automatic detection of replies from your email (interviews/rejections) — today you change the status with one click.
- Personal data (`data/candidate`, `data/tracker`, `data/packs`) is git-ignored.

## Tests

`uv run pytest` → 153 tests (140 from the base project plus 13 for the tracker, daily run and dashboard; no network or keys needed). The daily pipeline is tested with the agent faked out: it checks the wiring (recording, idempotency, cost cap, visible failures), not the LLM.

## License

MIT. Original work © Jam with AI; additions © 2026 Rafael Gonzalez.
