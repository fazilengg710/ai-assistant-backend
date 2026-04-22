"""
Pydantic v2 schemas for all API request/response models.
"""
from __future__ import annotations
from datetime import datetime
from typing import Dict, Optional, List, Any
from pydantic import BaseModel, EmailStr, Field, field_validator
import re


# ─── Shared ───────────────────────────────────────────────────────────────────
class MessageResponse(BaseModel):
    message: str


class PaginatedResponse(BaseModel):
    total: int
    page: int
    size: int
    items: List[Any]


# ─── Auth ─────────────────────────────────────────────────────────────────────
class UserRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    phone: Optional[str] = Field(None, pattern=r"^\+?[1-9]\d{6,14}$")
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        errors = []
        if not re.search(r"[A-Z]", v):
            errors.append("uppercase letter")
        if not re.search(r"[a-z]", v):
            errors.append("lowercase letter")
        if not re.search(r"\d", v):
            errors.append("digit")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", v):
            errors.append("special character")
        if errors:
            raise ValueError(f"Password must contain: {', '.join(errors)}")
        return v


class OAuthRegisterRequest(BaseModel):
    name: str
    email: EmailStr
    oauth_provider: str
    oauth_provider_id: str
    oauth_token: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class OTPVerifyRequest(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)


class TOTPVerifyRequest(BaseModel):
    totp_code: str = Field(..., min_length=6, max_length=6)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    email: EmailStr
    otp: str
    new_password: str = Field(..., min_length=8)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        from app.core.security import validate_password_strength
        valid, msg = validate_password_strength(v)
        if not valid:
            raise ValueError(msg)
        return v


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user_id: int
    role: str
    requires_2fa: bool = False


class RefreshTokenRequest(BaseModel):
    refresh_token: str


# ─── User ─────────────────────────────────────────────────────────────────────
class UserResponse(BaseModel):
    user_id: int
    name: str
    email: str
    phone: Optional[str]
    role: str
    subscription_type: Optional[str]
    is_verified: bool
    created_at: datetime
    last_login: Optional[datetime]
    two_fa_enabled: bool

    model_config = {"from_attributes": True}


class UserUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone: Optional[str] = Field(None, pattern=r"^\+?[1-9]\d{6,14}$")


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        from app.core.security import validate_password_strength
        valid, msg = validate_password_strength(v)
        if not valid:
            raise ValueError(msg)
        return v


# ─── Tasks ────────────────────────────────────────────────────────────────────
class TaskCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1, max_length=1000)
    task_type: Optional[str] = None
    priority: Optional[str] = Field(None, pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    due_date: Optional[datetime] = None
    conversation_id: Optional[int] = None
    integration_id: Optional[int] = None


class TaskUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    priority: Optional[str] = Field(None, pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    status: Optional[str] = Field(None, pattern="^(PENDING|IN_PROGRESS|COMPLETED)$")
    due_date: Optional[datetime] = None
    external_task_id: Optional[str] = None


class TaskResponse(BaseModel):
    task_id: int
    user_id: int
    title: str
    description: str
    task_type: Optional[str]
    priority: Optional[str]
    status: str
    due_date: Optional[datetime]
    created_at: datetime
    completed_at: Optional[datetime]
    external_task_id: Optional[str]

    model_config = {"from_attributes": True}


# ─── Conversations ────────────────────────────────────────────────────────────
class ConversationCreateRequest(BaseModel):
    channel: str = Field(default="WEB", pattern="^(WEB|MOBILE|VOICE)$")


class ConversationResponse(BaseModel):
    conversation_id: int
    user_id: int
    start_time: datetime
    end_time: Optional[datetime]
    status: str
    channel: str

    model_config = {"from_attributes": True}


class MessageCreateRequest(BaseModel):
    message_text: str = Field(..., min_length=1, max_length=1000)
    sender: str = Field(default="user", pattern="^(user|system|assistant)$")

class SimpleMessageResponse(BaseModel):
    message: str

class MessageResponse(BaseModel):
    message_id: str
    conversation_id: str
    sender: str
    message_text: str
    timestamp: datetime
    intent: str
    entities: Dict[str, Any]


class AIConversationRequest(BaseModel):
    conversation_id: int
    user_message: str = Field(..., min_length=1, max_length=1000)


class AIConversationResponse(BaseModel):
    conversation_id: int
    user_message_id: int
    ai_message_id: int
    ai_response: str
    intent: Optional[str]
    entities: Optional[dict]
    task_created: Optional[TaskResponse]
    recommendations: Optional[List[str]]


# ─── Memory ───────────────────────────────────────────────────────────────────
class MemoryCreateRequest(BaseModel):
    key: str = Field(..., max_length=100)
    value: str
    source: Optional[str] = None
    consent_given: bool = False


class MemoryResponse(BaseModel):
    memory_id: int
    user_id: int
    key: str
    value: Optional[str]
    source: Optional[str]
    created_at: datetime
    consent_given: bool

    model_config = {"from_attributes": True}


# ─── Notifications ────────────────────────────────────────────────────────────
class NotificationCreateRequest(BaseModel):
    message: str = Field(..., max_length=500)
    type: Optional[str] = None
    scheduled_time: Optional[datetime] = None
    task_id: Optional[int] = None


class NotificationResponse(BaseModel):
    notification_id: int
    user_id: int
    message: str
    type: Optional[str]
    scheduled_time: Optional[datetime]
    status: str
    delivery_status: str
    task_id: Optional[int]

    model_config = {"from_attributes": True}


# ─── Subscriptions ────────────────────────────────────────────────────────────
class SubscriptionCreateRequest(BaseModel):
    plan_type: str = Field(..., pattern="^(monthly|annual)$")


class SubscriptionResponse(BaseModel):
    subscription_id: int
    user_id: int
    plan_type: str
    status: str
    auto_renew: bool
    start_date: datetime
    end_date: datetime
    stripe_subscription_id: Optional[str]

    model_config = {"from_attributes": True}


class CheckoutSessionResponse(BaseModel):
    checkout_url: str
    session_id: str


# ─── Payments ─────────────────────────────────────────────────────────────────
class PaymentResponse(BaseModel):
    payment_id: int
    user_id: int
    amount: float
    payment_status: str
    payment_method: Optional[str]
    transaction_id: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ─── Feedback ─────────────────────────────────────────────────────────────────
class FeedbackCreateRequest(BaseModel):
    conversation_id: int
    rating: int = Field(..., ge=1, le=5)
    feedback: Optional[str] = Field(None, max_length=500)


class FeedbackResponse(BaseModel):
    feedback_id: int
    user_id: int
    conversation_id: int
    rating: int
    feedback: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ─── Integrations ─────────────────────────────────────────────────────────────
class IntegrationCreateRequest(BaseModel):
    app_name: str
    access_token: str
    refresh_token: Optional[str] = None
    token_expires_at: Optional[datetime] = None


class IntegrationResponse(BaseModel):
    integration_id: int
    user_id: int
    app_name: str
    status: str
    connected_at: datetime
    token_expires_at: Optional[datetime]

    model_config = {"from_attributes": True}


# ─── Admin ────────────────────────────────────────────────────────────────────
class AdminUserUpdateRequest(BaseModel):
    role: Optional[str] = Field(None, pattern="^(admin|user)$")
    user_type: Optional[str] = Field(None, pattern="^(admin|user)$")
    is_verified: Optional[bool] = None
    subscription_type: Optional[str] = None


class AdminDashboardStats(BaseModel):
    total_users: int
    active_users_today: int
    total_conversations: int
    total_tasks: int
    task_completion_rate: float
    active_subscriptions: int
    total_revenue: float
    avg_feedback_rating: float
    error_rate: float


class AuditLogResponse(BaseModel):
    log_id: int
    user_id: Optional[int]
    admin_id: Optional[int]
    action_type: str
    entity_type: Optional[str]
    entity_id: Optional[str]
    ip_address: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ─── Helpdesk ─────────────────────────────────────────────────────────────────
class TicketCreateRequest(BaseModel):
    subject: str = Field(..., max_length=255)
    description: str = Field(..., max_length=2000)
    priority: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
