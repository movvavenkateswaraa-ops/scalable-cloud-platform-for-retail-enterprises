"""Round-robin load balancer that skips instances which are down."""
import http.client
import itertools
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def make_balancer(port, backend_ports):
    counter = itertools.count()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, data, served_by=None):
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            if served_by:
                self.send_header("X-Served-By", served_by)
            self.end_headers()
            self.wfile.write(data)

        def error(self, status, message):
            self.reply(status, json.dumps({"error": message}).encode())

        def forward(self):
            try:
                length = int(self.headers.get("Content-Length", 0))
            except ValueError:
                return self.error(400, "bad Content-Length")
            if not 0 <= length <= 10_000:
                return self.error(413, "body too large")
            body = self.rfile.read(length)
            start = next(counter)
            for i in range(len(backend_ports)):
                backend = backend_ports[(start + i) % len(backend_ports)]
                conn = http.client.HTTPConnection("127.0.0.1", backend, timeout=15)
                try:
                    try:
                        conn.connect()
                    except OSError:
                        continue  # instance is down, try the next one
                    try:
                        conn.request(self.command, self.path, body,
                                     {"Content-Type": "application/json"})
                        res = conn.getresponse()
                        data = res.read()
                    except (OSError, http.client.HTTPException):
                        # Do not retry: the request may already have been processed.
                        return self.error(502, "instance failed during request")
                    return self.reply(res.status, data, res.getheader("X-Served-By"))
                finally:
                    conn.close()
            self.error(503, "no healthy instances")

        do_GET = do_POST = forward

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
