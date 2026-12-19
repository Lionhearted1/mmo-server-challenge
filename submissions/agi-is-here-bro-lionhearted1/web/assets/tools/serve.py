#!/usr/bin/env python3
"""Dev server for web/ that never lets the browser cache (plain `python3 -m http.server` lets it keep stale
JS modules and the atlas, so changes don't show up).   usage, from web/:  python3 assets/tools/serve.py [port]"""
import sys, http.server, functools, os
class NoCache(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store, must-revalidate"); self.send_header("Expires", "0"); super().end_headers()
port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
print(f"serving {os.path.abspath(root)} at http://localhost:{port}/sandbox.html (no cache)")
http.server.ThreadingHTTPServer(("", port), functools.partial(NoCache, directory=root)).serve_forever()
