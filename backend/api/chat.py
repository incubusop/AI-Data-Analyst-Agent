"""
Chat API route.

POST /api/chat — ask questions about your dataset.
Uses the pre-computed analysis summary as context for the LLM.
"""

import json
import logging
from typing import Any, Dict

from fastapi import APIRouter, HTTPException

from backend.models.schemas import ChatRequest, ChatResponse, ChatMessage, ErrorResponse
from backend.database.models import get_analysis, save_chat_message, get_chat_history
from backend.services.llm_client import get_llm_client

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/chat",
    response_model=ChatResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Chat with your dataset",
)
async def chat_with_dataset(request: ChatRequest):
    """
    Ask a question about the uploaded dataset.

    The AI uses the pre-computed analysis summary to answer questions.
    Conversation history is maintained per analysis.
    """
    llm = get_llm_client()

    if not llm.is_configured():
        raise HTTPException(
            status_code=503,
            detail="LLM not configured. Add GROQ_API_KEY to your .env file.",
        )

    # Fetch analysis
    analysis = await get_analysis(request.analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")

    if analysis["status"] not in ("completed", "completed_with_warnings"):
        raise HTTPException(
            status_code=400,
            detail="Analysis not complete. Run analysis first.",
        )

    # Build system prompt with analysis context
    system_prompt = _build_chat_system_prompt(analysis)

    # Get conversation history
    history = await get_chat_history(request.analysis_id, limit=20)

    # Build messages array
    messages = [{"role": "system", "content": system_prompt}]
    for msg in history:
        messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": request.message})

    # Save user message
    await save_chat_message(request.analysis_id, "user", request.message)

    try:
        # Generate response
        response_text = await llm.chat(messages=messages)

        # Save assistant response
        await save_chat_message(request.analysis_id, "assistant", response_text)

        # Get updated history
        updated_history = await get_chat_history(request.analysis_id, limit=50)

        return ChatResponse(
            response=response_text,
            history=[
                ChatMessage(role=m["role"], content=m["content"], created_at=m.get("created_at"))
                for m in updated_history
            ],
        )

    except Exception as e:
        logger.error("Chat failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)[:200]}")


def _build_chat_system_prompt(analysis: Dict[str, Any]) -> str:
    """Build a system prompt with the analysis summary for chat context."""
    # Load the chat prompt template
    from backend.config.settings import get_settings
    settings = get_settings()
    prompt_path = settings.prompts_path / "chat.md"

    if prompt_path.exists():
        base_prompt = prompt_path.read_text(encoding="utf-8")
    else:
        base_prompt = "You are a helpful data analyst assistant."

    # Append analysis summary
    summary_parts = [
        f"\n\n## Dataset Context\n",
        f"- **File:** {analysis.get('original_filename', 'Unknown')}",
        f"- **Size:** {analysis.get('row_count', '?')} rows × {analysis.get('column_count', '?')} columns",
    ]

    # Add quality summary
    quality = _safe_parse(analysis.get("quality_insights"))
    if quality:
        summary_parts.append(f"\n### Data Quality\n{json.dumps(quality, indent=2)[:1500]}")

    # Add EDA summary
    eda = _safe_parse(analysis.get("eda_insights"))
    if eda:
        summary_parts.append(f"\n### EDA Findings\n{json.dumps(eda, indent=2)[:1500]}")

    # Add ML summary
    ml = _safe_parse(analysis.get("ml_insights"))
    if ml:
        summary_parts.append(f"\n### ML Recommendations\n{json.dumps(ml, indent=2)[:1000]}")

    # Add business insights
    biz = _safe_parse(analysis.get("business_insights"))
    if biz:
        summary_parts.append(f"\n### Business Insights\n{json.dumps(biz, indent=2)[:1000]}")

    return base_prompt + "\n".join(summary_parts)


def _safe_parse(value: Any) -> Any:
    """Parse JSON string if needed."""
    if value is None:
        return None
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return {"summary": value[:500]}
    return value
