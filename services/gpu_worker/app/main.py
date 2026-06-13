import signal
import sys

from redis import Redis
from rq import Worker

from shared.config import get_settings
from shared.logging import logger
from shared.queues import gpu_queue


def main():
    cfg = get_settings()
    redis_conn = Redis.from_url(cfg.redis_url)
    worker = Worker([gpu_queue], connection=redis_conn)
    logger.info("gpu_worker_started")

    def shutdown(signum, frame):
        logger.info("gpu_worker_shutdown", signal=signum)
        worker.stop()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    worker.work()


if __name__ == "__main__":
    main()
