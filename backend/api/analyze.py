"""
Analysis API route.

POST /api/analyze — triggers the full multi-agent analysis pipeline.
GET  /api/analyze/{id}/status — poll for progress.
GET  /api/analyze/{id} — get full results.
"""

import logging
from fastapi import APIRouter, HTTPException, BackgroundTasks

from backend.models.schemas import AnalyzeRequest, AnalysisStatus, AnalysisResponse, ErrorResponse
from backend.database.models import get_analysis, update_analysis_status
from backend.agents.orchestrator import Orchestrator

logger = logging.getLogger(__name__)
router = APIRouter()

# Singleton orchestrator
_orchestrator = Orchestrator()


@router.post(
    "/analyze",
    response_model=AnalysisStatus,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Start analysis pipeline",
)
async def start_analysis(request: AnalyzeRequest, background_tasks: BackgroundTasks):
    """
    Trigger the full multi-agent analysis pipeline.

    The analysis runs in the background. Use GET /analyze/{id}/status to poll.
    """
    analysis = await get_analysis(request.analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found. Upload a file first.")

    if analysis["status"] == "processing":
        return AnalysisStatus(
            analysis_id=request.analysis_id,
            status="processing",
            message="Analysis is already in progress",
        )

    # Start analysis in background
    background_tasks.add_task(
        _orchestrator.run_analysis,
        analysis_id=request.analysis_id,
        file_path=analysis["file_path"],
        filename=analysis["original_filename"],
    )

    await update_analysis_status(request.analysis_id, "processing")

    return AnalysisStatus(
        analysis_id=request.analysis_id,
        status="processing",
        message="Analysis pipeline started. Poll /analyze/{id}/status for progress.",
    )


@router.get(
    "/analyze/{analysis_id}/status",
    response_model=AnalysisStatus,
    summary="Get analysis status",
)
async def get_analysis_status(analysis_id: str):
    """Poll the current status of an analysis."""
    analysis = await get_analysis(analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")

    return AnalysisStatus(
        analysis_id=analysis_id,
        status=analysis["status"],
        message=analysis.get("error_message") or "",
    )


@router.get(
    "/analyze/{analysis_id}",
    response_model=AnalysisResponse,
    summary="Get full analysis results",
)
async def get_analysis_results(analysis_id: str):
    """Get the complete analysis results including all agent outputs."""
    import json

    analysis = await get_analysis(analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")

    def _parse_json_field(field_value):
        if field_value is None:
            return None
        if isinstance(field_value, str):
            try:
                return json.loads(field_value)
            except json.JSONDecodeError:
                return field_value
        return field_value

    return AnalysisResponse(
        analysis_id=analysis_id,
        status=analysis["status"],
        filename=analysis["original_filename"],
        rows=analysis["row_count"] or 0,
        columns=analysis["column_count"] or 0,
        data_quality=_parse_json_field(analysis.get("quality_result")),
        eda=_parse_json_field(analysis.get("eda_result")),
        charts=_parse_json_field(analysis.get("charts_result")),
        ml_recommendations=_parse_json_field(analysis.get("ml_result")),
        quality_insights=_safe_str(analysis.get("quality_insights")),
        eda_insights=_safe_str(analysis.get("eda_insights")),
        viz_insights=_safe_str(analysis.get("viz_insights")),
        ml_insights=_safe_str(analysis.get("ml_insights")),
        business_insights=_safe_str(analysis.get("business_insights")),
        report=_safe_str(analysis.get("report")),
    )


def _safe_str(val) -> str | None:
    """Convert a value to string or None."""
    if val is None:
        return None
    return str(val) if not isinstance(val, str) else val
