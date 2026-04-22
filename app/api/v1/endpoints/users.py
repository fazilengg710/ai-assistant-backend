"""
User profile, tasks, conversations, memory, and notifications endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update
from datetime import datetime, timezone
from typing import List, Optional

from app.db.database import get_db
from app.models.models import User, Task, Conversation, Message, Memory, Notification, AuditLog
from app.schemas.schemas import (
    UserResponse, UserUpdateRequest, ChangePasswordRequest,
    TaskCreateRequest, TaskUpdateRequest, TaskResponse,
    ConversationCreateRequest, ConversationResponse,
    MessageCreateRequest, MessageResponse,
    MemoryCreateRequest, MemoryResponse,
    NotificationCreateRequest, NotificationResponse,
    AIConversationRequest, AIConversationResponse,
    FeedbackCreateRequest, FeedbackResponse,
    MessageResponse as MsgResponse,
)
from app.core.dependencies import get_current_user, get_premium_user
from app.core.security import get_password_hash, verify_password
from app.models.models import AIFeedback

# ─── Users Router ──────────────────────────────────────────────────────────────
users_router = APIRouter(prefix="/users", tags=["Users"])


@users_router.get("/me", response_model=UserResponse)
async def get_my_profile(current_user: User = Depends(get_current_user)):
    return current_user


@users_router.patch("/me", response_model=UserResponse)
async def update_profile(
    payload: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.name:
        current_user.name = payload.name
    if payload.phone is not None:
        current_user.phone = payload.phone
    db.add(current_user)
    return current_user


@users_router.post("/me/change-password", response_model=MsgResponse)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    current_user.password_hash = get_password_hash(payload.new_password)
    current_user.password_changed_at = datetime.now(timezone.utc)
    db.add(AuditLog(user_id=current_user.user_id, action_type="PASSWORD_CHANGE", entity_type="USER", entity_id=str(current_user.user_id)))
    return MsgResponse(message="Password changed successfully")


# ─── Tasks Router ──────────────────────────────────────────────────────────────
tasks_router = APIRouter(prefix="/tasks", tags=["Tasks"])


@tasks_router.post("/", response_model=TaskResponse, status_code=201)
async def create_task(
    payload: TaskCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task = Task(user_id=current_user.user_id, **payload.model_dump())
    db.add(task)
    await db.flush()
    return task


@tasks_router.get("/", response_model=List[TaskResponse])
async def list_tasks(
    status: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(Task).where(Task.user_id == current_user.user_id)
    if status:
        q = q.where(Task.status == status)
    if priority:
        q = q.where(Task.priority == priority)
    q = q.offset((page - 1) * size).limit(size).order_by(Task.created_at.desc())
    result = await db.execute(q)
    return result.scalars().all()


@tasks_router.get("/{task_id}", response_model=TaskResponse)
async def get_task(task_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.task_id == task_id, Task.user_id == current_user.user_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@tasks_router.patch("/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: int,
    payload: TaskUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Task).where(Task.task_id == task_id, Task.user_id == current_user.user_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(task, field, value)
    if payload.status == "COMPLETED" and not task.completed_at:
        task.completed_at = datetime.now(timezone.utc)
    db.add(task)
    return task


@tasks_router.delete("/{task_id}", response_model=MsgResponse)
async def delete_task(task_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.task_id == task_id, Task.user_id == current_user.user_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    await db.delete(task)
    return MsgResponse(message="Task deleted")


# ─── Conversations Router ──────────────────────────────────────────────────────
conversations_router = APIRouter(prefix="/conversations", tags=["Conversations"])


@conversations_router.post("/", response_model=ConversationResponse, status_code=201)
async def start_conversation(
    payload: ConversationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = Conversation(user_id=current_user.user_id, channel=payload.channel)
    db.add(conv)
    await db.flush()
    return conv


@conversations_router.get("/", response_model=List[ConversationResponse])
async def list_conversations(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(Conversation).where(Conversation.user_id == current_user.user_id)\
        .offset((page - 1) * size).limit(size).order_by(Conversation.start_time.desc())
    result = await db.execute(q)
    return result.scalars().all()


@conversations_router.get("/{conversation_id}/messages", response_model=List[MessageResponse])
async def get_messages(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Verify ownership
    conv_result = await db.execute(
        select(Conversation).where(Conversation.conversation_id == conversation_id, Conversation.user_id == current_user.user_id)
    )
    if not conv_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Conversation not found")

    result = await db.execute(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.timestamp)
    )
    return result.scalars().all()


@conversations_router.post("/{conversation_id}/messages", response_model=MessageResponse, status_code=201)
async def add_message(
    conversation_id: int,
    payload: MessageCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv_result = await db.execute(
        select(Conversation).where(Conversation.conversation_id == conversation_id, Conversation.user_id == current_user.user_id)
    )
    if not conv_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Conversation not found")

    msg = Message(conversation_id=conversation_id, **payload.model_dump())
    db.add(msg)
    await db.flush()
    return msg


@conversations_router.post("/{conversation_id}/end", response_model=ConversationResponse)
async def end_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Conversation).where(Conversation.conversation_id == conversation_id, Conversation.user_id == current_user.user_id)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conv.status = "COMPLETED"
    conv.end_time = datetime.now(timezone.utc)
    db.add(conv)
    return conv


# ─── Memory Router ─────────────────────────────────────────────────────────────
memory_router = APIRouter(prefix="/memory", tags=["Memory"])


@memory_router.post("/", response_model=MemoryResponse, status_code=201)
async def create_memory(
    payload: MemoryCreateRequest,
    current_user: User = Depends(get_premium_user),
    db: AsyncSession = Depends(get_db),
):
    """Memory storage is only available for premium subscribers."""
    memory = Memory(user_id=current_user.user_id, **payload.model_dump())
    db.add(memory)
    await db.flush()
    return memory


@memory_router.get("/", response_model=List[MemoryResponse])
async def list_memories(
    current_user: User = Depends(get_premium_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Memory).where(Memory.user_id == current_user.user_id).order_by(Memory.created_at.desc()))
    return result.scalars().all()


@memory_router.delete("/{memory_id}", response_model=MsgResponse)
async def delete_memory(memory_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Memory).where(Memory.memory_id == memory_id, Memory.user_id == current_user.user_id))
    mem = result.scalar_one_or_none()
    if not mem:
        raise HTTPException(status_code=404, detail="Memory not found")
    await db.delete(mem)
    return MsgResponse(message="Memory deleted")


# ─── Notifications Router ──────────────────────────────────────────────────────
notifications_router = APIRouter(prefix="/notifications", tags=["Notifications"])


@notifications_router.get("/", response_model=List[NotificationResponse])
async def list_notifications(
    unread_only: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(Notification).where(Notification.user_id == current_user.user_id)
    if unread_only:
        q = q.where(Notification.status == "UNREAD")
    result = await db.execute(q.order_by(Notification.scheduled_time.desc()))
    return result.scalars().all()


@notifications_router.patch("/{notification_id}/read", response_model=MsgResponse)
async def mark_read(notification_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Notification).where(Notification.notification_id == notification_id, Notification.user_id == current_user.user_id)
    )
    notif = result.scalar_one_or_none()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.status = "READ"
    db.add(notif)
    return MsgResponse(message="Marked as read")


# ─── Feedback Router ───────────────────────────────────────────────────────────
feedback_router = APIRouter(prefix="/feedback", tags=["AI Feedback"])


@feedback_router.post("/", response_model=FeedbackResponse, status_code=201)
async def submit_feedback(
    payload: FeedbackCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    fb = AIFeedback(user_id=current_user.user_id, **payload.model_dump())
    db.add(fb)
    await db.flush()
    return fb
