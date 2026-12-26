"""The terminal agent when the server goes away or the input ends: a message, never a traceback."""
import json, os, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer

R = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
pedidos = []
PASO = b'event: paso\ndata: {"id":"1","estado":"pregunta","herramienta":"editar","args":{"ruta":"a"},"diff":"+a"}\n\n'


class S(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def da(self, b):
        self.send_response(200); self.send_header("X-Sesion", "abababababab"); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self.da(json.dumps({"git": True, "carpetas": [{"ruta": R, "modo": "preguntar"}]}).encode())
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0)); pedidos.append(self.path)
        if self.path != "/v1/agente": self.da(b'{"cliente":"x"}')
        elif not corta: self.da(PASO)   # and "corta": closes without answering


s = HTTPServer(("127.0.0.1", 0), S); threading.Thread(target=s.serve_forever, daemon=True).start()
for corta, rc, dice in ((False, 0, "stopped"), (True, 1, "lost the connection")):
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run([sys.executable, "-X", "utf8", f"{R}/expertos/agente_cli.py", R, "--url", f"http://127.0.0.1:{s.server_port}"], input="change a\n", text=True, encoding="utf-8",
                           capture_output=True, timeout=60, env={**os.environ, "LANG": "en", "XDG_STATE_HOME": d})
    assert r.returncode == rc and dice in r.stdout and not r.stderr, (r.returncode, r.stdout, r.stderr)
assert "/v1/agente/detener" in pedidos and "/v1/agente/responde" not in pedidos   # nobody approved: the work stops, nothing is applied
# VELANOVUS_LANGUAGE overrides LANG, and explorar / paginated leer render cleanly.
sys.path.insert(0, os.path.join(R, "expertos"))
import agente_cli as C
assert C.resumen({"herramienta": "explorar", "args": {"ruta": "src", "pregunta": "where is main"}}) == "🔭 explorar src: where is main"
assert C.resumen({"herramienta": "leer", "args": {"ruta": "a.py", "desde": 10, "hasta": 50}}) == "📄 leer a.py:10-50"
with tempfile.TemporaryDirectory() as d:
    corta = False
    r = subprocess.run([sys.executable, "-X", "utf8", f"{R}/expertos/agente_cli.py", R, "--url", f"http://127.0.0.1:{s.server_port}"], input="change a\n", text=True, encoding="utf-8",
                       capture_output=True, timeout=60, env={**os.environ, "LANG": "en_US.UTF-8", "VELANOVUS_LANGUAGE": "es", "XDG_STATE_HOME": d})
    assert r.returncode == 0 and "(detenido)" in r.stdout and not r.stderr, (r.returncode, r.stdout, r.stderr)
print("ok terminal agent")
