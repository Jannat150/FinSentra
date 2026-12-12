"""Concurrent load test for /api/score.  Usage: ANALYST_PASSWORD=... python scripts/load_test.py [requests] [concurrency]"""
import asyncio
import os
import sys
import time

import httpx

URL = os.getenv("API_URL", "http://localhost:8000")
N, C = (int(sys.argv[i]) if len(sys.argv) > i else d for i, d in ((1, 500), (2, 20)))
PAY = dict(payer="user0007@upi", payee="stranger@upi", amount=900, city="Delhi", device="x1")


async def main():
    async with httpx.AsyncClient(base_url=URL, timeout=60) as client:
        r = await client.post("/api/login", json={"username": "analyst", "password": os.environ["ANALYST_PASSWORD"]})
        r.raise_for_status()
        gate, times, failed = asyncio.Semaphore(C), [], 0

        async def one():
            nonlocal failed
            async with gate:
                t = time.perf_counter()
                res = await client.post("/api/score", json=PAY)
                times.append((time.perf_counter() - t) * 1000)
                failed += res.status_code != 200

        start = time.perf_counter()
        await asyncio.gather(*(one() for _ in range(N)))
        took = time.perf_counter() - start
    times.sort()
    print(f"{N} requests, concurrency {C}: {N / took:.0f} req/s, p50 {times[N // 2]:.0f} ms, "
          f"p95 {times[int(N * 0.95)]:.0f} ms, failed {failed}")


asyncio.run(main())
