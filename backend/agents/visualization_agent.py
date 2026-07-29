"""
Visualization Agent — explains generated charts and recommends dashboard layout.

Receives chart metadata and dataset info,
uses LLM to generate explanations and storytelling narrative.
"""

import json
import logging
from typing import Any, Dict

from backend.agents.base_agent import BaseAgent, AgentOutput

logger = logging.getLogger(__name__)


class VisualizationAgent(BaseAgent):
    agent_name = "Visualization Agent"
    prompt_file = "visualization.md"

    async def execute(self, context: Dict[str, Any]) -> AgentOutput:
        """Generate chart explanations and dashboard layout recommendations."""
        charts = context.get("charts_result", [])
        quality = context.get("quality_result", {})
        eda = context.get("eda_result", {})

        try:
            # Build minimal context for LLM (no full plotly data)
            chart_summary = [
                {"chart_id": c.get("chart_id", ""), "title": c.get("title", ""), "chart_type": c.get("chart_type", "")}
                for c in charts
            ] if isinstance(charts, list) else []

            viz_context = {
                "dataset_info": {
                    "rows": quality.get("total_rows", 0),
                    "columns": quality.get("total_columns", 0),
                    "numeric_cols": quality.get("type_summary", {}).get("numeric", 0),
                    "categorical_cols": quality.get("type_summary", {}).get("categorical", 0),
                },
                "chart_types_generated": chart_summary,
                "quality_score": quality.get("quality_score", 0),
                "top_correlations": eda.get("top_correlations", [])[:5],
            }

            user_message = (
                "Based on the following dataset info and generated charts, "
                "provide chart explanations, dashboard layout, and a storytelling narrative.\n\n"
                f"```json\n{json.dumps(viz_context, indent=2)}\n```"
            )

            result = await self._invoke_llm(user_message, json_mode=True)

            if result.get("parse_error"):
                return self._build_failure(f"Failed to parse response: {result.get('error', 'Unknown')}")

            return self._build_success(result)

        except Exception as e:
            return self._build_failure(str(e))
