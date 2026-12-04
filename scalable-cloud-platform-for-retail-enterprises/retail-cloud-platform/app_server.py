"""One stateless API instance. Run several of these to scale out."""
import json
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from cache import TTLCache
from database import Database, NotFound, OutOfStock

MAX_BODY = 10_000


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("name must be non-empty text")
    return value.strip()


def whole(value, minimum):
    if type(value) is not int or not minimum <= value <= 1_000_000:
        raise ValueError(f"expected a whole number from {minimum} to 1000000")
    return value


def money(value):
    if type(value) not in (int, float) or not 0 <= value <= 1_000_000_000:
        raise ValueError("price must be a number of 0 or more")
    return value


def make_server(port, db_path, name, cache_ttl=2.0):
    db = Database(db_path)
    # Each instance has its own cache, so other instances may serve
    # product lists up to cache_ttl seconds old. Orders always use the database.
    cache = TTLCache(cache_ttl)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Served-By", name)
            self.end_headers()
            self.wfile.write(data)

        def body(self):
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_BODY:
                raise ValueError("a small JSON body is required")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("body must be a JSON object")
            return data

        def handle_request(self, method):
            try:
                self.route(method)
            except NotFound as e:
                self.send(404, {"error": str(e)})
            except OutOfStock as e:
                self.send(409, {"error": str(e)})
            except sqlite3.IntegrityError:
                self.send(409, {"error": "already exists"})
            except KeyError as e:
                self.send(400, {"error": f"missing field {e}"})
            except ValueError as e:
                self.send(400, {"error": str(e)})

        def route(self, method):
            if method == "GET" and self.path == "/health":
                return self.send(200, {"status": "ok", "instance": name})
            if self.path == "/stores":
                if method == "GET":
                    return self.send(200, db.stores())
                return self.send(201, db.create_store(text(self.body()["name"])))
            match = re.fullmatch(r"/stores/(\d{1,9})/(products|orders|report)", self.path)
            if not match:
                raise NotFound("unknown route")
            store, resource = int(match[1]), match[2]
            if resource == "products" and method == "GET":
                items = cache.get(store)
                if items is None:
                    items = db.products(store)
                    cache.set(store, items)
                return self.send(200, items)
            if resource == "products":
                b = self.body()
                product = db.add_product(store, text(b["name"]), money(b["price"]),
                                         whole(b["stock"], 0))
                cache.delete(store)
                return self.send(201, product)
            if resource == "orders" and method == "POST":
                b = self.body()
                order = db.place_order(store, whole(b["product_id"], 1),
                                       whole(b["quantity"], 1))
                cache.delete(store)
                return self.send(201, order)
            if resource == "report" and method == "GET":
                return self.send(200, db.report(store))
            raise NotFound("unknown route")

        def do_GET(self):
            self.handle_request("GET")

        def do_POST(self):
            self.handle_request("POST")

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
