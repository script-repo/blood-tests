#!/usr/bin/env python3
"""Generate deterministic realistic JSON benchmark data (~85 MB large file + 1,000 small docs)."""
import json
import sys
from pathlib import Path

SERVICES = ["gateway", "auth", "billing", "search", "worker", "ingest", "cache", "notify"]
LEVELS = ["info", "info", "info", "debug", "warn", "error"]
STATUSES = [200, 200, 200, 201, 204, 304, 400, 404, 429, 500, 502, 503]
SCORES = [0.25, 0.5, 0.75, 1.25, 1.5, 1.75]
TAG_SETS = [
    ["prod", "edge", "v2"],
    ["prod", "internal"],
    ["prod", "canary", "us-east"],
    ["staging", "replay", "batch"],
    ["prod", "core", "high-prio"],
]
MESSAGES = [
    "request completed cleanly for route /api/v2/items",
    "upstream cache hit with fresh etag validation",
    "token verified against regional signing key ring",
    "retry succeeded on secondary replica after backoff",
    "payload validated and queued for async indexing",
    "rate limit bucket refreshed for tenant session",
    "upstream timeout triggered circuit breaker probe",
]


def make_event(i: int) -> dict:
    # Deterministic LCG-style mixing
    h = (i * 2654435761) & 0xFFFFFFFF
    status = STATUSES[h % len(STATUSES)]
    level = "error" if status >= 500 else LEVELS[(h >> 4) % len(LEVELS)]
    return {
        "id": i + 1,
        "timestamp": 1767096000 + (i % 86400),
        "service": SERVICES[(h >> 8) % len(SERVICES)],
        "level": level,
        "status": status,
        "latency_us": 150 + ((h >> 12) % 25000),
        "bytes_in": 64 + ((h >> 16) % 4096),
        "bytes_out": 128 + ((h >> 20) % 16384),
        "ok": status < 500,
        "score": SCORES[(h >> 3) % len(SCORES)],
        "tags": TAG_SETS[(h >> 5) % len(TAG_SETS)],
        "message": MESSAGES[(h >> 7) % len(MESSAGES)],
    }


def main():
    out_dir = Path(sys.argv[1])
    large_n = int(sys.argv[2]) if len(sys.argv) > 2 else 320000
    small_n = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
    out_dir.mkdir(parents=True, exist_ok=True)

    large_path = out_dir / "events.json"
    with large_path.open("w", encoding="utf-8") as f:
        f.write('{"batch_id":"batch-2026-12-30","region":"us-east-1","events":[')
        for i in range(large_n):
            if i > 0:
                f.write(",")
            f.write(json.dumps(make_event(i), separators=(",", ":")))
        f.write("]}")

    small_path = out_dir / "small_docs.ndjson"
    with small_path.open("w", encoding="utf-8") as f:
        for i in range(small_n):
            f.write(json.dumps(make_event(large_n + i), separators=(",", ":")))
            f.write("\n")

    print(f"Generated {large_path} ({large_path.stat().st_size / (1024*1024):.2f} MiB, {large_n} events)")
    print(f"Generated {small_path} ({small_path.stat().st_size / 1024:.1f} KiB, {small_n} docs)")


if __name__ == "__main__":
    main()
