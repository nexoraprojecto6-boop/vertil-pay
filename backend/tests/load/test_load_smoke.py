"""Teste de carga leve (SQLite local, indicativo). Executar: pytest -m load -s
Para carga realista use PostgreSQL + uvicorn com vários workers e uma ferramenta dedicada (k6/Locust)."""
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.load


def test_health_and_authenticated_read_latency(app, h):
    headers, _ = h.signup()

    def call(_):
        c = TestClient(app)
        t = time.perf_counter()
        r = c.get("/api/v1/wallets", headers=headers)
        return r.status_code, time.perf_counter() - t

    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(call, range(200)))
    lat = sorted(t for _, t in results)
    print(f"p50={statistics.median(lat)*1000:.1f}ms p95={lat[int(len(lat)*.95)]*1000:.1f}ms")
    assert all(code == 200 for code, _ in results)
