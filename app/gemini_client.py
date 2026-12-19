"""Gemini Interactions API client with Zero Data Retention (store=False) and 503 fallback."""

from __future__ import annotations

import time
from typing import Any, Callable, TypeVar

from google import genai
from pydantic import BaseModel

from app.config import Settings, get_settings
from app.logging_utils import log_event

T = TypeVar("T", bound=BaseModel)


class GeminiCallError(RuntimeError):
    """Raised when Gemini fails even after retry and fallback."""


def _is_503_error(exc: Exception) -> bool:
    status_code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if status_code in (503, 504):
        return True
    name = type(exc).__name__.upper()
    if "TIMEOUT" in name:
        return True
    msg = str(exc)
    return "503" in msg or "UNAVAILABLE" in msg.upper() or "TIMED OUT" in msg.upper()


class GeminiClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        if not self.settings.gemini_api_key:
            raise GeminiCallError("GEMINI_API_KEY is not configured.")
        self._client = genai.Client(api_key=self.settings.gemini_api_key)

    def _create_with_resilience(
        self,
        *,
        model: str,
        endpoint: str,
        case_id: str | None = None,
        **kwargs: Any,
    ) -> tuple[Any, str, bool]:
        """Execute client.interactions.create(..., store=False) with 1x 503 retry then MODEL_FALLBACK."""
        start = time.perf_counter()
        fallback_used = False
        chosen_model = model

        def _invoke(target_model: str, timeout_s: float = 35.0) -> Any:
            return self._client.interactions.create(
                model=target_model,
                store=False,
                timeout=timeout_s,
                **kwargs,
            )

        try:
            resp = _invoke(chosen_model, 35.0)
        except Exception as first_exc:
            if not _is_503_error(first_exc):
                log_event(
                    "gemini_error",
                    case_id=case_id,
                    endpoint=endpoint,
                    model=chosen_model,
                    error_type=type(first_exc).__name__,
                )
                raise GeminiCallError(f"Gemini call failed: {type(first_exc).__name__}") from first_exc

            time.sleep(1.0)
            try:
                resp = _invoke(chosen_model, 35.0)
            except Exception as retry_exc:
                if not _is_503_error(retry_exc):
                    log_event(
                        "gemini_error",
                        case_id=case_id,
                        endpoint=endpoint,
                        model=chosen_model,
                        error_type=type(retry_exc).__name__,
                    )
                    raise GeminiCallError(f"Gemini retry failed: {type(retry_exc).__name__}") from retry_exc

                chosen_model = self.settings.model_fallback
                fallback_used = True
                try:
                    resp = _invoke(chosen_model, 45.0)
                except Exception as fb_exc:
                    log_event(
                        "gemini_error",
                        case_id=case_id,
                        endpoint=endpoint,
                        model=chosen_model,
                        fallback_used=True,
                        error_type=type(fb_exc).__name__,
                    )
                    raise GeminiCallError(f"Gemini fallback failed: {type(fb_exc).__name__}") from fb_exc

        latency_ms = int((time.perf_counter() - start) * 1000)
        log_event(
            "gemini_call",
            case_id=case_id,
            endpoint=endpoint,
            model=chosen_model,
            fallback_used=fallback_used,
            latency_ms=latency_ms,
        )
        return resp, chosen_model, fallback_used

    def call_structured(
        self,
        *,
        model: str,
        system_instruction: str,
        user_input: Any,
        response_schema: type[T],
        endpoint: str,
        case_id: str | None = None,
        thinking_level: str = "low",
    ) -> T:
        resp, _, _ = self._create_with_resilience(
            model=model,
            endpoint=endpoint,
            case_id=case_id,
            system_instruction=system_instruction,
            input=user_input,
            generation_config={"thinking_level": thinking_level},
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": response_schema.model_json_schema(),
            },
        )
        return response_schema.model_validate_json(resp.output_text)

    def call_with_tools(
        self,
        *,
        model: str,
        system_instruction: str,
        user_prompt: str,
        tools: list[dict[str, Any]],
        tool_executor: Callable[[str, dict[str, Any]], dict[str, Any]],
        response_schema: type[T],
        endpoint: str,
        case_id: str | None = None,
        thinking_level: str = "medium",
        max_rounds: int = 5,
    ) -> tuple[T, list[dict[str, Any]]]:
        """Stateless tool-calling loop compatible with store=False."""
        history: list[dict[str, Any]] = [
            {"type": "user_input", "content": [{"type": "text", "text": user_prompt}]}
        ]
        tool_traces: list[dict[str, Any]] = []
        resp_format = {
            "type": "text",
            "mime_type": "application/json",
            "schema": response_schema.model_json_schema(),
        }

        current_model = model
        for _ in range(max_rounds):
            resp, used_model, _ = self._create_with_resilience(
                model=current_model,
                endpoint=endpoint,
                case_id=case_id,
                system_instruction=system_instruction,
                input=history if len(history) > 1 else user_prompt,
                tools=tools,
                generation_config={"thinking_level": thinking_level},
                response_format=resp_format,
            )
            current_model = used_model
            steps = resp.steps or []
            for step in steps:
                history.append(step.model_dump(exclude_none=True))

            calls = [s for s in steps if getattr(s, "type", None) == "function_call"]
            if not calls:
                return response_schema.model_validate_json(resp.output_text), tool_traces

            for call in calls:
                args = dict(call.arguments or {})
                result = tool_executor(call.name, args)
                tool_traces.append({"name": call.name, "arguments": args, "result": result})
                history.append(
                    {
                        "type": "function_result",
                        "name": call.name,
                        "call_id": call.id,
                        "result": result,
                    }
                )

        raise GeminiCallError("Tool-calling loop exceeded maximum rounds without final output.")
