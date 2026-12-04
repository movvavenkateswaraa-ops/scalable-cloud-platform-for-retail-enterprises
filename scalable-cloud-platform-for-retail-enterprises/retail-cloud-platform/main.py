"""Starts the platform: several API instances behind one load balancer."""
import argparse
import multiprocessing

from app_server import make_server
from database import Database
from load_balancer import make_balancer


def run_instance(port, db_path, name):
    make_server(port, db_path, name).serve_forever()


def main():
    parser = argparse.ArgumentParser(description="Scalable Cloud Platform for Retail Enterprises")
    parser.add_argument("--instances", type=int, default=3)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default="retail.db")
    args = parser.parse_args()

    Database(args.db)  # create tables once before instances start
    ports = [args.port + i for i in range(1, args.instances + 1)]
    for i, port in enumerate(ports, 1):
        multiprocessing.Process(target=run_instance, args=(port, args.db, f"app-{i}"),
                                daemon=True).start()

    balancer = make_balancer(args.port, ports)
    print(f"Platform running at http://127.0.0.1:{args.port} with {args.instances} instances")
    print("Press Ctrl+C to stop.")
    try:
        balancer.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
