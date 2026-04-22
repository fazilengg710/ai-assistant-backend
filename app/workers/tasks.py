"""
Celery task definitions for background processing.
"""
from app.workers.celery_app import celery_app
import structlog

logger = structlog.get_logger()


@celery_app.task(name="app.workers.tasks.send_pending_notifications", bind=True, max_retries=3)
def send_pending_notifications(self):
    """
    Fetch all PENDING notifications whose scheduled_time <= NOW()
    and send them via push/email/SMS.
    """
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    from datetime import datetime, timezone
    from app.core.config import settings
    from app.models.models import Notification

    engine = create_engine(settings.DATABASE_URL_SYNC)
    with Session(engine) as db:
        now = datetime.now(timezone.utc)
        result = db.execute(
            select(Notification).where(
                Notification.delivery_status == "PENDING",
                Notification.scheduled_time <= now,
            ).limit(100)
        )
        notifications = result.scalars().all()
        for notif in notifications:
            try:
                # TODO: integrate push/FCM/APNs here
                notif.delivery_status = "SENT"
                logger.info("notification_sent", notification_id=notif.notification_id)
            except Exception as e:
                notif.delivery_status = "FAILED"
                logger.error("notification_failed", notification_id=notif.notification_id, error=str(e))
        db.commit()
    return f"Processed {len(notifications)} notifications"


@celery_app.task(name="app.workers.tasks.expire_subscriptions")
def expire_subscriptions():
    """Mark subscriptions past their end_date as expired."""
    from sqlalchemy import create_engine, update
    from sqlalchemy.orm import Session
    from datetime import datetime, timezone
    from app.core.config import settings
    from app.models.models import Subscription, User

    engine = create_engine(settings.DATABASE_URL_SYNC)
    with Session(engine) as db:
        now = datetime.now(timezone.utc)
        expired = db.execute(
            select(Subscription).where(
                Subscription.status == "active",
                Subscription.end_date < now,
            )
        ).scalars().all()

        for sub in expired:
            sub.status = "expired"
            # Downgrade user
            user = db.get(User, sub.user_id)
            if user:
                user.subscription_type = None
        db.commit()
        logger.info("subscriptions_expired", count=len(expired))


@celery_app.task(name="app.workers.tasks.cleanup_expired_sessions")
def cleanup_expired_sessions():
    """Deactivate sessions past their expiry time."""
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    from datetime import datetime, timezone
    from app.core.config import settings
    from app.models.models import Session as UserSession

    engine = create_engine(settings.DATABASE_URL_SYNC)
    with Session(engine) as db:
        now = datetime.now(timezone.utc)
        expired = db.execute(
            select(UserSession).where(
                UserSession.is_active == True,
                UserSession.expiry_time < now,
            )
        ).scalars().all()
        for s in expired:
            s.is_active = False
        db.commit()
        logger.info("sessions_cleaned", count=len(expired))


@celery_app.task(name="app.workers.tasks.send_email_async", bind=True, max_retries=3)
def send_email_async(self, to_email: str, subject: str, html_body: str):
    """Async email sending with retry logic."""
    import asyncio
    from app.services.email_service import send_email
    try:
        asyncio.run(send_email(to_email, subject, html_body))
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))
