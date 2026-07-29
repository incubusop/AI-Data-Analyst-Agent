"""
Report Agent — merges all agent outputs into a professional Markdown report.

This is the final agent in the pipeline. It receives everything
and produces a cohesive, multi-section report.
"""

import json
import logging
from typing import Any, Dict

from backend.agents.base_agent import BaseAgent, AgentOutput

logger = logging.getLogger(__name__)


class ReportAgent(BaseAgent):
    agent_name = "Report Agent"
    prompt_file = "report.md"

    async def execute(self, context: Dict[str, Any]) -> AgentOutput:
        """Generate the final comprehensive report."""
        try:
            # Build the complete context for report generation
            report_context = {
                "filename": context.get("filename", "dataset"),
                "rows": context.get("quality_result", {}).get("total_rows", 0),
                "columns": context.get("quality_result", {}).get("total_columns", 0),
                "quality_insights": self._safe_get(context, "quality_insights"),
                "eda_insights": self._safe_get(context, "eda_insights"),
                "viz_insights": self._safe_get(context, "viz_insights"),
                "ml_insights": self._safe_get(context, "ml_insights"),
                "business_insights": self._safe_get(context, "business_insights"),
            }

            user_message = (
                "Generate a comprehensive analysis report by merging all the following "
                "agent outputs into a cohesive, professional Markdown document.\n\n"
                f"```json\n{json.dumps(report_context, indent=2, default=str)}\n```"
            )

            result = await self._invoke_llm(user_message, json_mode=True)

            if result.get("parse_error"):
                # Try non-JSON mode as fallback (report may come as plain markdown)
                raw = await self.llm.generate(
                    system_prompt=self.system_prompt,
                    user_message=user_message,
                    json_mode=False,
                )
                return self._build_success({"report": raw})

            return self._build_success(result)

        except Exception as e:
            return self._build_failure(str(e))

    @staticmethod
    def _safe_get(context: Dict[str, Any], key: str) -> Any:
        """Safely get agent output, handling string-encoded JSON."""
        value = context.get(key)
        if isinstance(value, str):
            try:
                return json.loads(value)
            except (json.JSONDecodeError, TypeError):
                return {"raw": value}
        return value or {"status": "not available"}
