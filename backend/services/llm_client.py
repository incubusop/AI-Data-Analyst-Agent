"""
LLM Client — OpenRouter API wrapper via AsyncOpenAI.

Provides the same public interface as the previous Gemini wrapper:
  generate()            → single system+user turn
  chat()                → multi-turn messages list
  generate_json()       → generate() + _parse_json_response()
  _parse_json_response()→ robust JSON extraction from raw text
  get_llm_client()      → module-level singleton factory
  is_configured()       → True when OPENROUTER_API_KEY is present

Retry strategy
--------------
  • Up to MAX_RETRIES attempts per call.
  • Retries on: 408, 429, 500, 502, 503, 504, timeouts, connection errors.
  • Exponential back-off: 2^attempt seconds (max ~16 s).
  • On the *second* retry, the request is re-attempted with the fallback model.
"""

import json
import time
import logging
import asyncio
from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI, APIStatusError, APIConnectionError, APITimeoutError

from backend.config.settings import get_settings

logger = logging.getLogger(__name__)

# HTTP status codes that are safe to retry
_RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}

# Maximum number of total attempts (first try + retries)
MAX_RETRIES = 3


def _friendly_error(exc: Exception) -> str:
    """Return a human-readable error message for known exception types."""
    if isinstance(exc, APIStatusError):
        code = exc.status_code
        body = str(exc.body) if hasattr(exc, "body") else str(exc)
        if code == 401:
            return "Authentication failed (401): check your OPENROUTER_API_KEY."
        if code == 403:
            return f"Access forbidden (403): your key may lack permission for this model. {body}"
        if code == 404:
            return f"Model not found (404): {body}"
        if code == 408:
            return "Request timed out on the server side (408)."
        if code == 429:
            return "Rate limit / quota exceeded (429). Backing off…"
        if code >= 500:
            return f"OpenRouter server error ({code}). Retrying…"
        return f"OpenRouter API error ({code}): {body}"
    if isinstance(exc, APITimeoutError):
        return "Request timed out (client-side timeout). Retrying…"
    if isinstance(exc, APIConnectionError):
        return f"Connection error: {exc}"
    return str(exc)


class LLMClient:
    """Async LLM client backed by OpenRouter (OpenAI-compatible API)."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client: Optional[AsyncOpenAI] = None
        self._last_request_time: float = 0.0

    # ------------------------------------------------------------------
    # Internal async client (lazy-initialised)
    # ------------------------------------------------------------------

    @property
    def client(self) -> AsyncOpenAI:
        if self._client is None:
            api_key = self.settings.openrouter_api_key
            if not api_key or api_key in ("your_openrouter_api_key_here", ""):
                raise ValueError(
                    "OPENROUTER_API_KEY is not configured. "
                    "Add it to your .env file: OPENROUTER_API_KEY=sk-or-…"
                )
            self._client = AsyncOpenAI(
                api_key=api_key,
                base_url="https://openrouter.ai/api/v1",
            )
            logger.info(
                "LLMClient initialised — provider=%s base_url=https://openrouter.ai/api/v1",
                self.settings.llm_provider,
            )
        return self._client

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def generate(
        self,
        system_prompt: str,
        user_message: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> str:
        """Single-turn generation: system + user → assistant text."""
        model = model or self.settings.llm_model
        temperature = (
            temperature if temperature is not None else self.settings.llm_temperature
        )
        max_tokens = max_tokens or self.settings.llm_max_tokens

        messages = self._build_messages(system_prompt, user_message, json_mode)

        return await self._call_with_retry(
            messages=messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    async def chat(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """
        Multi-turn chat.

        Accepts OpenAI-style ``messages`` list with ``role`` / ``content`` keys.
        Roles supported: "system", "user", "assistant".
        """
        model = model or self.settings.llm_model
        temperature = (
            temperature if temperature is not None else self.settings.llm_temperature
        )
        max_tokens = max_tokens or self.settings.llm_max_tokens

        # Normalise: convert any unknown roles to "user"
        normalised: List[Dict[str, str]] = []
        for msg in messages:
            role = msg.get("role", "user")
            if role not in ("system", "user", "assistant"):
                role = "user"
            normalised.append({"role": role, "content": msg["content"]})

        return await self._call_with_retry(
            messages=normalised,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    async def generate_json(
        self,
        system_prompt: str,
        user_message: str,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generate a response expected to be JSON.

        Appends a JSON instruction to the system prompt and parses the result.
        """
        response = await self.generate(
            system_prompt=system_prompt,
            user_message=user_message,
            model=model,
            json_mode=True,
        )
        return self._parse_json_response(response)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_messages(
        system_prompt: str,
        user_message: str,
        json_mode: bool,
    ) -> List[Dict[str, str]]:
        """Compose the messages list, optionally appending a JSON directive."""
        effective_system = system_prompt
        if json_mode:
            sep = "\n\n" if effective_system else ""
            effective_system = (
                effective_system
                + sep
                + "You must return ONLY valid JSON. Do not include any explanation, "
                  "markdown fences, or text outside the JSON object."
            )
        messages: List[Dict[str, str]] = []
        if effective_system:
            messages.append({"role": "system", "content": effective_system})
        messages.append({"role": "user", "content": user_message})
        return messages

    async def _call_with_retry(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """
        Core retry loop with exponential back-off and automatic model fallback.

        Attempt schedule (MAX_RETRIES=3):
          attempt 0 → primary model
          attempt 1 → primary model  (back-off 1 s)
          attempt 2 → fallback model (back-off 2 s)
        """
        last_error: Optional[Exception] = None
        current_model = model

        for attempt in range(MAX_RETRIES):
            # Switch to fallback model on the last retry
            if attempt == MAX_RETRIES - 1 and current_model == model:
                current_model = self.settings.llm_fallback_model
                logger.info(
                    "Switching to fallback model: %s", current_model
                )

            try:
                # Minimum 1 s between consecutive requests (politeness)
                elapsed = time.time() - self._last_request_time
                if elapsed < 1.0:
                    await asyncio.sleep(1.0 - elapsed)

                t_start = time.time()
                logger.debug(
                    "LLM request — provider=%s model=%s attempt=%d/%d",
                    self.settings.llm_provider,
                    current_model,
                    attempt + 1,
                    MAX_RETRIES,
                )

                response = await self.client.chat.completions.create(
                    model=current_model,
                    messages=messages,  # type: ignore[arg-type]
                    temperature=temperature,
                    max_tokens=max_tokens,
                )

                self._last_request_time = time.time()
                latency_ms = (time.time() - t_start) * 1000
                content = response.choices[0].message.content or ""

                logger.info(
                    "LLM response — provider=%s model=%s latency=%.0fms tokens_used=%s preview=%.80r",
                    self.settings.llm_provider,
                    current_model,
                    latency_ms,
                    getattr(response.usage, "total_tokens", "?"),
                    content,
                )
                return content

            except (APIStatusError, APITimeoutError, APIConnectionError) as exc:
                last_error = exc
                friendly = _friendly_error(exc)

                # Determine whether to retry
                should_retry = False
                if isinstance(exc, APIStatusError):
                    should_retry = exc.status_code in _RETRYABLE_STATUS
                elif isinstance(exc, (APITimeoutError, APIConnectionError)):
                    should_retry = True

                if not should_retry:
                    # Non-retryable (e.g. 401, 403, 404) — fail immediately
                    logger.error(
                        "LLM non-retryable error — model=%s: %s", current_model, friendly
                    )
                    raise RuntimeError(friendly) from exc

                wait_seconds = 2 ** attempt
                logger.warning(
                    "LLM retryable error (attempt %d/%d) — model=%s: %s — retrying in %ds",
                    attempt + 1,
                    MAX_RETRIES,
                    current_model,
                    friendly,
                    wait_seconds,
                )
                await asyncio.sleep(wait_seconds)

            except Exception as exc:
                last_error = exc
                logger.error(
                    "LLM unexpected error (attempt %d/%d) — model=%s: %s",
                    attempt + 1,
                    MAX_RETRIES,
                    current_model,
                    exc,
                )
                if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(2 ** attempt)

        raise RuntimeError(
            f"LLM call failed after {MAX_RETRIES} attempts "
            f"(last error: {_friendly_error(last_error)})"  # type: ignore[arg-type]
        )

    @staticmethod
    def _parse_json_response(text: str) -> Dict[str, Any]:
        """
        Robustly extract a JSON object from raw LLM output.

        Strategies tried in order:
          1. Direct json.loads()
          2. Extract from ```json … ``` fence
          3. Extract from first { … last }
        """
        text = text.strip()

        # Strategy 1 — plain JSON
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Strategy 2 — markdown fenced block
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            if end > start:
                try:
                    return json.loads(text[start:end].strip())
                except json.JSONDecodeError:
                    pass

        # Strategy 3 — brace extraction
        brace_start = text.find("{")
        brace_end = text.rfind("}")
        if brace_start >= 0 and brace_end > brace_start:
            try:
                return json.loads(text[brace_start : brace_end + 1])
            except json.JSONDecodeError:
                pass

        logger.error("Failed to parse LLM JSON response: %.200s…", text)
        return {"raw_response": text, "parse_error": True}

    def is_configured(self) -> bool:
        """Return True when a non-placeholder API key is present."""
        key = self.settings.openrouter_api_key
        return bool(key) and key not in ("your_openrouter_api_key_here", "")


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_llm_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """Return (or create) the shared LLMClient singleton."""
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client
