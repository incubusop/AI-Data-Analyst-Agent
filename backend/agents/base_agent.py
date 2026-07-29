"""
Base Agent — abstract class for all specialized AI agents.

Provides: prompt loading, LLM invocation, response validation,
error handling, and consistent logging.
"""

import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, Optional

from backend.config.settings import get_settings
from backend.services.llm_client import get_llm_client, LLMClient

logger = logging.getLogger(__name__)


class AgentOutput:
    """Standard wrapper for agent output."""

    def __init__(
        self,
        agent_name: str,
        success: bool,
        data: Dict[str, Any],
        error: Optional[str] = None,
    ):
        self.agent_name = agent_name
        self.success = success
        self.data = data
        self.error = error

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent": self.agent_name,
            "success": self.success,
            "data": self.data,
            "error": self.error,
        }


class BaseAgent(ABC):
    """
    Abstract base class for all AI agents.

    Subclasses must implement:
    - agent_name: class attribute
    - prompt_file: class attribute (filename in /prompts/)
    - execute(context): async method containing the agent logic
    """

    agent_name: str = "BaseAgent"
    prompt_file: str = ""

    def __init__(self):
        self.settings = get_settings()
        self.llm: LLMClient = get_llm_client()
        self._system_prompt: Optional[str] = None

    @property
    def system_prompt(self) -> str:
        """Load the system prompt from the prompt file, cached after first read."""
        if self._system_prompt is None:
            self._system_prompt = self._load_prompt()
        return self._system_prompt

    def _load_prompt(self) -> str:
        """Load prompt from the /prompts/ directory."""
        if not self.prompt_file:
            return f"You are {self.agent_name}."

        prompt_path = self.settings.prompts_path / self.prompt_file
        if not prompt_path.exists():
            logger.warning(
                "Prompt file not found: %s. Using default.", prompt_path
            )
            return f"You are {self.agent_name}. Respond in valid JSON."

        content = prompt_path.read_text(encoding="utf-8")
        logger.debug("Loaded prompt for %s (%d chars)", self.agent_name, len(content))
        return content

    @abstractmethod
    async def execute(self, context: Dict[str, Any]) -> AgentOutput:
        """
        Execute the agent's task.

        Args:
            context: Dict containing data from previous compute
                     steps and/or other agents.

        Returns:
            AgentOutput with success status and result data.
        """
        pass

    async def _invoke_llm(
        self,
        user_message: str,
        json_mode: bool = True,
    ) -> Dict[str, Any]:
        """
        Invoke the LLM with this agent's system prompt.

        Returns parsed JSON dict on success, or error dict on failure.
        """
        try:
            if json_mode:
                result = await self.llm.generate_json(
                    system_prompt=self.system_prompt,
                    user_message=user_message,
                )
            else:
                raw = await self.llm.generate(
                    system_prompt=self.system_prompt,
                    user_message=user_message,
                )
                result = {"content": raw}

            return result

        except Exception as e:
            logger.error("%s LLM invocation failed: %s", self.agent_name, e)
            return {"error": str(e), "parse_error": True}

    def _build_success(self, data: Dict[str, Any]) -> AgentOutput:
        """Create a successful AgentOutput."""
        return AgentOutput(
            agent_name=self.agent_name,
            success=True,
            data=data,
        )

    def _build_failure(self, error: str) -> AgentOutput:
        """Create a failed AgentOutput with error message."""
        logger.error("%s failed: %s", self.agent_name, error)
        return AgentOutput(
            agent_name=self.agent_name,
            success=False,
            data={},
            error=error,
        )
