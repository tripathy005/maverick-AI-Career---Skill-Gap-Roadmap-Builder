"""Isolated OpenRouter chat-completions client.

The API key is read from the server environment only. It is never logged, never
included in exception messages, and never returned to callers.
"""
import http.client
import json
import logging
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from enum import Enum
from ssl import SSLCertVerificationError
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

logger = logging.getLogger("maverick.ai")

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "meta/muse-ember-1.1:free"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_ERROR_BYTES = 8192
ERROR_DIAGNOSTIC_SECONDS = 0.2
RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


class RejectionReason(Enum):
    INVALID_PARAMETERS = "invalid_parameters"
    UNSUPPORTED_MODEL = "unsupported_model"
    AUTHENTICATION_FAILED = "authentication_failed"
    ACCESS_DENIED = "access_denied"
    INSUFFICIENT_BALANCE = "insufficient_balance"
    CONTENT_FILTERED = "content_filtered"
    RATE_LIMITED = "rate_limited"
    TEMPORARY_FAILURE = "temporary_failure"
    REQUEST_REJECTED = "request_rejected"


REJECTION_CODES = {
    "invalid_request": RejectionReason.INVALID_PARAMETERS,
    "invalid_prompt": RejectionReason.INVALID_PARAMETERS,
    "invalid_parameter": RejectionReason.INVALID_PARAMETERS,
    "invalid_parameters": RejectionReason.INVALID_PARAMETERS,
    "invalid_model": RejectionReason.UNSUPPORTED_MODEL,
    "model_not_found": RejectionReason.UNSUPPORTED_MODEL,
    "unsupported_model": RejectionReason.UNSUPPORTED_MODEL,
    "invalid_api_key": RejectionReason.AUTHENTICATION_FAILED,
    "authentication": RejectionReason.AUTHENTICATION_FAILED,
    "authentication_error": RejectionReason.AUTHENTICATION_FAILED,
    "permission_denied": RejectionReason.ACCESS_DENIED,
    "payment_required": RejectionReason.INSUFFICIENT_BALANCE,
    "insufficient_balance": RejectionReason.INSUFFICIENT_BALANCE,
    "content_filter": RejectionReason.CONTENT_FILTERED,
    "content_filtered": RejectionReason.CONTENT_FILTERED,
    "content_policy_violation": RejectionReason.CONTENT_FILTERED,
    "refusal": RejectionReason.CONTENT_FILTERED,
    "rate_limit_exceeded": RejectionReason.RATE_LIMITED,
    "provider_overloaded": RejectionReason.TEMPORARY_FAILURE,
    "provider_unavailable": RejectionReason.TEMPORARY_FAILURE,
}


class OpenRouterError(Exception):
    """Sanitized provider failure. `code` is safe to log and map to API responses."""

    def __init__(self, code, message, *, retryable=False, status=None, reason=None, reported_status=None):
        self.code = code
        self.retryable = retryable
        self.status = status
        self.reason = reason
        self.reported_status = reported_status
        super().__init__(message)

    def diagnostic_fields(self):
        return {
            "ai_error": self.code,
            "ai_http_status": self.status,
            "ai_reported_status": self.reported_status,
            "ai_rejection_reason": self.reason,
        }


def _bounded_int(name, default, minimum, maximum):
    try:
        value = int(os.environ.get(name, default))
    except ValueError:
        raise OpenRouterError("configuration", f"{name} must be an integer.") from None
    if not minimum <= value <= maximum:
        raise OpenRouterError("configuration", f"{name} must be between {minimum} and {maximum}.")
    return value


@dataclass(frozen=True)
class OpenRouterConfig:
    api_key: str = field(repr=False)
    base_url: str
    model: str
    timeout_seconds: int
    max_retries: int
    max_output_tokens: int

    @classmethod
    def from_environment(cls):
        api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_\-.]{20,256}", api_key):
            raise OpenRouterError("configuration", "Configure OPENROUTER_API_KEY.")
        base_url = os.environ.get("OPENROUTER_BASE_URL", DEFAULT_BASE_URL).strip().rstrip("/")
        parsed = urlparse(base_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query:
            raise OpenRouterError("configuration", "OPENROUTER_BASE_URL must be an HTTPS URL.")
        model = os.environ.get("OPENROUTER_MODEL", DEFAULT_MODEL).strip()
        if model == api_key or not re.fullmatch(r"[A-Za-z0-9._\-/:]{1,120}", model):
            raise OpenRouterError("configuration", "OPENROUTER_MODEL is invalid.")
        return cls(
            api_key=api_key,
            base_url=base_url,
            model=model,
            timeout_seconds=_bounded_int("OPENROUTER_TIMEOUT_SECONDS", 60, 5, 180),
            max_retries=_bounded_int("OPENROUTER_MAX_RETRIES", 2, 0, 5),
            max_output_tokens=_bounded_int("OPENROUTER_MAX_OUTPUT_TOKENS", 6000, 500, 32000),
        )


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class OpenRouterClient:
    provider_name = "openrouter"
    request_headers = {"X-Title": "Maverick"}

    def __init__(self, config, *, opener=None, sleeper=sleep, clock=monotonic):
        self.config = config
        self.opener = opener or build_opener(_NoRedirect())
        self.sleep = sleeper
        self.clock = clock

    @classmethod
    def from_environment(cls):
        return cls(OpenRouterConfig.from_environment())

    @property
    def model(self):
        return self.config.model

    def chat_json(
        self, messages, *, json_schema=None, deadline=None, temperature=0.7, max_retries=None,
        reasoning_effort=None, request_id=None,
    ):
        """Send a chat completion and return the parsed JSON object from the first choice.

        `deadline` is a monotonic timestamp bounding all attempts together.
        """
        payload = {
            "model": self.config.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": self.config.max_output_tokens,
        }
        if reasoning_effort is not None:
            payload["reasoning"] = {"effort": reasoning_effort}
        if json_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "assessment", "strict": True, "schema": json_schema},
            }
        body, status = self._post("/chat/completions", payload, deadline, max_retries, request_id)
        return _extract_json_content(body, status=status)

    def _post(self, path, payload, deadline, max_retries=None, request_id=None):
        data = json.dumps(payload).encode("utf-8")
        attempts = self.config.max_retries + 1 if max_retries is None else min(self.config.max_retries, max_retries) + 1
        for attempt in range(attempts):
            remaining = (deadline - self.clock()) if deadline is not None else self.config.timeout_seconds
            if remaining <= 1:
                raise OpenRouterError("timeout", "The AI provider did not respond in time.")
            request = Request(
                f"{self.config.base_url}{path}",
                data=data,
                method="POST",
                headers={
                    "Authorization": f"Bearer {self.config.api_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    **self.request_headers,
                },
            )
            status = None
            try:
                attempt_timeout = min(self.config.timeout_seconds, remaining)
                attempt_deadline = self.clock() + attempt_timeout
                with self.opener.open(request, timeout=attempt_timeout) as response:
                    status = response.status
                    raw = _read_response(response, attempt_deadline, self.clock)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise OpenRouterError("invalid_response", "The AI provider response was too large.", status=status)
                try:
                    body = json.loads(raw)
                except (ValueError, RecursionError):
                    raise OpenRouterError("invalid_response", "The AI provider returned invalid JSON.", status=status) from None
                if isinstance(body, dict) and body.get("error"):
                    # OpenRouter can report upstream failures inside a 200 body.
                    failure = _error_object(body["error"])
                    raise _provider_error(failure.get("code"), status=status, failure=failure)
                return body, status
            except HTTPError as exc:
                retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
                with exc:
                    failure = _read_error_details(exc, attempt_deadline, self.clock)
                error = _provider_error(exc.code, status=exc.code, failure=failure)
                delay = _retry_delay(attempt, retry_after)
            except (TimeoutError, URLError, OSError, http.client.HTTPException) as exc:
                cause = exc.reason if isinstance(exc, URLError) else exc
                if isinstance(cause, SSLCertVerificationError):
                    raise OpenRouterError("provider_tls", "The AI provider's TLS certificate could not be verified.") from None
                error = OpenRouterError(
                    "timeout" if isinstance(cause, TimeoutError) else "provider_unavailable",
                    "The AI provider could not be reached.",
                    retryable=True, status=status, reason=RejectionReason.TEMPORARY_FAILURE,
                )
                delay = _retry_delay(attempt, "")
            except OpenRouterError as exc:
                if not exc.retryable:
                    raise
                error, delay = exc, _retry_delay(attempt, "")

            if not error.retryable or attempt == attempts - 1 or delay > 10:
                raise error
            if deadline is not None and self.clock() + delay >= deadline - 1:
                raise error
            logger.warning("AI provider request will be retried.", extra={
                **error.diagnostic_fields(), "ai_event": "transport_retry", "ai_provider": self.provider_name,
                "request_id": request_id, "attempt": attempt + 1,
            })
            self.sleep(delay)
        raise OpenRouterError("provider_unavailable", "The AI provider is temporarily unavailable.")


def _read_response(response, deadline, clock, *, limit=MAX_RESPONSE_BYTES):
    # A provider can send periodic keep-alives without ever finishing the JSON.
    # urllib wraps the live HTTP socket. Tighten its inactivity timeout before
    # each read so keep-alives cannot restart the full response budget.
    stream = getattr(response, "fp", None)
    connection = getattr(getattr(stream, "raw", None), "_sock", None)
    raw = bytearray()
    while len(raw) <= limit:
        remaining = deadline - clock()
        if remaining <= 0:
            raise TimeoutError
        if connection is not None:
            connection.settimeout(remaining)
        chunk = response.read1(min(16_384, limit + 1 - len(raw)))
        if not chunk:
            break
        raw.extend(chunk)
    if clock() >= deadline:
        raise TimeoutError
    return raw


def _error_object(value):
    return value if isinstance(value, dict) else {}


def _read_error_details(response, deadline, clock):
    # Diagnostics use only a small slice of the existing request budget.
    # The provider's status still controls routing if the error body is unusable.
    if isinstance(response.reason, str) and response.reason.strip().casefold() == "content exists risk":
        return {"code": "content_policy_violation"}
    if response.fp is not None:
        try:
            raw = _read_response(
                response.fp, min(deadline, clock() + ERROR_DIAGNOSTIC_SECONDS), clock, limit=MAX_ERROR_BYTES,
            )
            if len(raw) <= MAX_ERROR_BYTES:
                try:
                    envelope = _error_object(json.loads(raw))
                    details = envelope.get("error", envelope)
                    return {"message": details} if isinstance(details, str) else _error_object(details)
                except ValueError:
                    if raw.strip().lower() == b"content exists risk":
                        return {"code": "content_policy_violation"}
        except (OSError, http.client.HTTPException, RecursionError):
            pass
    return {}


def _rejection_reason(failure, code):
    metadata = _error_object(failure.get("metadata"))
    tokens = (metadata.get("error_type"), failure.get("code"), failure.get("type"))
    known = [REJECTION_CODES.get(token.casefold()) for token in tokens if isinstance(token, str) and len(token) <= 64]
    message = failure.get("message")
    diagnostic = message[:240].strip().casefold() if isinstance(message, str) else ""
    # The documented DeepSeek safety message can share HTTP 400 with a format error.
    if RejectionReason.CONTENT_FILTERED in known or re.match(r"content exists risk\b", diagnostic):
        return RejectionReason.CONTENT_FILTERED
    if code == 401:
        return RejectionReason.AUTHENTICATION_FAILED
    if code == 402:
        return RejectionReason.INSUFFICIENT_BALANCE
    if code == 429:
        return RejectionReason.RATE_LIMITED
    if code == 408 or (code is not None and code >= 500):
        return RejectionReason.TEMPORARY_FAILURE
    if re.match(r"(?:model not (?:exist|found|supported)|invalid model|unsupported model)\b", diagnostic) or re.match(
        r"model [`'\"\w./:-]+ (?:does not exist|is not supported|not found)\b", diagnostic,
    ):
        return RejectionReason.UNSUPPORTED_MODEL
    recognized = next((reason for reason in known if reason is not None), None)
    if recognized is not None:
        return recognized
    if code == 422 or re.match(r"(?:invalid (?:request )?parameters?|unsupported (?:parameter|value))\b", diagnostic):
        return RejectionReason.INVALID_PARAMETERS
    if code == 403:
        return RejectionReason.ACCESS_DENIED
    return RejectionReason.REQUEST_REJECTED


def _provider_error(code, *, status, failure):
    if isinstance(code, str) and re.fullmatch(r"[1-5][0-9]{2}", code):
        code = int(code)
    code = code if type(code) is int and 100 <= code <= 599 else None
    reason = _rejection_reason(failure, code)
    diagnostics = {"status": status, "reported_status": code if code != status else None, "reason": reason}
    if code is None:
        return OpenRouterError("provider_error", "The AI provider reported an error.", **diagnostics)
    if code in {401, 403}:
        return OpenRouterError("provider_auth", "The AI provider rejected the configured credentials.", **diagnostics)
    if code == 402:
        return OpenRouterError("provider_quota", "The AI provider quota is exhausted.", **diagnostics)
    if code == 408:
        return OpenRouterError(
            "timeout", "The AI provider did not respond in time.",
            retryable=reason is not RejectionReason.CONTENT_FILTERED, **diagnostics,
        )
    return OpenRouterError(
        "rate_limited" if code == 429 else "provider_unavailable" if code >= 500 else "provider_rejected",
        "The AI provider is temporarily unavailable." if code in RETRYABLE_STATUS
        else "The AI provider rejected the request.",
        retryable=code in RETRYABLE_STATUS and reason is not RejectionReason.CONTENT_FILTERED, **diagnostics,
    )


def _retry_delay(attempt, retry_after):
    try:
        hinted = int(retry_after)
    except (TypeError, ValueError):
        try:
            retry_at = parsedate_to_datetime(retry_after)
            hinted = (retry_at - datetime.now(timezone.utc)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            hinted = 0
    return max(2 ** attempt, hinted)


def _extract_json_content(body, *, status):
    try:
        choice = body["choices"][0]
        reason = choice.get("finish_reason")
        message = choice.get("message")
        choice_error = choice.get("error")
        if (
            reason in ("content_filter", "refusal") or (isinstance(message, dict) and message.get("refusal"))
            or (isinstance(choice_error, dict) and _rejection_reason(choice_error, None) is RejectionReason.CONTENT_FILTERED)
        ):
            raise OpenRouterError(
                "content_filtered", "The AI provider declined this request.",
                status=status, reason=RejectionReason.CONTENT_FILTERED,
            )
        if reason == "length":
            raise OpenRouterError("output_truncated", "The AI provider reached its output limit.", status=status)
        if reason in ("insufficient_system_resource", "aborted"):
            raise OpenRouterError(
                "provider_unavailable", "The AI provider interrupted this request.",
                status=status, reason=RejectionReason.TEMPORARY_FAILURE,
            )
        if reason not in (None, "stop"):
            raise OpenRouterError("invalid_response", "The AI provider returned an unexpected completion.", status=status)
        content = message["content"]
    except (AttributeError, KeyError, IndexError, TypeError):
        raise OpenRouterError("invalid_response", "The AI provider returned an empty response.", status=status) from None
    if not isinstance(content, str) or not content.strip():
        raise OpenRouterError("invalid_response", "The AI provider returned an empty response.", status=status)
    text = content.strip()
    # Some models wrap JSON in a Markdown fence despite instructions; the content is still validated strictly.
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1)
    try:
        parsed = json.loads(text)
    except (ValueError, RecursionError):
        raise OpenRouterError("malformed_json", "The AI provider returned malformed JSON.", status=status) from None
    if not isinstance(parsed, dict):
        raise OpenRouterError("malformed_json", "The AI provider returned an unexpected JSON shape.", status=status)
    return parsed
