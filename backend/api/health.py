"""
Health check API route.

GET /api/health — returns system status.
"""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter

from backend.models.schemas import HealthResponse
from backend.config.settings import get_settings
from backend.services.llm_client import get_llm_client

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="System health check",
)
async def health_check():
    """Check system health: database, LLM configuration, version."""
    settings = get_settings()
    llm = get_llm_client()

    # Check database
    db_status = "connected"
    try:
        from backend.database.connection import get_db
        db = await get_db()
        await db.execute("SELECT 1")
    except Exception as e:
        db_status = f"error: {str(e)[:100]}"

    return HealthResponse(
        status="healthy" if db_status == "connected" else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        database=db_status,
        llm_configured=llm.is_configured(),
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
