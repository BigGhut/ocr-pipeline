from redis import Redis
from rq import Queue

from shared.config import get_settings

cfg = get_settings()
redis_conn = Redis.from_url(cfg.redis_url)

cpu_queue = Queue("cpu", connection=redis_conn, default_timeout=600)
gpu_queue = Queue("gpu", connection=redis_conn, default_timeout=1200)
