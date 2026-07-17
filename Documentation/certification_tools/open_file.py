"""
CC-FLUX Certification Browser - local file-open launcher (cloud/portable).

While running, clicking a document in CC-FLUX_Certification_Browser.html opens
it in its native app. The browser sends a path RELATIVE to the OneDrive base;
this launcher joins it with onedrive_base from config.json, so it works on any
computer once that one config line is set.

Start it (double-click or run with venv python), leave running, open the HTML.
Security: only opens files inside onedrive_base.
"""
import os, json, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
BASE = os.path.abspath(CFG["onedrive_base"])
PORT = 8731

class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body=b"ok"):
        self.send_response(code)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        try: self.wfile.write(body)
        except Exception: pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/ping":
            return self._send(200, b"pong")
        if u.path == "/open":
            q = urllib.parse.parse_qs(u.query)
            relp = q.get("rel", [q.get("path", [""])[0]])[0]
            ap = os.path.abspath(os.path.join(BASE, relp))
            if os.path.exists(ap) and (ap == BASE or ap.startswith(BASE + os.sep)):
                try:
                    os.startfile(ap)
                    print("opened:", ap); return self._send(200, b"opened")
                except Exception as e:
                    print("error:", e); return self._send(500, str(e).encode())
            print("blocked/not found:", ap)
            return self._send(404, b"not found or outside allowed base")
        return self._send(404, b"unknown")

    def log_message(self, *a): pass

if __name__ == "__main__":
    print(f"CC-FLUX file launcher on http://127.0.0.1:{PORT}")
    print(f"OneDrive base: {BASE}")
    if not os.path.isdir(BASE):
        print("WARNING: base folder not found - edit config.json -> onedrive_base for THIS computer.")
    print("Leave running, open CC-FLUX_Certification_Browser.html. Ctrl+C to stop.")
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\nstopped.")
