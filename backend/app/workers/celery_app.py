from celery import Celery
from app.core.config import settings

celery_app = Celery("carepilot", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(task_track_started=True, task_acks_late=True, worker_prefetch_multiplier=1, task_serializer="json", result_serializer="json", accept_content=["json"], task_default_queue="agent-workflows", broker_connection_retry_on_startup=True)
celery_app.autodiscover_tasks(["app.workers"])
