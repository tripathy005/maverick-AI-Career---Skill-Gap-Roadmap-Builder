"""Isolated OpenRouter chat-completions client.

The API key is read from the server environment only. It is never logged, never
included in exception messages, and never returned to callers.
"""
import json
import logging
import os
import re
from datetime import datetime, timezone
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

logger = logging.getLogger("maverick.ai")

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "meta/muse-ember-1.1:free"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


class OpenRouterError(Exception):
    """Sanitized provider failure. `code` is safe to log and map to API responses."""

    def __init__(self, code, message, *, retryable=False):
        self.code = code
        self.retryable = retryable
        super().__init__(message)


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
        if not re.fullmatch(r"[A-Za-z0-9._\-/:]{1,120}", model):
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
        reasoning_effort=None,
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
        body = self._post("/chat/completions", payload, deadline, max_retries)
        return _extract_json_content(body)

    def _post(self, path, payload, deadline, max_retries=None):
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
                    "X-Title": "Maverick",
                },
            )
            try:
                with self.opener.open(request, timeout=min(self.config.timeout_seconds, remaining)) as response:
                    raw = response.read(MAX_RESPONSE_BYTES + 1)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise OpenRouterError("invalid_response", "The AI provider response was too large.")
                try:
                    body = json.loads(raw)
                except ValueError:
                    raise OpenRouterError("invalid_response", "The AI provider returned invalid JSON.") from None
                if isinstance(body, dict) and body.get("error"):
                    # OpenRouter can report upstream failures inside a 200 body.
                    failure = body["error"]
                    code = failure.get("code") if isinstance(failure, dict) else None
                    raise _provider_error(code)
                return body
            except HTTPError as exc:
                code = exc.code
                retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
                exc.close()
                error = _provider_error(code)
                delay = _retry_delay(attempt, retry_after)
            except (TimeoutError, URLError, OSError) as exc:
                cause = exc.reason if isinstance(exc, URLError) else exc
                error = OpenRouterError("timeout" if isinstance(cause, TimeoutError) else "provider_unavailable",
                                        "The AI provider could not be reached.", retryable=True)
                delay = _retry_delay(attempt, "")
            except OpenRouterError as exc:
                if not exc.retryable:
                    raise
                error, delay = exc, _retry_delay(attempt, "")

            logger.warning("AI provider request failed.", extra={"ai_error": error.code, "attempt": attempt + 1})
            if not error.retryable or attempt == attempts - 1 or delay > 10:
                raise error
            if deadline is not None and self.clock() + delay >= deadline - 1:
                raise error
            self.sleep(delay)
        raise OpenRouterError("provider_unavailable", "The AI provider is temporarily unavailable.")


def _provider_error(code):
    if isinstance(code, str) and re.fullmatch(r"[1-5][0-9]{2}", code):
        code = int(code)
    if type(code) is not int:
        return OpenRouterError("provider_error", "The AI provider reported an error.")
    if code in {401, 403}:
        return OpenRouterError("provider_auth", "The AI provider rejected the configured credentials.")
    if code == 402:
        return OpenRouterError("provider_quota", "The AI provider quota is exhausted.")
    return OpenRouterError(
        "rate_limited" if code == 429 else "provider_unavailable" if code >= 500 else "provider_rejected",
        "The AI provider is temporarily unavailable." if code in RETRYABLE_STATUS
        else "The AI provider rejected the request.",
        retryable=code in RETRYABLE_STATUS,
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


def _extract_json_content(body):
    try:
        choice = body["choices"][0]
        if choice.get("finish_reason") == "length":
            raise OpenRouterError("output_truncated", "The AI provider reached its output limit.")
        content = choice["message"]["content"]
    except (AttributeError, KeyError, IndexError, TypeError):
        raise OpenRouterError("invalid_response", "The AI provider returned an empty response.") from None
    if not isinstance(content, str) or not content.strip():
        raise OpenRouterError("invalid_response", "The AI provider returned an empty response.")
    text = content.strip()
    # Some models wrap JSON in a Markdown fence despite instructions; the content is still validated strictly.
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1)
    try:
        parsed = json.loads(text)
    except (ValueError, RecursionError):
        raise OpenRouterError("malformed_json", "The AI provider returned malformed JSON.") from None
    if not isinstance(parsed, dict):
        raise OpenRouterError("malformed_json", "The AI provider returned an unexpected JSON shape.")
    return parsed
