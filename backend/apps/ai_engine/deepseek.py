"""DeepSeek Chat Completions using the existing bounded HTTPS transport."""
import json
import os
import re

from .openrouter import OpenRouterClient, OpenRouterConfig, OpenRouterError, _bounded_int, _extract_json_content

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-flash"


class DeepSeekClient(OpenRouterClient):
    provider_name = "deepseek"
    request_headers = {}

    @classmethod
    def from_environment(cls):
        api_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_.-]{20,256}", api_key):
            raise OpenRouterError("configuration", "Configure DEEPSEEK_API_KEY.")
        base_url = os.environ.get("DEEPSEEK_BASE_URL", DEFAULT_BASE_URL).strip().rstrip("/")
        if base_url not in (DEFAULT_BASE_URL, DEFAULT_BASE_URL + "/v1"):
            raise OpenRouterError("configuration", "DEEPSEEK_BASE_URL must use the official HTTPS endpoint.")
        model = os.environ.get("DEEPSEEK_MODEL", DEFAULT_MODEL).strip()
        if model == api_key or not re.fullmatch(r"deepseek-[a-z0-9-]{1,80}", model):
            raise OpenRouterError("configuration", "DEEPSEEK_MODEL is invalid.")
        return cls(OpenRouterConfig(
            api_key=api_key,
            base_url=base_url,
            model=model,
            timeout_seconds=_bounded_int("DEEPSEEK_TIMEOUT_SECONDS", 60, 5, 110),
            max_retries=0,
            max_output_tokens=_bounded_int("DEEPSEEK_MAX_OUTPUT_TOKENS", 8192, 500, 32000),
        ))

    def chat_json(self, messages, *, json_schema=None, deadline=None, temperature=0.7, request_id=None, **_):
        # A DeepSeek Flash control with high safety review succeeded only after
        # omitting response_format. Keep the JSON schema instructions in the prompt.
        if json_schema is not None:
            messages = [
                {"role": "system", "content": "Return JSON matching this schema:\n"
                                             + json.dumps(json_schema, separators=(",", ":"))},
                *messages,
            ]
        payload = {
            "model": self.model,
            "messages": messages,
            "thinking": {"type": "disabled"},
            "safety_check": {"level": "high"},
            "temperature": temperature,
            "max_tokens": self.config.max_output_tokens,
        }
        body, status = self._post("/chat/completions", payload, deadline, max_retries=0, request_id=request_id)
        return _extract_json_content(body, status=status)
