#!/usr/bin/env python3
"""Serve exactly one benchmark receipt over the pod's HTTPS proxy."""

import hmac
import os
import shutil
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def serve(path, token, port=8765, wait_seconds=300):
    deadline = time.monotonic() + wait_seconds

    class Receipt(BaseHTTPRequestHandler):
        def do_GET(self):
            if not hmac.compare_digest(self.path, '/' + token):
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', 'application/gzip')
            self.send_header('Content-Length', str(path.stat().st_size))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            with path.open('rb') as src:
                shutil.copyfileobj(src, self.wfile)
            self.wfile.flush()
            self.server.delivered = True

        def log_message(self, *_args):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(20)

    with HTTPServer(('0.0.0.0', port), Receipt) as server:
        server.delivered = False
        server.timeout = 2
        while not server.delivered and time.monotonic() < deadline:
            server.handle_request()
        return server.delivered


if __name__ == '__main__':
    key = os.environ.pop('GPU_BENCH_RECEIPT_KEY')
    if len(key) < 40:
        raise SystemExit('invalid receipt credential')
    raise SystemExit(0 if serve(Path(sys.argv[1]), key) else 1)
