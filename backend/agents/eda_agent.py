"""
EDA Agent — interprets pre-computed statistical analysis.

Receives EDAResult from statistical_analyzer.py,
sends to LLM for pattern interpretation and insight generation.
"""

import json
import logging
from typing import Any, Dict

from backend.agents.base_agent import BaseAgent, AgentOutput

logger = logging.getLogger(__name__)


class EDAAgent(BaseAgent):
    agent_name = "EDA Agent"
    prompt_file = "eda.md"

    async def execute(self, context: Dict[str, Any]) -> AgentOutput:
        """Interpret EDA results using LLM."""
        eda_data = context.get("eda_result")

        if not eda_data:
            return self._build_failure("No EDA analysis data provided")

        try:
            # Truncate large correlation matrices to stay within token limits
            eda_for_llm = self._prepare_eda_input(eda_data)

            user_message = (
                "Analyze the following exploratory data analysis results "
                "and provide your interpretation and insights.\n\n"
                f"```json\n{json.dumps(eda_for_llm, indent=2)}\n```"
            )

            result = await self._invoke_llm(user_message, json_mode=True)

            if result.get("parse_error"):
                return self._build_failure(f"Failed to parse LLM response: {result.get('error', 'Unknown')}")

            return self._build_success(result)

        except Exception as e:
            return self._build_failure(str(e))

    def _prepare_eda_input(self, eda_data: Dict[str, Any]) -> Dict[str, Any]:
        """Trim EDA data to fit within LLM token limits."""
        prepared = {}

        # Summary statistics: keep all
        prepared["summary_statistics"] = eda_data.get("summary_statistics", {})

        # Correlations: keep only top 15
        prepared["top_correlations"] = eda_data.get("top_correlations", [])[:15]

        # Distributions: keep all
        prepared["distributions"] = eda_data.get("distributions", {})

        # Categorical: limit to top 5 columns
        cat_summary = eda_data.get("categorical_summary", {})
        if len(cat_summary) > 5:
            cat_summary = dict(list(cat_summary.items())[:5])
        prepared["categorical_summary"] = cat_summary

        # Feature importance
        prepared["feature_importance"] = eda_data.get("feature_importance")

        return prepared
