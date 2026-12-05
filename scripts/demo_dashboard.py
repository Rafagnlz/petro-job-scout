"""Open the dashboard with made-up sample data (a throwaway database, never the real tracker).

uv run python scripts/demo_dashboard.py
"""

import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

from job_scout.graph.schemas import JobPosting, RankedJob
from job_scout.tracker.dashboard import serve
from job_scout.tracker.store import Tracker

SAMPLE = [
    ("Reservoir Engineer", "Ejemplo Energy A", "Bogotá", 91, "preparada", ["Petrel", "Simulación de yacimientos"], []),
    ("Production Engineer", "Ejemplo Oil B", "Remote", 84, "preparada", ["Producción", "Análisis de fallas"], ["PMP"]),
    ("Project Manager, Energy", "Ejemplo Services C", "Medellín", 77, "nueva", ["Gestión de proyectos"], ["Inglés C1"]),
    ("HSE Consultant", "Ejemplo Consulting D", "Remote", 66, "nueva", ["Análisis de riesgos"], ["NEBOSH"]),
    ("Drilling Engineer", "Ejemplo Drilling E", "Neiva", 88, "aplicada", ["Perforación"], []),
    ("Petrophysicist", "Ejemplo Logging F", "Bogotá", 80, "entrevista", ["Petrofísica"], []),
]


def main() -> None:
    tmp = Path(tempfile.mkdtemp()) / "demo.db"
    tracker = Tracker(tmp)
    for i, (title, company, loc, score, status, ok, gaps) in enumerate(SAMPLE):
        job = JobPosting(
            job_id=f"demo-{i}", title=title, company=company, location=loc, url="https://example.com", source="cache"
        )
        tracker.upsert_ranked(
            RankedJob(
                job=job, fit_score=score, fit_explanation="Dato de ejemplo (no es una oferta real).", matched_skills=ok, gaps=gaps
            )
        )
        if status != "nueva":
            tracker.set_status(job.job_id, status, "demo")
    # make the 'aplicada' one old enough to trigger the follow-up reminder
    old = (datetime.now(UTC) - timedelta(days=14)).isoformat(timespec="seconds")
    with tracker._conn() as conn:  # noqa: SLF001 - demo only
        conn.execute("UPDATE applications SET last_contact=?, updated_at=? WHERE job_id='demo-4'", (old, old))
    tracker.log_run(focus="demo", fetched=42, new_jobs=6, prepared=2, ok=True)
    serve(tracker, port=8793, open_browser=False)


if __name__ == "__main__":
    main()
