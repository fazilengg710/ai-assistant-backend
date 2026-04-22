"""
Admin dashboard, analytics, user management, and audit log endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from app.db.database import get_db
from app.models.models import User, Task, Conversation, Subscription, Payment, AIFeedback, AuditLog, Notification
from app.schemas.schemas import (
    AdminDashboardStats, AdminUserUpdateRequest,
    UserResponse, AuditLogResponse, SubscriptionResponse,
    PaymentResponse, MessageResponse,
)
from app.core.dependencies import get_current_active_admin

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/dashboard", response_model=AdminDashboardStats)
async def get_dashboard_stats(
    admin: User = Depends(get_current_active_admin),
    db: AsyncSession = Depends(get_db),
):
    today = datetime.now(timezone.utc).date()
    today_start = datetime.combine(today, datetime.min.time()).replace(tzinfo=timezone.utc)

    # Total users
    total_users = (await db.execute(func.count(User.user_id).select())).scalar() or 0

    # Active users today (logged in today)
    active_today = (await db.execute(
        select(func.count(User.user_id)).where(User.last_login >= today_start)
    )).scalar() or 0

    # Total conversations
    total_convs = (await db.execute(select(func.count(Conversation.conversation_id)))).scalar() or 0

    # Total tasks & completion rate
    total_tasks = (await db.execute(select(func.count(Task.task_id)))).scalar() or 1
    completed_tasks = (await db.execute(
        select(func.count(Task.task_id)).where(Task.status == "COMPLETED")
    )).scalar() or 0
    completion_rate = round((completed_tasks / max(total_tasks, 1)) * 100, 2)

    # Active subscriptions
    active_subs = (await db.execute(
        select(func.count(Subscription.subscription_id)).where(Subscription.status == "active")
    )).scalar() or 0

    # Total revenue
    total_revenue = (await db.execute(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.payment_status == "completed")
    )).scalar() or 0.0

    # Avg feedback rating
    avg_rating = (await db.execute(
        select(func.coalesce(func.avg(AIFeedback.rating), 0))
    )).scalar() or 0.0

    return AdminDashboardStats(
        total_users=total_users,
        active_users_today=active_today,
        total_conversations=total_convs,
        total_tasks=total_tasks,
        task_completion_rate=completion_rate,
        active_subscriptions=active_subs,
        total_revenue=float(total_revenue),
        avg_feedback_rating=round(float(avg_rating), 2),
        error_rate=0.0,  # Would come from APM/logging system
    )


@router.get("/users", response_model=List[UserResponse])
async def list_users(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    role: Optional[str] = Query(None),
    admin: User = Depends(get_current_active_admin),
    db: AsyncSession = Depends(get_db),
):
    q = select(User)
    if search:
        q = q.where(User.email.ilike(f"%{search}%") | User.name.ilike(f"%{search}%"))
    if role:
        q = q.where(User.role == role)
    q = q.offset((page - 1) * size).limit(size).order_by(User.created_at.desc())
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/users/{user_id}", response_model=UserResponse)
async def get_user(user_id: int, admin: User = Depends(get_current_active_admin), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.user_id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.patch("/users/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    payload: AdminUserUpdateRequest,
    admin: User = Depends(get_current_active_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.user_id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    old_values = {"role": user.role, "user_type": user.user_type, "is_verified": user.is_verified}
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(user, field, value)
    db.add(user)

    db.add(AuditLog(
        admin_id=admin.user_id,
        user_id=user_id,
        action_type="ADMIN_USER_UPDATE",
        entity_type="USER",
        entity_id=str(user_id),
        old_value=str(old_values),
        new_value=str(payload.model_dump(exclude_none=True)),
    ))
    return user


@router.delete("/users/{user_id}", response_model=MessageResponse)
async def delete_user(user_id: int, admin: User = Depends(get_current_active_admin), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.user_id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.user_id == admin.user_id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")
    await db.delete(user)
    db.add(AuditLog(admin_id=admin.user_id, action_type="DELETE_USER", entity_type="USER", entity_id=str(user_id)))
    return MessageResponse(message="User deleted")


@router.get("/audit-logs", response_model=List[AuditLogResponse])
async def get_audit_logs(
    action_type: Optional[str] = Query(None),
    entity_type: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    admin: User = Depends(get_current_active_admin),
    db: AsyncSession = Depends(get_db),
):
    q = select(AuditLog)
    if action_type:
        q = q.where(AuditLog.action_type == action_type)
    if entity_type:
        q = q.where(AuditLog.entity_type == entity_type)
    q = q.order_by(AuditLog.created_at.desc()).offset((page - 1) * size).limit(size)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/subscriptions", response_model=List[SubscriptionResponse])
async def list_all_subscriptions(
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    admin: User = Depends(get_current_active_admin),
    db: AsyncSession = Depends(get_db),
):
    q = select(Subscription)
    if status:
        q = q.where(Subscription.status == status)
    q = q.order_by(Subscription.start_date.desc()).offset((page - 1) * size).limit(size)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/payments", response_model=List[PaymentResponse])
async def list_all_payments(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    admin: User = Depends(get_current_active_admin),
    db: AsyncSession = Depends(get_db),
):
    q = select(Payment).order_by(Payment.created_at.desc()).offset((page - 1) * size).limit(size)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/analytics/conversations")
async def conversation_analytics(
    admin: User = Depends(get_current_active_admin),
    db: AsyncSession = Depends(get_db),
):
    """Top intents, channel breakdown, completion rates."""
    channel_counts = await db.execute(
        select(Conversation.channel, func.count(Conversation.conversation_id))
        .group_by(Conversation.channel)
    )
    status_counts = await db.execute(
        select(Conversation.status, func.count(Conversation.conversation_id))
        .group_by(Conversation.status)
    )
    return {
        "channels": {row[0]: row[1] for row in channel_counts.fetchall()},
        "statuses": {row[0]: row[1] for row in status_counts.fetchall()},
    }


@router.get("/analytics/tasks")
async def task_analytics(
    admin: User = Depends(get_current_active_admin),
    db: AsyncSession = Depends(get_db),
):
    priority_counts = await db.execute(
        select(Task.priority, func.count(Task.task_id)).group_by(Task.priority)
    )
    status_counts = await db.execute(
        select(Task.status, func.count(Task.task_id)).group_by(Task.status)
    )
    return {
        "by_priority": {row[0]: row[1] for row in priority_counts.fetchall()},
        "by_status": {row[0]: row[1] for row in status_counts.fetchall()},
    }
