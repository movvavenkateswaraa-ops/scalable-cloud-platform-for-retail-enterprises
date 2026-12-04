# Scalable Cloud Platform for Retail Enterprises

A base multi-store retail backend. Python 3.8+, no external libraries.

## Features
- Multiple stores, each with its own products, orders and sales report
- REST API
- Several app instances behind a round-robin load balancer
- Skips instances that are down
- Per-instance caching of product lists (may be up to 2s old)
- Safe concurrent ordering (no overselling)

## Run
    python main.py --instances 3     # terminal 1
    python demo.py                   # terminal 2
    python -m unittest               # tests

## API
| Method | Path | Body |
|---|---|---|
| GET | /health | |
| GET/POST | /stores | {"name"} |
| GET/POST | /stores/{id}/products | {"name","price","stock"} |
| POST | /stores/{id}/orders | {"product_id","quantity"} |
| GET | /stores/{id}/report | |

## Architecture
    Client -> Load Balancer -> App instances (cache) -> Shared database

## Limitations and future work
Runs on one machine for learning; no login or access control, so do not expose it publicly.
Next: authentication, PostgreSQL, Redis, Docker/Kubernetes, auto-scaling, web UI.
