"""NFR-01 / TC-41 Availability Load Test (50 concurrent users).

Starts against a running local FastAPI backend (default http://127.0.0.1:8000),
authenticates as a seeded driver, and runs 50 concurrent workers querying
/api/areas and /api/areas/{id}/slots. Reports exact latency percentiles and % <= 3.0s.
"""
import argparse
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import httpx
from app.config import settings


def run_load_test(base_url: str, concurrency: int, iterations_per_user: int) -> int:
    email = "driver1@vpms.local"
    password = settings.demo_seed_password
    if not password:
        print("ERROR: DEMO_SEED_PASSWORD must be configured in .env")
        return 1

    # Verify health and obtain area_id
    with httpx.Client(base_url=base_url, timeout=15.0, trust_env=False) as setup_client:
        h = setup_client.get("/api/health")
        h.raise_for_status()
        login_res = setup_client.post("/api/auth/login", json={"email": email, "password": password})
        login_res.raise_for_status()
        areas = setup_client.get("/api/areas").json()
        if not areas:
            print("ERROR: No active areas found. Seed vpms_db first.")
            return 1
        area_id = areas[0]["area_id"]

    latencies_ms: list[float] = []
    errors: list[str] = []

    def worker(worker_idx: int) -> tuple[list[float], list[str]]:
        w_lat: list[float] = []
        w_err: list[str] = []
        with httpx.Client(base_url=base_url, timeout=15.0, trust_env=False) as client:
            r_login = client.post("/api/auth/login", json={"email": email, "password": password})
            if r_login.status_code != 200:
                w_err.append(f"worker {worker_idx} login failed: {r_login.status_code}")
                return w_lat, w_err

            for _ in range(iterations_per_user):
                for path in ("/api/areas?vehicle_type=car", f"/api/areas/{area_id}/slots"):
                    t0 = time.perf_counter()
                    resp = client.get(path)
                    dt_ms = (time.perf_counter() - t0) * 1000.0
                    if resp.status_code != 200:
                        w_err.append(f"{path} -> HTTP {resp.status_code}")
                    else:
                        w_lat.append(dt_ms)
        return w_lat, w_err

    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(worker, i) for i in range(concurrency)]
        for fut in futures:
            wl, we = fut.result()
            latencies_ms.extend(wl)
            errors.extend(we)
    total_wall = time.perf_counter() - t_start

    latencies_ms.sort()
    total_reqs = len(latencies_ms)
    within_3s = sum(1 for ms in latencies_ms if ms <= 3000.0)
    pct_within_3s = (within_3s / total_reqs * 100.0) if total_reqs else 0.0
    p50 = statistics.median(latencies_ms) if total_reqs else 0.0
    p95 = latencies_ms[int(total_reqs * 0.95) - 1] if total_reqs else 0.0
    p99 = latencies_ms[int(total_reqs * 0.99) - 1] if total_reqs else 0.0
    max_ms = latencies_ms[-1] if total_reqs else 0.0

    print("=== NFR-01 / TC-41 Availability Load Test Report ===")
    print(f"Target URL:          {base_url}")
    print(f"Concurrent users:    {concurrency}")
    print(f"Total GET requests:  {total_reqs} (wall time: {total_wall:.2f}s)")
    print(f"Errors:              {len(errors)}")
    print(f"Latency p50 / p95:   {p50:.1f} ms / {p95:.1f} ms")
    print(f"Latency p99 / max:   {p99:.1f} ms / {max_ms:.1f} ms")
    print(f"Within 3000 ms:      {within_3s}/{total_reqs} ({pct_within_3s:.2f}%) [Target: >= 95.0%]")

    if errors:
        print("Sample errors:", errors[:5])
        return 1
    return 0 if pct_within_3s >= 95.0 else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--users", type=int, default=50)
    parser.add_argument("--iterations", type=int, default=2)
    args = parser.parse_args()
    raise SystemExit(run_load_test(args.url, args.users, args.iterations))
