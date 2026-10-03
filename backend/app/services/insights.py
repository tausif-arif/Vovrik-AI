import uuid
import json
from datetime import datetime, timedelta, UTC
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.tracing import ContentGap
from app.models.outcomes import Feedback
from app.llm.router import LLMRouter
from app.llm.base import Message

async def generate_insights(tenant_id: uuid.UUID, session: AsyncSession, llm: LLMRouter) -> list[dict]:
    # 1. Deterministic Data Collection
    now = datetime.now(UTC)
    last_week = now - timedelta(days=7)
    
    # Compute content gaps count
    gaps_result = await session.execute(
        select(func.count()).select_from(ContentGap)
        .where(ContentGap.tenant_id == tenant_id)
        .where(ContentGap.created_at >= last_week)
    )
    gaps_count = gaps_result.scalar_one()

    # Compute negative feedback count
    feedback_result = await session.execute(
        select(func.count()).select_from(Feedback)
        .where(Feedback.tenant_id == tenant_id)
        .where(Feedback.rating <= 2)
        .where(Feedback.created_at >= last_week)
    )
    negative_feedback = feedback_result.scalar_one()

    # If no data, return empty insights
    if gaps_count == 0 and negative_feedback == 0:
        return []

    # 2. LLM Narration
    prompt = f"""
    You are an AI analyst reviewing weekly metrics for a business's AI agent.
    
    Data from the last 7 days:
    - New unanswered questions (content gaps): {gaps_count}
    - Negative feedback ratings (1 or 2 stars): {negative_feedback}

    Generate exactly 1 or 2 prioritized, actionable insights in JSON format.
    Return a list of JSON objects with these fields:
    - title: Short, engaging title.
    - description: A clear, data-backed narration of what the numbers mean and what action the owner should take. Do not invent numbers.
    - severity: "high", "medium", or "low".

    Example output:
    [
      {{"title": "Unanswered Questions Detected", "description": "There were {gaps_count} new questions the agent couldn't answer. Add answers to the knowledge base to improve the agent.", "severity": "high"}}
    ]
    
    ONLY output the raw JSON array.
    """
    
    messages = [Message(role="user", content=prompt)]
    
    try:
        completion = await llm.complete(
            messages=messages,
            purpose="summarize",
            temperature=0.0
        )
        # Parse the JSON response
        response_text = completion.message.content.strip()
        if response_text.startswith("```json"):
            response_text = response_text[7:-3]
        insights = json.loads(response_text)
    except Exception as e:
        # Fallback to deterministic if LLM fails
        insights = []
        if gaps_count > 0:
            insights.append({
                "title": "Content gaps detected",
                "description": f"You have {gaps_count} unanswered questions from the last 7 days. Please review and train your agent.",
                "severity": "high"
            })
        if negative_feedback > 0:
            insights.append({
                "title": "Negative feedback received",
                "description": f"You received {negative_feedback} low ratings. Please review the conversations.",
                "severity": "medium"
            })
            
    # Add deterministic IDs and paths
    final_insights = []
    for idx, ins in enumerate(insights):
        if "gap" in ins.get("title", "").lower() or "question" in ins.get("title", "").lower():
            path = "/dashboard/train?tab=gaps"
            type_str = "unanswered"
        else:
            path = "/dashboard/conversations"
            type_str = "low-rated"
            
        final_insights.append({
            "id": f"insight_{idx}",
            "type": type_str,
            "title": ins.get("title", "Insight"),
            "description": ins.get("description", ""),
            "count": gaps_count if type_str == "unanswered" else negative_feedback,
            "path": path,
            "severity": ins.get("severity", "medium")
        })
        
    return final_insights
