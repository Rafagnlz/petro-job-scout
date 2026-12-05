"""The dashboard: what the agent found, what is ready, what needs a follow-up.

Two ways to see it, same rendering code:
- ``write_dashboard(tracker)``: a static HTML snapshot (read-only), refreshed after every daily run.
- ``serve(tracker)``: a tiny local server (``python -m job_scout.tracker.dashboard``) where the
  buttons work: "Aplicar" opens the job and records it as applied, "Descartar", status changes,
  "Ya hice seguimiento". It listens only on 127.0.0.1 and every change needs a per-session token,
  so another website open in the browser cannot write to the tracker.
"""

from __future__ import annotations

import json
import secrets
import webbrowser
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from job_scout.tracker.store import STATUSES, Tracker, safe_url

OUT_PATH = Path(__file__).resolve().parents[3] / "data" / "tracker" / "dashboard.html"
PORT = 8792
FOLLOWUP_DAYS = 10

_CSS = """
:root{--bg:#f4f6f8;--card:#fff;--ink:#17202a;--mute:#667085;--line:#e4e7ec;--brand:#0f5f5a;--warn:#b45309;--warnbg:#fef3c7;--bad:#b42318;--good:#067647}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{background:var(--brand);color:#fff;padding:16px 24px}header h1{margin:0;font-size:20px}header p{margin:2px 0 0;opacity:.85;font-size:13px}
main{max-width:1100px;margin:0 auto;padding:20px}.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));margin-bottom:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-bottom:14px}.stat{margin:0}.stat b{display:block;font-size:28px;line-height:1.1}.stat span{color:var(--mute);font-size:13px}
h2{font-size:16px;margin:0 0 10px}.muted{color:var(--mute);font-size:13px}.alert{background:var(--warnbg);border-color:#f3d98b}.alert h2{color:var(--warn)}.fail{background:#fee4e2;border-color:#fda29b}.fail h2{color:var(--bad)}
.job{border-top:1px solid var(--line);padding:12px 0;display:flex;gap:14px;flex-wrap:wrap;justify-content:space-between}.job:first-of-type{border-top:0}
.score{font-weight:700;font-size:18px;min-width:52px;text-align:center;border-radius:10px;padding:4px 8px;background:#e6f4ef;color:var(--good)}.score.mid{background:#fff4d6;color:var(--warn)}
.info{flex:1;min-width:260px}.actions{display:flex;gap:6px;align-items:flex-start;flex-wrap:wrap}.pill{display:inline-block;font-size:11px;padding:1px 8px;border-radius:99px;background:#eef2f6;margin:2px 3px 0 0}
.gap{background:#fff1ef;color:var(--bad)}button,select{font:inherit;border:1px solid var(--line);background:#fff;padding:6px 10px;border-radius:8px;cursor:pointer}
button.primary{background:var(--brand);color:#fff;border-color:var(--brand)}a{color:var(--brand)}.empty{color:var(--mute);padding:8px 0}
"""

_JS = """
const TOKEN=document.body.dataset.token;
async function post(path,body){const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Token':TOKEN},body:JSON.stringify(body)});return r.ok}
async function setStatus(id,status){if(await post('/api/status',{job_id:id,status:status}))location.reload();else alert('No se pudo guardar el cambio.')}
async function apply(id,url){if(url)window.open(url,'_blank','noopener,noreferrer');await setStatus(id,'aplicada')}
async function followup(id){if(await post('/api/followup',{job_id:id}))location.reload()}
document.addEventListener('click',e=>{const b=e.target.closest('[data-act]');if(!b)return;const id=b.dataset.id;
 if(b.dataset.act==='apply')apply(id,b.dataset.url);if(b.dataset.act==='discard')setStatus(id,'descartada');if(b.dataset.act==='followup')followup(id)});
document.addEventListener('change',e=>{const s=e.target.closest('select[data-id]');if(s)setStatus(s.dataset.id,s.value)});
"""

_LABEL = {
    "nueva": "Nueva",
    "preparada": "Lista para revisar",
    "aplicada": "Aplicada",
    "entrevista": "Entrevista",
    "oferta": "Oferta",
    "rechazada": "Rechazada",
    "descartada": "Descartada",
}


def _chips(items: list[str], css: str = "") -> str:
    return "".join(f'<span class="pill {css}">{escape(i)}</span>' for i in items[:8])


def _job_row(app: dict, *, live: bool, buttons: str) -> str:
    score = int(app["fit_score"])
    url = safe_url(app["url"])
    link = (
        f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(app["title"])}</a>'
        if url
        else escape(app["title"])
    )
    pack = f'<div class="muted">📄 CV y carta: <code>{escape(app["pack_dir"])}</code></div>' if app["pack_dir"] else ""
    return (
        f'<div class="job"><div class="score {"mid" if score < 75 else ""}">{score}</div>'
        f'<div class="info"><b>{escape(app["company"])}</b> · {link}<div class="muted">{escape(app["location"])} · {escape(app["source"])}</div>'
        f'<div class="muted">{escape(app["fit_explanation"])}</div>{_chips(app["matched_skills"])}{_chips(app["gaps"], "gap")}{pack}</div>'
        f'<div class="actions">{buttons if live else ""}</div></div>'
    )


def render(tracker: Tracker, *, live: bool = False, token: str = "") -> str:
    apps = tracker.all()
    stats = tracker.stats()
    by = stats["by_status"]
    due = tracker.followups(FOLLOWUP_DAYS)
    last = stats["last_run"]

    def block(title: str, rows: list[str], empty: str, css: str = "") -> str:
        body = "".join(rows) if rows else f'<div class="empty">{escape(empty)}</div>'
        return f'<section class="card {css}"><h2>{escape(title)}</h2>{body}</section>'

    ready = [
        _job_row(
            a,
            live=live,
            buttons=(
                f'<button class="primary" data-act="apply" data-id="{escape(a["job_id"])}" data-url="{escape(safe_url(a["url"]))}">Aplicar ↗</button>'
                f'<button data-act="discard" data-id="{escape(a["job_id"])}">Descartar</button>'
            ),
        )
        for a in apps
        if a["status"] == "preparada"
    ]
    fresh = [
        _job_row(
            a,
            live=live,
            buttons=(
                f'<button class="primary" data-act="apply" data-id="{escape(a["job_id"])}" data-url="{escape(safe_url(a["url"]))}">Aplicar ↗</button>'
                f'<button data-act="discard" data-id="{escape(a["job_id"])}">Descartar</button>'
            ),
        )
        for a in apps
        if a["status"] == "nueva"
    ][:15]
    reminders = [
        _job_row(
            a, live=live, buttons=f'<button data-act="followup" data-id="{escape(a["job_id"])}">Ya hice seguimiento</button>'
        ).replace('<div class="muted">', f'<div class="muted">⏰ Sin respuesta hace {a["days_waiting"]} días · ', 1)
        for a in due
    ]

    def selector(a: dict) -> str:
        opts = "".join(f'<option value="{s}"{" selected" if s == a["status"] else ""}>{_LABEL[s]}</option>' for s in STATUSES)
        return f'<select data-id="{escape(a["job_id"])}">{opts}</select>'

    pipeline = [
        _job_row(a, live=live, buttons=selector(a))
        for a in apps
        if a["status"] in ("aplicada", "entrevista", "oferta", "rechazada")
    ]
    rate = f"{stats['response_rate']}%" if stats["response_rate"] is not None else "—"
    tiles = [
        ("Encontradas", stats["total"]),
        ("Listas para revisar", by["preparada"]),
        ("Aplicadas", stats["applied_total"]),
        ("Entrevistas", by["entrevista"]),
        ("Ofertas", by["oferta"]),
        ("Tasa de respuesta", rate),
    ]
    tiles_html = "".join(f'<div class="card stat"><b>{escape(str(v))}</b><span>{escape(k)}</span></div>' for k, v in tiles)

    if last is None:
        run_card = '<section class="card"><h2>Búsqueda automática</h2><div class="muted">Todavía no se ha ejecutado. Corre <code>make daily</code>.</div></section>'
    elif not last["ok"]:
        run_card = (
            f'<section class="card fail"><h2>⚠️ La última búsqueda falló o vino vacía</h2><div class="muted">{escape(last["at"])}</div>'
            f"<div>{escape(last['message'] or 'Sin detalle.')}</div></section>"
        )
    else:
        run_card = (
            f'<section class="card"><h2>Última búsqueda automática</h2><div class="muted">{escape(last["at"])} · '
            f"{last['fetched']} ofertas revisadas · {last['new_jobs']} nuevas · {last['prepared']} listas con CV y carta</div></section>"
        )

    mode = "" if live else '<p class="muted">Vista de solo lectura. Para usar los botones: <code>make dashboard</code>.</p>'
    return (
        f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>Mi búsqueda de empleo</title><style>{_CSS}</style></head><body data-token="{escape(token)}">'
        f"<header><h1>🧭 Mi búsqueda de empleo</h1><p>El agente busca, puntúa y prepara. Tú revisas y decides dónde aplicar.</p></header><main>{mode}"
        f'<div class="grid">{tiles_html}</div>{run_card}'
        f"{block(f'⏰ Para hacer seguimiento ({len(due)})', reminders, 'Nada pendiente de seguimiento.', 'alert' if due else '')}"
        f"{block('✅ Listas para revisar y aplicar', ready, 'Cuando el agente prepare CV y carta de las mejores ofertas, aparecen aquí.')}"
        f"{block('📬 En proceso', pipeline, 'Aún no has aplicado a ninguna.')}"
        f"{block('🔎 Encontradas (sin preparar)', fresh, 'Sin ofertas nuevas.')}"
        f'<p class="muted">Los puntajes (0-100) son una estimación del agente; el detalle de por qué está en cada oferta. Revisa siempre antes de aplicar.</p>'
        f"</main><script>{_JS if live else ''}</script></body></html>"
    )


def write_dashboard(tracker: Tracker, path: Path = OUT_PATH) -> Path:
    """Write the read-only snapshot (called after every daily run)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(tracker, live=False), encoding="utf-8")
    return path


def make_handler(tracker: Tracker, token: str, port: int):
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:  # keep the console quiet
            return

        def _send(self, code: int, body: bytes, ctype: str = "text/html; charset=utf-8") -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _host_ok(self) -> bool:
            return self.headers.get("Host", "") in allowed_hosts  # blocks DNS-rebinding

        def do_GET(self) -> None:  # noqa: N802
            if not self._host_ok() or self.path not in ("/", "/index.html"):
                return self._send(404, b"not found", "text/plain")
            self._send(200, render(tracker, live=True, token=token).encode("utf-8"))

        def do_POST(self) -> None:  # noqa: N802
            if not self._host_ok() or not secrets.compare_digest(self.headers.get("X-Token", ""), token):
                return self._send(403, b"forbidden", "text/plain")
            try:
                length = min(int(self.headers.get("Content-Length", "0")), 4096)
                data = json.loads(self.rfile.read(length) or b"{}")
                job_id = str(data["job_id"])
            except (ValueError, KeyError):
                return self._send(400, b"bad request", "text/plain")
            if self.path == "/api/status":
                ok = tracker.set_status(job_id, str(data.get("status", "")), "desde el panel")
            elif self.path == "/api/followup":
                tracker.touch_contact(job_id)
                ok = True
            else:
                return self._send(404, b"not found", "text/plain")
            self._send(200 if ok else 400, b"ok" if ok else b"rejected", "text/plain")

    return Handler


def serve(tracker: Tracker | None = None, port: int = PORT, open_browser: bool = True) -> None:
    tracker = tracker or Tracker()
    token = secrets.token_urlsafe(24)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(tracker, token, port))
    print(f"Panel en http://127.0.0.1:{port}  (Ctrl+C para cerrar)")
    if open_browser:
        webbrowser.open(f"http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    serve()
