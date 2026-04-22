"""
SQLAlchemy ORM models for AI Personal Assistant.
All 12 tables defined per the SRS schema.
"""
from __future__ import annotations
from datetime import datetime
from typing import Optional, List
from sqlalchemy import (
    Integer, String, Boolean, DateTime, Text, Numeric,
    ForeignKey, CheckConstraint, UniqueConstraint, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.database import Base
from sqlalchemy import DateTime
from datetime import datetime
from sqlalchemy.sql import func

# ─────────────────────────────────────────────────────────────────────────────
# 1. USERS
# ─────────────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(15))
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="user")
    subscription_type: Mapped[Optional[str]] = mapped_column(String(20))
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)

    user_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="user",
        comment="admin or user"
    )

    oauth_provider: Mapped[Optional[str]] = mapped_column(String(50))
    oauth_provider_id: Mapped[Optional[str]] = mapped_column(String(255))

    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    two_fa_secret: Mapped[Optional[str]] = mapped_column(String(64))
    two_fa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)

    password_changed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("user_type IN ('admin','user')", name="ck_users_user_type"),
        CheckConstraint("role IN ('admin','user')", name="ck_users_role"),
    )

    # Relationships
    sessions: Mapped[List["Session"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    tasks: Mapped[List["Task"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    memories: Mapped[List["Memory"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    conversations: Mapped[List["Conversation"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    notifications: Mapped[List["Notification"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    subscriptions: Mapped[List["Subscription"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    payments: Mapped[List["Payment"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    feedbacks: Mapped[List["AIFeedback"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    integrations: Mapped[List["Integration"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    audit_logs: Mapped[List["AuditLog"]] = relationship(foreign_keys="AuditLog.user_id", back_populates="user")


# ─────────────────────────────────────────────────────────────────────────────
# 2. SESSIONS
# ─────────────────────────────────────────────────────────────────────────────
class Session(Base):
    __tablename__ = "sessions"

    session_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    token: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    login_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expiry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    device_info: Mapped[Optional[str]] = mapped_column(String(255))
    twofa_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))

    # Relationships
    user: Mapped["User"] = relationship(back_populates="sessions")


# ─────────────────────────────────────────────────────────────────────────────
# 3. TASKS
# ─────────────────────────────────────────────────────────────────────────────
class Task(Base):
    __tablename__ = "tasks"

    task_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    task_type: Mapped[Optional[str]] = mapped_column(String(20))
    priority: Mapped[Optional[str]] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(15), default="PENDING")
    due_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    conversation_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("conversations.conversation_id", ondelete="SET NULL"))
    integration_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("integrations.integration_id", ondelete="SET NULL"))
    external_task_id: Mapped[Optional[str]] = mapped_column(String(100))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    __table_args__ = (
        CheckConstraint("status IN ('PENDING','IN_PROGRESS','COMPLETED')", name="ck_tasks_status"),
        CheckConstraint("priority IN ('LOW','MEDIUM','HIGH','CRITICAL')", name="ck_tasks_priority"),
    )

    # Relationships
    user: Mapped["User"] = relationship(back_populates="tasks")
    conversation: Mapped[Optional["Conversation"]] = relationship(back_populates="tasks")
    integration: Mapped[Optional["Integration"]] = relationship(back_populates="tasks")
    notifications: Mapped[List["Notification"]] = relationship(back_populates="task")


# ─────────────────────────────────────────────────────────────────────────────
# 4. MEMORY
# ─────────────────────────────────────────────────────────────────────────────
class Memory(Base):
    __tablename__ = "memory"

    memory_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    key: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[Optional[str]] = mapped_column(Text)
    source: Mapped[Optional[str]] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    vector_embedding_id: Mapped[Optional[str]] = mapped_column(String(255))
    consent_given: Mapped[bool] = mapped_column(Boolean, default=False)

    # Relationships
    user: Mapped["User"] = relationship(back_populates="memories")


# ─────────────────────────────────────────────────────────────────────────────
# 5. CONVERSATIONS
# ─────────────────────────────────────────────────────────────────────────────
class Conversation(Base):
    __tablename__ = "conversations"

    conversation_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    start_time: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")
    channel: Mapped[str] = mapped_column(String(20), default="WEB")

    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE','COMPLETED','ABANDONED')", name="ck_conv_status"),
        CheckConstraint("channel IN ('WEB','MOBILE','VOICE')", name="ck_conv_channel"),
    )

    # Relationships
    user: Mapped["User"] = relationship(back_populates="conversations")
    messages: Mapped[List["Message"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")
    tasks: Mapped[List["Task"]] = relationship(back_populates="conversation")
    feedbacks: Mapped[List["AIFeedback"]] = relationship(back_populates="conversation")


# ─────────────────────────────────────────────────────────────────────────────
# 6. MESSAGES
# ─────────────────────────────────────────────────────────────────────────────
class Message(Base):
    __tablename__ = "messages"

    message_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(Integer, ForeignKey("conversations.conversation_id", ondelete="CASCADE"), nullable=False, index=True)
    sender: Mapped[str] = mapped_column(String(10), nullable=False)
    message_text: Mapped[str] = mapped_column(String(1000), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    intent: Mapped[Optional[str]] = mapped_column(String(100))
    entities: Mapped[Optional[str]] = mapped_column(Text)  # JSON string

    __table_args__ = (
        CheckConstraint("sender IN ('user','system','assistant')", name="ck_messages_sender"),
    )

    # Relationships
    conversation: Mapped["Conversation"] = relationship(back_populates="messages")


# ─────────────────────────────────────────────────────────────────────────────
# 7. NOTIFICATIONS
# ─────────────────────────────────────────────────────────────────────────────
class Notification(Base):
    __tablename__ = "notifications"

    notification_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    type: Mapped[Optional[str]] = mapped_column(String(50))
    scheduled_time: Mapped[Optional[datetime]] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(20), default="UNREAD")
    delivery_status: Mapped[str] = mapped_column(String(10), default="PENDING")
    task_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("tasks.task_id", ondelete="SET NULL"))

    __table_args__ = (
        CheckConstraint("status IN ('READ','UNREAD')", name="ck_notif_status"),
        CheckConstraint("delivery_status IN ('PENDING','SENT','FAILED')", name="ck_notif_delivery_status"),
    )

    # Relationships
    user: Mapped["User"] = relationship(back_populates="notifications")
    task: Mapped[Optional["Task"]] = relationship(back_populates="notifications")


# ─────────────────────────────────────────────────────────────────────────────
# 8. SUBSCRIPTIONS
# ─────────────────────────────────────────────────────────────────────────────
class Subscription(Base):
    __tablename__ = "subscriptions"

    subscription_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    plan_type: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    auto_renew: Mapped[bool] = mapped_column(Boolean, default=True)
    start_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    stripe_subscription_id: Mapped[Optional[str]] = mapped_column(String(100))

    __table_args__ = (
        CheckConstraint("plan_type IN ('monthly','annual')", name="ck_sub_plan_type"),
        CheckConstraint("status IN ('active','expired','cancelled','past_due')", name="ck_sub_status"),
    )

    # Relationships
    user: Mapped["User"] = relationship(back_populates="subscriptions")
    payments: Mapped[List["Payment"]] = relationship(back_populates="subscription")


# ─────────────────────────────────────────────────────────────────────────────
# 9. PAYMENTS
# ─────────────────────────────────────────────────────────────────────────────
class Payment(Base):
    __tablename__ = "payments"

    payment_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    payment_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    payment_method: Mapped[Optional[str]] = mapped_column(String(50))
    transaction_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    subscription_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("subscriptions.subscription_id", ondelete="SET NULL"))

    __table_args__ = (
        CheckConstraint("payment_status IN ('pending','completed','failed','refunded')", name="ck_payment_status"),
    )

    # Relationships
    user: Mapped["User"] = relationship(back_populates="payments")
    subscription: Mapped[Optional["Subscription"]] = relationship(back_populates="payments")


# ─────────────────────────────────────────────────────────────────────────────
# 10. AI FEEDBACK
# ─────────────────────────────────────────────────────────────────────────────
class AIFeedback(Base):
    __tablename__ = "ai_feedback"

    feedback_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    conversation_id: Mapped[int] = mapped_column(Integer, ForeignKey("conversations.conversation_id", ondelete="CASCADE"), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    feedback: Mapped[Optional[str]] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_feedback_rating"),
    )

    # Relationships
    user: Mapped["User"] = relationship(back_populates="feedbacks")
    conversation: Mapped["Conversation"] = relationship(back_populates="feedbacks")


# ─────────────────────────────────────────────────────────────────────────────
# 11. INTEGRATIONS
# ─────────────────────────────────────────────────────────────────────────────
class Integration(Base):
    __tablename__ = "integrations"

    integration_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    app_name: Mapped[str] = mapped_column(String(50), nullable=False)
    access_token: Mapped[str] = mapped_column(String(2048), nullable=False)
    refresh_token: Mapped[Optional[str]] = mapped_column(String(2048))
    connected_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    status: Mapped[str] = mapped_column(String(20), default="active")
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    __table_args__ = (
        CheckConstraint("status IN ('active','inactive')", name="ck_integration_status"),
        CheckConstraint("app_name IN ('outlook','exchange','jira','trello','google_calendar','gmail')", name="ck_integration_app"),
    )

    # Relationships
    user: Mapped["User"] = relationship(back_populates="integrations")
    tasks: Mapped[List["Task"]] = relationship(back_populates="integration")


# ─────────────────────────────────────────────────────────────────────────────
# 12. AUDIT LOG
# ─────────────────────────────────────────────────────────────────────────────
class AuditLog(Base):
    __tablename__ = "audit_logs"

    log_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.user_id", ondelete="SET NULL"))
    admin_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.user_id", ondelete="SET NULL"))
    action_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[Optional[str]] = mapped_column(String(50))
    entity_id: Mapped[Optional[str]] = mapped_column(String(50))
    old_value: Mapped[Optional[str]] = mapped_column(Text)
    new_value: Mapped[Optional[str]] = mapped_column(Text)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)

    # Relationships
    user: Mapped[Optional["User"]] = relationship(foreign_keys=[user_id], back_populates="audit_logs")
