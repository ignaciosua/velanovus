"""A stand-in for Velanovus Web's public API (tests only): models, and a streamed answer for the right key."""
import http.server, json, sys
class W(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/api/v1/models" else 404); self.end_headers(); self.wfile.write(b'{"data":[{"id":"velanovus"}]}')
    def do_POST(self):
        n = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path != "/api/v1/chat/completions" or self.headers.get("Authorization") != "Bearer vn-prueba":
            self.send_response(401); self.end_headers(); self.wfile.write(b'{"error":{"message":"llave invalida"}}'); return
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        for p in ("respuesta desde la web a: ", n["messages"][-1]["content"]):
            self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": {"content": p}}]}).encode() + b"\n\n")
        self.wfile.write(b"data: [DONE]\n\n")
    def log_message(self, *a): pass
http.server.HTTPServer(("127.0.0.1", int(sys.argv[1])), W).serve_forever()
