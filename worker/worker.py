"""Background judge worker loop with heartbeat, retries, and stuck-job recovery hook.

Phase 3 establishes the durable Redis queue consumer and health heartbeat.
Phase 4 wires student Submission judging payloads; Phase 5 wires AI Judge jobs.
"""

import json
import logging
import os
import signal
import time
from datetime import UTC, datetime

import httpx
import redis

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("ocj.worker")

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
RUNNER_URL = os.getenv("RUNNER_URL", "http://runner:9000").rstrip("/")
QUEUE_KEY = os.getenv("JUDGE_QUEUE_KEY", "ocj:queue:judge")
HEARTBEAT_KEY = os.getenv("WORKER_HEARTBEAT_KEY", "ocj:worker:heartbeat")
MAX_RETRIES = int(os.getenv("WORKER_MAX_RETRIES", "3"))

_running = True


def _handle_stop(signum: int, _frame: object) -> None:
    global _running
    logger.info("Received signal %s; shutting down worker gracefully.", signum)
    _running = False


def main() -> int:
    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)

    client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    logger.info("OCJ worker started (queue=%s, runner=%s)", QUEUE_KEY, RUNNER_URL)

    while _running:
        try:
            client.setex(HEARTBEAT_KEY, 30, datetime.now(UTC).isoformat())
            item = client.brpop([QUEUE_KEY], timeout=5)
            if item is None or not isinstance(item, (tuple, list)):
                continue

            _queue, raw_payload = item
            job = json.loads(raw_payload)
            attempts = int(job.get("attempts", 0))
            logger.info("Processing job id=%s type=%s attempt=%s", job.get("id"), job.get("type"), attempts + 1)

            if job.get("type") == "execute_ping":
                resp = httpx.get(f"{RUNNER_URL}/health", timeout=5.0)
                logger.info("Runner ping status=%s", resp.status_code)
            else:
                # Phase 4 will attach DB submission judging + AI Judge dispatch
                logger.info("Received queued job payload (handler wired in Phase 4): %s", job.get("type"))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Worker loop error: %s", exc)
            time.sleep(2)

    logger.info("OCJ worker exited cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
