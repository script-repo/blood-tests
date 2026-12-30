#!/usr/bin/env python3
"""Tiny deterministic local HTTP server serving N realistic HTML+JS pages on 127.0.0.1."""
import http.server
import socketserver
import sys

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 18765
NUM_PAGES = int(sys.argv[2]) if len(sys.argv) > 2 else 250


def render_page(idx: int) -> bytes:
    next_idx = (idx + 1) % NUM_PAGES
    prev_idx = (idx - 1) % NUM_PAGES
    category = ["systems", "compilers", "networking", "graphics", "databases"][idx % 5]
    score = (idx * 37 + 13) % 100
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Article {idx} — {category}</title>
  <style>
    body {{ font-family: sans-serif; max-width: 720px; margin: 24px auto; color: #1a1a1a; }}
    .badge {{ display: inline-block; padding: 2px 8px; background: #e8f0fe; border-radius: 4px; }}
    .card {{ border: 1px solid #ddd; padding: 12px; margin: 12px 0; border-radius: 6px; }}
  </style>
</head>
<body>
  <header>
    <h1 id="title">Article {idx}: Benchmarking {category}</h1>
    <span class="badge">{category}</span>
  </header>
  <main>
    <p class="lead">Static lead paragraph for item {idx} with deterministic score {score}.</p>
    <div id="dynamic" class="card">loading...</div>
    <nav>
      <a href="/page/{prev_idx}">Previous ({prev_idx})</a> |
      <a href="/page/{next_idx}">Next ({next_idx})</a> |
      <a href="/page/{(idx + 7) % NUM_PAGES}">Related ({(idx + 7) % NUM_PAGES})</a>
    </nav>
  </main>
  <script>
    (function() {{
      var el = document.getElementById("dynamic");
      var items = [];
      for (var i = 0; i < 5; i++) {{
        items.push("metric-" + i + "=" + (({idx} + 1) * (i + 3)));
      }}
      el.textContent = "JS-RENDERED-" + {idx} + ": " + items.join(", ");
      document.body.setAttribute("data-ready", "true");
    }})();
  </script>
</body>
</html>
"""
    return html.encode("utf-8")


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"ok")
            return
        if self.path.startswith("/page/"):
            try:
                idx = int(self.path.split("/page/", 1)[1].split("?", 1)[0])
                if 0 <= idx < NUM_PAGES:
                    body = render_page(idx)
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
            except ValueError:
                pass
        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):
        pass


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as httpd:
        httpd.serve_forever()
