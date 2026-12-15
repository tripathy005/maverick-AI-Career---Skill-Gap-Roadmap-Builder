"""Select providers and validate each response before considering publication."""
import logging
import os
from time import monotonic
from uuid import uuid4

from .deepseek import DeepSeekClient
from .openrouter import OpenRouterClient, OpenRouterError, RejectionReason

logger = logging.getLogger("maverick.ai")
CLIENTS = {"deepseek": DeepSeekClient, "openrouter": OpenRouterClient}
INVALID_OUTPUT = {"invalid_response", "malformed_json", "validation", "duplicate_questions"}
FALLBACK_ERRORS = INVALID_OUTPUT | {
    "rate_limited", "timeout", "provider_unavailable", "output_truncated",
}
MUSE_MODELS = {"meta/muse-ember-1.1", "meta/muse-ember-1.1:free"}


class InvalidOutput(OpenRouterError):
    """A response rejected by an existing application validator."""

    def __init__(self, code="validation"):
        super().__init__(code, "The AI output did not pass validation.")


def get_ai_client():
    primary = os.environ.get("AI_PRIMARY_PROVIDER", "openrouter").strip().lower()
    fallback = os.environ.get("AI_FALLBACK_PROVIDER", "openrouter" if primary == "deepseek" else "none").strip().lower()
    if primary not in CLIENTS or fallback not in {"openrouter", "none"}:
        raise OpenRouterError("configuration", "The AI provider selection is invalid.")
    return ProviderSelection(primary, fallback == "openrouter" and primary == "deepseek")


class ProviderSelection:
    def __init__(self, primary, use_fallback):
        self.primary = primary
        self.use_fallback = use_fallback

    def generate(
        self, messages, validate, *, json_schema, deadline, attempts, temperature=0.7,
        operation, request_id=None, assessment_options=False,
    ):
        started = monotonic()
        primary_deadline = started + (deadline - started) * 0.6 if self.use_fallback else deadline
        request_id = request_id or uuid4().hex
        provider = self.primary
        self._log("selected", operation, request_id, provider)
        params = {"json_schema": json_schema, "temperature": temperature}
        try:
            try:
                result, model = self._attempts(
                    provider, messages, validate, params, primary_deadline,
                    min(2, attempts) if provider == "deepseek" else attempts,
                    operation, request_id, assessment_options,
                    legacy=provider == "openrouter",
                )
            except OpenRouterError as error:
                if (
                    not self.use_fallback or error.code not in FALLBACK_ERRORS
                    or error.reason is RejectionReason.CONTENT_FILTERED or monotonic() >= deadline - 2
                ):
                    raise
                provider = "openrouter"
                self._log("fallback", operation, request_id, provider, error=error)
                result, model = self._attempts(
                    provider, messages, validate, params, deadline, 1, operation, request_id, assessment_options,
                )
        except OpenRouterError as error:
            self._log("failed", operation, request_id, provider, started=started, error=error)
            raise
        self._log("completed", operation, request_id, provider, model=model, started=started)
        return result, model

    def _attempts(
        self, provider, messages, validate, params, deadline, attempts, operation, request_id,
        assessment_options, *, legacy=False,
    ):
        client = CLIENTS[provider].from_environment()
        params = dict(params, deadline=deadline, request_id=request_id)
        if provider == "openrouter" and assessment_options and client.model in MUSE_MODELS:
            params["reasoning_effort"] = "low"
        last_error = OpenRouterError("timeout", "The AI provider did not respond in time.")
        for attempt in range(1, attempts + 1):
            if monotonic() >= deadline - 2:
                break
            started = monotonic()
            if not legacy or assessment_options:
                params["max_retries"] = 1 if legacy and attempt == 1 else 0
            try:
                payload = client.chat_json(messages(), **params)
                self._log("response", operation, request_id, provider, model=client.model, started=started)
                result = validate(payload)
            except OpenRouterError as error:
                self._log(
                    "invalid_output" if error.code in INVALID_OUTPUT else "attempt_failed", operation,
                    request_id, provider, model=client.model, started=started, error=error,
                )
                last_error = error
                if error.code not in INVALID_OUTPUT and not (provider == "deepseek" and error.code == "output_truncated"):
                    break
                continue
            self._log("validated", operation, request_id, provider, model=client.model)
            return result, client.model
        raise last_error

    @staticmethod
    def _log(event, operation, request_id, provider, *, model=None, started=None, error=None):
        diagnostics = error.diagnostic_fields() if error else {}
        if event == "fallback":
            # The exact status belongs to the failing attempt, not the next provider.
            diagnostics.pop("ai_http_status", None)
            diagnostics.pop("ai_reported_status", None)
        logger.log(logging.WARNING if error else logging.INFO, "AI generation.", extra={
            "ai_event": event,
            "ai_operation": operation,
            "ai_provider": provider,
            "ai_model": model,
            "request_id": request_id,
            "elapsed_ms": round((monotonic() - started) * 1000) if started is not None else None,
            **diagnostics,
        })
