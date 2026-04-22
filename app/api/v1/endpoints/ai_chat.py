"""
AI Conversational endpoint - the core interaction hub.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timezone
from typing import Optional

from app.db.database import get_db
from app.models.models import User, Conversation, Message, Task, Memory, Notification
from app.schemas.schemas import AIConversationRequest, AIConversationResponse, TaskResponse
from app.core.dependencies import get_current_user
from app.services.ai_service import process_conversation_message

router = APIRouter(prefix="/ai", tags=["AI Assistant"])


@router.post("/chat", response_model=AIConversationResponse)
async def chat(
    payload: AIConversationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Main AI chat endpoint. Processes user message, detects intent,
    extracts entities, creates tasks if needed, returns AI response.
    """
    # Verify conversation ownership
    conv_result = await db.execute(
        select(Conversation).where(
            Conversation.conversation_id == payload.conversation_id,
            Conversation.user_id == current_user.user_id,
        )
    )
    conversation = conv_result.scalar_one_or_none()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Load conversation history
    history_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == payload.conversation_id)
        .order_by(Message.timestamp)
        .limit(20)
    )
    history = [
        {"sender": m.sender, "message_text": m.message_text}
        for m in history_result.scalars().all()
    ]

    # Load user memories (premium only)
    user_memories = []
    if current_user.subscription_type in ("monthly", "annual"):
        mem_result = await db.execute(
            select(Memory)
            .where(Memory.user_id == current_user.user_id, Memory.consent_given == True)
            .limit(10)
        )
        user_memories = [{"key": m.key, "value": m.value} for m in mem_result.scalars().all()]

    # Store user message
    user_msg = Message(
        conversation_id=payload.conversation_id,
        sender="user",
        message_text=payload.user_message,
    )
    db.add(user_msg)
    await db.flush()

    # Process with AI
    ai_result = await process_conversation_message(
        user_message=payload.user_message,
        conversation_history=history,
        user_name=current_user.name,
        user_memories=user_memories if user_memories else None,
    )

    # Store AI response
    ai_msg = Message(
        conversation_id=payload.conversation_id,
        sender="assistant",
        message_text=ai_result.get("response", ""),
        intent=ai_result.get("intent"),
        entities=str(ai_result.get("entities", {})),
    )
    db.add(ai_msg)
    await db.flush()

    # Create task if AI recommends it
    created_task: Optional[Task] = None
    task_data = ai_result.get("create_task", {})
    if task_data and task_data.get("title"):
        due_date = None
        if task_data.get("due_date"):
            try:
                due_date = datetime.fromisoformat(task_data["due_date"].replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                pass

        created_task = Task(
            user_id=current_user.user_id,
            title=task_data["title"],
            description=task_data.get("description", "AI-generated task"),
            priority=task_data.get("priority", "MEDIUM"),
            due_date=due_date,
            conversation_id=payload.conversation_id,
            status="PENDING",
        )
        db.add(created_task)
        await db.flush()

        # Auto-create notification for the task
        if due_date:
            notif = Notification(
                user_id=current_user.user_id,
                message=f"Task reminder: {created_task.title}",
                type="task_reminder",
                scheduled_time=due_date,
                task_id=created_task.task_id,
            )
            db.add(notif)

        # Store in memory for premium users
        if current_user.subscription_type in ("monthly", "annual"):
            memory = Memory(
                user_id=current_user.user_id,
                key=f"task_{ai_result.get('intent', 'task')}",
                value=task_data["title"],
                source="ai_chat",
                consent_given=True,
            )
            db.add(memory)

    return AIConversationResponse(
        conversation_id=payload.conversation_id,
        user_message_id=user_msg.message_id,
        ai_message_id=ai_msg.message_id,
        ai_response=ai_result.get("response", ""),
        intent=ai_result.get("intent"),
        entities=ai_result.get("entities"),
        task_created=TaskResponse.model_validate(created_task) if created_task else None,
        recommendations=ai_result.get("recommendations", []),
    )


@router.post("/execute-task/{task_id}")
async def execute_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Execute a task via the relevant integration (Outlook, Exchange, Jira, Trello).
    """
    from app.models.models import Integration
    result = await db.execute(
        select(Task).where(Task.task_id == task_id, Task.user_id == current_user.user_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # Get integration if linked
    integration = None
    if task.integration_id:
        int_result = await db.execute(
            select(Integration).where(Integration.integration_id == task.integration_id)
        )
        integration = int_result.scalar_one_or_none()

    task.status = "IN_PROGRESS"
    db.add(task)

    return {
        "task_id": task_id,
        "status": "executing",
        "integration": integration.app_name if integration else None,
        "message": f"Task '{task.title}' is being executed",
    }
