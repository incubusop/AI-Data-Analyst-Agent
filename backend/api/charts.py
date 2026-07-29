"""
Charts API route.

GET /api/charts/{analysis_id} — returns Plotly JSON chart specs.
"""

import json
import logging
from typing import List

from fastapi import APIRouter, HTTPException

from backend.models.schemas import ChartSpec, ErrorResponse
from backend.database.models import get_analysis

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/charts/{analysis_id}",
    response_model=List[ChartSpec],
    responses={404: {"model": ErrorResponse}},
    summary="Get chart specifications",
)
async def get_charts(analysis_id: str):
    """Get all Plotly chart JSON specs for client-side rendering."""
    analysis = await get_analysis(analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")

    charts_data = analysis.get("charts_result")
    if not charts_data:
        raise HTTPException(status_code=404, detail="Charts not generated yet")

    # Parse from stored JSON string
    if isinstance(charts_data, str):
        try:
            charts_data = json.loads(charts_data)
        except json.JSONDecodeError:
            raise HTTPException(status_code=500, detail="Failed to parse chart data")

    if not isinstance(charts_data, list):
        raise HTTPException(status_code=500, detail="Invalid chart data format")

    return [ChartSpec(**chart) for chart in charts_data]
