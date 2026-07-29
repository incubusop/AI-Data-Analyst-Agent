"""
Business Insight Agent — translates technical analysis into business language.

Receives all previous agent outputs and generates actionable
business insights, opportunities, risks, and KPI suggestions.
"""

import json
import logging
from typing import Any, Dict

from backend.agents.base_agent import BaseAgent, AgentOutput

logger = logging.getLogger(__name__)


class BusinessInsightAgent(BaseAgent):
    agent_name = "Business Insight Agent"
    prompt_file = "business_insight.md"

    async def execute(self, context: Dict[str, Any]) -> AgentOutput:
        """Generate business insights from all analysis results."""
        try:
            # Build a compact business context from all agent outputs
            biz_context = {
                "dataset_context": {
                    "filename": context.get("filename", "dataset"),
                    "rows": context.get("quality_result", {}).get("total_rows", 0),
                    "columns": context.get("quality_result", {}).get("total_columns", 0),
                },
                "quality_insights": self._extract_quality_summary(
                    context.get("quality_insights", {})
                ),
                "eda_insights": self._extract_eda_summary(
                    context.get("eda_insights", {})
                ),
                "ml_insights": self._extract_ml_summary(
                    context.get("ml_insights", {})
                ),
            }

            user_message = (
                "Based on the following analysis results, generate actionable "
                "business insights, opportunities, risks, and KPI suggestions.\n\n"
                f"```json\n{json.dumps(biz_context, indent=2)}\n```"
            )

            result = await self._invoke_llm(user_message, json_mode=True)

            if result.get("parse_error"):
                return self._build_failure(f"Failed to parse response: {result.get('error', 'Unknown')}")

            return self._build_success(result)

        except Exception as e:
            return self._build_failure(str(e))

    def _extract_quality_summary(self, quality_insights: Any) -> Dict[str, Any]:
        """Extract key points from quality agent output."""
        if not isinstance(quality_insights, dict):
            return {"summary": "Quality analysis not available"}
        return {
            "quality_grade": quality_insights.get("quality_grade", "N/A"),
            "overall_assessment": quality_insights.get("overall_assessment", ""),
            "issues_count": len(quality_insights.get("issues", [])),
            "top_issues": [
                i.get("issue", "") for i in quality_insights.get("issues", [])[:3]
            ],
        }

    def _extract_eda_summary(self, eda_insights: Any) -> Dict[str, Any]:
        """Extract key findings from EDA agent output."""
        if not isinstance(eda_insights, dict):
            return {"summary": "EDA not available"}
        return {
            "key_findings_count": len(eda_insights.get("key_findings", [])),
            "top_findings": [
                f.get("finding", "") for f in eda_insights.get("key_findings", [])[:3]
            ],
            "summary": eda_insights.get("summary", ""),
        }

    def _extract_ml_summary(self, ml_insights: Any) -> Dict[str, Any]:
        """Extract ML recommendations summary."""
        if not isinstance(ml_insights, dict):
            return {"summary": "ML analysis not available"}
        recommended = ml_insights.get("recommended_approach", {})
        return {
            "problem_analysis": ml_insights.get("problem_analysis", ""),
            "primary_model": recommended.get("primary_model", "N/A"),
            "expected_performance": recommended.get("expected_performance", "N/A"),
        }
