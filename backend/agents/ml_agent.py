"""
ML Agent — expands on Python-computed ML recommendations.

Receives MLResult from ml_analyzer.py,
uses LLM to explain algorithm choices, suggest pipelines,
and provide implementation guidance.
"""

import json
import logging
from typing import Any, Dict

from backend.agents.base_agent import BaseAgent, AgentOutput

logger = logging.getLogger(__name__)


class MLAgent(BaseAgent):
    agent_name = "ML Recommendation Agent"
    prompt_file = "ml_recommendation.md"

    async def execute(self, context: Dict[str, Any]) -> AgentOutput:
        """Generate detailed ML recommendations using LLM."""
        ml_data = context.get("ml_result")

        if not ml_data:
            return self._build_failure("No ML analysis data provided")

        try:
            user_message = (
                "Based on the following ML analysis of the dataset, "
                "provide detailed recommendations for model selection, "
                "preprocessing, feature engineering, and implementation.\n\n"
                f"```json\n{json.dumps(ml_data, indent=2)}\n```"
            )

            result = await self._invoke_llm(user_message, json_mode=True)

            if result.get("parse_error"):
                return self._build_failure(f"Failed to parse response: {result.get('error', 'Unknown')}")

            return self._build_success(result)

        except Exception as e:
            return self._build_failure(str(e))
