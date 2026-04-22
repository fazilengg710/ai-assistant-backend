"""
AI Conversation Service - Intent recognition, entity extraction, task generation.
"""
from typing import Optional, List
import json
from app.core.config import settings


SYSTEM_PROMPT = """You are an AI Personal Assistant. Your job is to:
1. Understand the user's intent (schedule_meeting, draft_email, create_task, set_reminder, general_query)
2. Extract key entities (participants, dates, times, subjects, priorities)
3. Generate a helpful response and optionally create a task
4. Provide personalized recommendations

Always respond in this exact JSON format:
{
  "intent": "<detected_intent>",
  "entities": {
    "action": "<action>",
    "participants": ["<name1>", "<name2>"],
    "datetime": "<ISO datetime or null>",
    "subject": "<subject or null>",
    "priority": "<LOW|MEDIUM|HIGH|CRITICAL or null>",
    "integration": "<outlook|exchange|jira|trello or null>"
  },
  "response": "<human-friendly response to the user>",
  "create_task": {
    "title": "<task title or null>",
    "description": "<task description or null>",
    "priority": "<priority or null>",
    "due_date": "<ISO datetime or null>"
  },
  "recommendations": ["<suggestion1>", "<suggestion2>"]
}
"""


async def process_conversation_message(
    user_message: str,
    conversation_history: List[dict],
    user_name: str,
    user_memories: Optional[List[dict]] = None,
) -> dict:
    """
    Send user message to OpenAI and get structured AI response.
    """
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

        # Build messages list
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        # Add memory context if available
        if user_memories:
            memory_context = "\n".join([f"- {m['key']}: {m['value']}" for m in user_memories[:10]])
            messages.append({
                "role": "system",
                "content": f"User context from memory:\n{memory_context}"
            })

        # Add conversation history (last 10 messages)
        for msg in conversation_history[-10:]:
            messages.append({"role": msg["sender"], "content": msg["message_text"]})

        messages.append({"role": "user", "content": user_message})

        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=1000,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content
        return json.loads(content)

    except Exception as e:
        # Fallback response if OpenAI is unavailable
        return {
            "intent": "general_query",
            "entities": {},
            "response": f"I'm here to help! You said: '{user_message}'. How can I assist you further?",
            "create_task": {"title": None, "description": None, "priority": None, "due_date": None},
            "recommendations": ["Schedule a meeting", "Create a task", "Draft an email"],
        }


async def generate_smart_reminders(task_title: str, due_date: str) -> List[str]:
    """Generate smart reminder messages for a task."""
    return [
        f"Reminder: '{task_title}' is due on {due_date}",
        f"Follow-up: Have you started working on '{task_title}'?",
        f"Upcoming deadline: '{task_title}' needs your attention",
    ]
