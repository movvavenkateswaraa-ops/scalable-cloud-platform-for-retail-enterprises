"""Run while main.py is running: creates data and sends many parallel orders."""
import json
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

BASE = "http://127.0.0.1:8000"


def call(path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    try:
        with urllib.request.urlopen(BASE + path, body) as res:
            return res.status, json.load(res), res.headers["X-Served-By"]
    except urllib.error.HTTPError as e:
        return e.code, json.load(e), e.headers["X-Served-By"]


def main():
    _, store, _ = call("/stores", {"name": f"Demo Mart {time.time_ns()}"})
    base = f"/stores/{store['id']}"
    _, product, _ = call(base + "/products", {"name": "Headphones", "price": 49.99, "stock": 150})
    order = {"product_id": product["id"], "quantity": 1}
    start = time.time()
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(lambda _: call(base + "/orders", order), range(200)))
    print(f"200 orders in {time.time() - start:.2f}s")
    print("Status codes :", dict(Counter(r[0] for r in results)), "(201 sold, 409 out of stock)")
    print("Served by    :", dict(Counter(r[2] for r in results)))
    print("Sales report :", call(base + "/report")[1])


if __name__ == "__main__":
    main()
