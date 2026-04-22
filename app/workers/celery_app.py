"""
Celery background workers for notifications, email delivery, and scheduled jobs.
"""
from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

celery_app = Celery(
    "ai_assistant",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        # Send pending notifications every minute
        "send-pending-notifications": {
            "task": "app.workers.tasks.send_pending_notifications",
            "schedule": crontab(minute="*"),
        },
        # Check expired subscriptions daily
        "expire-subscriptions": {
            "task": "app.workers.tasks.expire_subscriptions",
            "schedule": crontab(hour=0, minute=0),
        },
        # Cleanup expired sessions hourly
        "cleanup-sessions": {
            "task": "app.workers.tasks.cleanup_expired_sessions",
            "schedule": crontab(minute=0),
        },
    },
)
