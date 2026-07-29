"""
Data Quality Agent — interprets pre-computed quality metrics.

Receives DataQualityResult from quality_analyzer.py,
sends to LLM for interpretation, returns actionable insights.
"""

import json
import logging
from typing import Any, Dict

from backend.agents.base_agent import BaseAgent, AgentOutput

logger = logging.getLogger(__name__)


class DataQualityAgent(BaseAgent):
    agent_name = "Data Quality Agent"
    prompt_file = "data_quality.md"

    async def execute(self, context: Dict[str, Any]) -> AgentOutput:
        """Interpret data quality metrics using LLM."""
        quality_data = context.get("quality_result")

        if not quality_data:
            return self._build_failure("No quality analysis data provided")

        try:
            # Prepare concise input for the LLM
            user_message = (
                "Analyze the following data quality metrics and provide your assessment.\n\n"
                f"```json\n{json.dumps(quality_data, indent=2)}\n```"
            )

            result = await self._invoke_llm(user_message, json_mode=True)

            if result.get("parse_error"):
                return self._build_failure(f"Failed to parse LLM response: {result.get('error', 'Unknown')}")

            return self._build_success(result)

        except Exception as e:
            return self._build_failure(str(e))
