"""Tracker + dashboard tests: no network, no LLM, no keys."""

import json
import threading
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from http.server import ThreadingHTTPServer

import pytest

from job_scout.graph.schemas import JobPosting, RankedJob
from job_scout.tracker.dashboard import make_handler, render
from job_scout.tracker.store import Tracker


def ranked(job_id="j1", score=82, title="Reservoir Engineer", company="Acme Energy", url="https://example.com/job/1"):
    job = JobPosting(job_id=job_id, title=title, company=company, location="Bogotá", url=url, source="remotive")
    return RankedJob(job=job, fit_score=score, fit_explanation="Buen encaje", matched_skills=["Petrel"], gaps=["PMP"])


@pytest.fixture
def tracker(tmp_path):
    return Tracker(tmp_path / "t.db")


def test_new_job_is_recorded_once(tracker):
    assert tracker.upsert_ranked(ranked()) is True
    assert tracker.upsert_ranked(ranked(score=90)) is False  # found again: not "new"
    apps = tracker.all()
    assert len(apps) == 1 and apps[0]["fit_score"] == 90 and apps[0]["status"] == "nueva"


def test_refind_never_resets_progress(tracker):
    tracker.upsert_ranked(ranked())
    tracker.set_status("j1", "aplicada")
    tracker.upsert_ranked(ranked(score=40))
    app = tracker.all()[0]
    assert app["status"] == "aplicada" and app["fit_score"] == 82


def test_invalid_status_or_id_is_rejected(tracker):
    tracker.upsert_ranked(ranked())
    assert tracker.set_status("j1", "hackeada") is False
    assert tracker.set_status("nope", "aplicada") is False


def test_followups_only_for_applied_and_waiting(tracker):
    tracker.upsert_ranked(ranked("a"))
    tracker.upsert_ranked(ranked("b"))
    tracker.set_status("a", "aplicada")
    assert tracker.followups(10) == []  # just applied
    future = datetime.now(UTC) + timedelta(days=11)
    due = tracker.followups(10, now=future)
    assert [d["job_id"] for d in due] == ["a"] and due[0]["days_waiting"] >= 10
    tracker.touch_contact("a")
    assert tracker.followups(10, now=datetime.now(UTC) + timedelta(days=3)) == []


def test_stats_response_rate(tracker):
    for i in range(4):
        tracker.upsert_ranked(ranked(f"j{i}"))
        tracker.set_status(f"j{i}", "aplicada")
    tracker.set_status("j0", "entrevista")
    stats = tracker.stats()
    assert stats["applied_total"] == 4 and stats["response_rate"] == 25


def test_unsafe_url_is_not_stored(tracker):
    tracker.upsert_ranked(ranked(url="javascript:alert(1)"))
    assert tracker.all()[0]["url"] == ""


def test_render_escapes_html(tracker):
    tracker.upsert_ranked(ranked(title="<script>alert(1)</script>", company="<img src=x onerror=1>"))
    page = render(tracker)
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page
    assert "<img src=x" not in page


def test_failed_run_is_visible_not_silent(tracker):
    tracker.log_run(focus="x", fetched=0, new_jobs=0, prepared=0, ok=False, message="sin clave de API")
    assert "falló" in render(tracker) and "sin clave de API" in render(tracker)


@pytest.fixture
def server(tracker):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), lambda *a, **k: None)
    port = srv.server_address[1]
    srv.RequestHandlerClass = make_handler(tracker, "tok", port)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield port
    srv.shutdown()
    srv.server_close()


def _post(port, path, body, token="tok"):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(body).encode(),
        method="POST",
        headers={"Content-Type": "application/json", "X-Token": token},
    )
    try:
        return urllib.request.urlopen(req).status
    except urllib.error.HTTPError as e:
        return e.code


def test_server_requires_token_and_applies_status(tracker, server):
    tracker.upsert_ranked(ranked())
    assert _post(server, "/api/status", {"job_id": "j1", "status": "aplicada"}, token="wrong") == 403
    assert tracker.all()[0]["status"] == "nueva"
    assert _post(server, "/api/status", {"job_id": "j1", "status": "aplicada"}) == 200
    assert tracker.all()[0]["status"] == "aplicada"
    assert _post(server, "/api/status", {"job_id": "j1", "status": "zzz"}) == 400
