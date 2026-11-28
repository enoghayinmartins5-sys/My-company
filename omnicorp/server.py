"""
HTTP surface so the company can be installed into anything: an IDE plugin, a
chat agent, a shell script, another AI. JSON in, JSON out, CORS open, no deps.

    omnicorp serve --port 8020

    GET  /health              liveness + backend
    GET  /census              headcount, divisions, professions, memory
    GET  /metrics             live counters
    GET  /audit               invariant self-audit
    GET  /roles?q=rag         profession routing
    GET  /tools               tool schema for agent frameworks
    POST /think               {"agent_id": 123, "task": "..."}
    POST /project             {"brief": "...", "size": 9}
    POST /learn               {"steps": 5}
    GET  /                    small live dashboard
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import config
from .backends import resolve_backend
from .company import Company

_COMPANY: Company | None = None
_LOCK = threading.Lock()


def get_company(backend: str | None = None) -> Company:
    global _COMPANY
    with _LOCK:
        if _COMPANY is None:
            _COMPANY = Company(backend=backend or resolve_backend())
        return _COMPANY


DASHBOARD = """<!doctype html><html><head><meta charset="utf-8">
<title>OMNICORP Ω</title>
<style>
:root{color-scheme:dark}body{margin:0;background:#08090d;color:#e6e9f0;
font:14px/1.55 ui-monospace,SFMono-Regular,Menlo,monospace;padding:28px}
h1{font-size:20px;letter-spacing:.14em;margin:0 0 4px}
.sub{color:#7a8397;margin-bottom:22px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}
.card{background:#101219;border:1px solid #1e2230;border-radius:12px;padding:14px 16px}
.k{color:#7a8397;font-size:11px;letter-spacing:.1em;text-transform:uppercase}
.v{font-size:22px;color:#5ee6a8;margin-top:6px}
table{width:100%;border-collapse:collapse;margin-top:18px}
td,th{text-align:left;padding:7px 10px;border-bottom:1px solid #1a1e29;font-size:12.5px}
th{color:#7a8397;font-weight:500;font-size:11px;letter-spacing:.08em}
.bar{height:6px;background:#1a1f2b;border-radius:3px;overflow:hidden}
.bar>i{display:block;height:100%;background:#5ee6a8}
</style></head><body>
<h1>OMNICORP <span style="color:#5ee6a8">Ω</span></h1>
<div class="sub">forty million agents · every digital profession · one hierarchy</div>
<div class="grid" id="cards"></div>
<table><thead><tr><th>check</th><th>result</th><th>detail</th></tr></thead><tbody id="audit"></tbody></table>
<script>
async function j(u){const r=await fetch(u);return r.json()}
(async()=>{
 const c=await j('/census'); const a=await j('/audit');
 const cards=[['employees',c.headcount.toLocaleString()],['divisions',c.divisions],
  ['professions',c.professions],['skills',c.distinct_skills],
  ['genius floor',c.genius_floor],['memory compression',c.memory.compression_ratio+'×'],
  ['physical bytes',c.memory.physical_payload_bytes.toLocaleString()],
  ['backend',c.backend.backend]];
 document.getElementById('cards').innerHTML=cards.map(([k,v])=>
  `<div class="card"><div class="k">${k}</div><div class="v">${v}</div></div>`).join('');
 document.getElementById('audit').innerHTML=a.checks.map(ch=>
  `<tr><td>${ch.check}</td><td style="color:${ch.ok?'#5ee6a8':'#ff6b6b'}">${ch.ok?'PASS':'FAIL'}</td><td style="color:#7a8397">${ch.detail}</td></tr>`).join('');
})();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    server_version = f"OMNICORP/{config.VERSION}"

    def log_message(self, fmt: str, *args) -> None:  # quieter logs
        return

    def _send(self, body: bytes, status: int = 200, ctype: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, status: int = 200) -> None:
        self._send(json.dumps(data, default=str).encode(), status)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._send(b"{}", 204)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = parse_qs(parsed.query)
        company = get_company()
        try:
            if path == "/":
                self._send(DASHBOARD.encode(), 200, "text/html; charset=utf-8")
            elif path == "/health":
                self._json({"ok": True, "version": config.VERSION,
                            "backend": company.backend.describe()})
            elif path == "/census":
                self._json(company.census())
            elif path == "/metrics":
                self._json(company.metrics())
            elif path == "/audit":
                self._json(company.audit())
            elif path == "/tools":
                from .plugins.agent_tool import TOOL_SPEC
                self._json(TOOL_SPEC)
            elif path == "/roles":
                q = (qs.get("q") or [""])[0]
                hits = company.catalog.route(q, limit=int((qs.get("limit") or ["10"])[0])) if q else []
                self._json([{"role": r.name, "slug": r.slug, "division": r.division,
                             "skills": list(r.skills), "score": round(s, 2)} for r, s in hits])
            else:
                self._json({"error": "not found", "paths": [
                    "/", "/health", "/census", "/metrics", "/audit", "/roles?q=",
                    "/tools", "POST /think", "POST /project", "POST /learn"]}, 404)
        except Exception as exc:  # noqa: BLE001
            self._json({"error": str(exc)}, 500)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            self._json({"error": "invalid json"}, 400)
            return

        company = get_company()
        try:
            if path == "/think":
                task = payload.get("task") or payload.get("brief")
                if not task:
                    self._json({"error": "missing task"}, 400)
                    return
                agent_id = int(payload.get("agent_id", 0))
                self._json(company.delegate(task, agent_id))
            elif path == "/project":
                brief = payload.get("brief")
                if not brief:
                    self._json({"error": "missing brief"}, 400)
                    return
                self._json(company.launch_project(
                    brief, size=payload.get("size"), context=payload.get("context", "")))
            elif path == "/learn":
                from .learning import TrainingLoop
                loop = TrainingLoop(company, cohort=int(payload.get("cohort", 6)))
                self._json(loop.run(steps=int(payload.get("steps", 3))))
            else:
                self._json({"error": "not found"}, 404)
        except Exception as exc:  # noqa: BLE001
            self._json({"error": str(exc)}, 500)


def serve(host: str = config.HOST, port: int = config.PORT, backend=None) -> None:
    get_company(backend)
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"OMNICORP Ω listening on http://{host}:{port}  (dashboard at /)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    serve()
