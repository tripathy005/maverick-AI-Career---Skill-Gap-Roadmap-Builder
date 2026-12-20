import json
import logging
import os
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

ACTOR_ID = "apify/google-search-scraper"
# Queries per Actor run. 25 per run exceeded the run timeout in the scheduled (multi-role) collection,
# which failed the whole run; smaller runs finish well inside it and cost the same ($0.0045 per query).
BATCH_SIZE = 10
MINIMUM_RUN_CHARGE = Decimal("0.50")  # Apify's minimum maxTotalChargeUsd for this Actor (Dec 2026)
PAGE_SIZE = 20
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
TRANSIENT = {429, 500, 502, 503, 504}
RUN_STATUSES = ("READY", "RUNNING", "TIMING-OUT", "ABORTING")
logger = logging.getLogger("maverick.learning")


class CollectionError(Exception):
    """Known collection failure with a sanitized code and message."""

    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def bounded_int(name, default, minimum, maximum):
    try:
        value = int(os.environ.get(name, default))
    except ValueError:
        value = 0
    if not minimum <= value <= maximum:
        raise CollectionError("configuration", f"{name} must be an integer from {minimum} to {maximum}.")
    return value


@dataclass(frozen=True)
class CollectionConfig:
    token: str = field(repr=False)
    country: str
    language: str
    actor_timeout: int
    max_charge: Decimal
    max_queries: int
    max_results: int
    min_videos: int
    min_courses: int

    @classmethod
    def from_environment(cls):
        token = os.environ.get("APIFY_API_TOKEN", "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_\-]{1,256}", token):
            raise CollectionError("configuration", "Configure APIFY_API_TOKEN.")
        if os.environ.get("APIFY_ACTOR_ID", ACTOR_ID).strip() != ACTOR_ID:
            raise CollectionError("configuration", "APIFY_ACTOR_ID must be apify/google-search-scraper.")
        country = os.environ.get("APIFY_COUNTRY_CODE", "in").strip()
        language = os.environ.get("APIFY_LANGUAGE_CODE", "en").strip()
        if not re.fullmatch(r"[a-z]{2}", country) or not re.fullmatch(r"[a-z]{2}(?:-[A-Z]{2})?", language):
            raise CollectionError("configuration", "Configure valid Apify country and language codes.")
        try:
            charge = Decimal(os.environ.get("APIFY_MAX_CHARGE_USD", "0.25"))
            if not charge.is_finite() or not Decimal("0.01") <= charge <= Decimal("10"):
                raise InvalidOperation
        except InvalidOperation:
            raise CollectionError("configuration", "APIFY_MAX_CHARGE_USD must be between 0.01 and 10.") from None
        targets = CoverageTargets.from_environment()
        return cls(
            token, country, language,
            bounded_int("APIFY_ACTOR_TIMEOUT_SECONDS", 240, 15, 300), charge,
            # Fresh Google queries per collection ($0.0045 each). Queries already paid for within
            # LEARNING_QUERY_REUSE_HOURS are skipped, so the plan is covered over several days.
            bounded_int("LEARNING_RESOURCE_MAX_QUERIES", 30, 1, 1000),
            bounded_int("APIFY_MAX_RESULTS_PER_QUERY", 10, 1, 20),
            targets.min_videos, targets.min_courses,
        )


def _apify_error_type(exc):
    """The `error.type` slug from an Apify error body, or "" (never the message or other content)."""
    try:
        body = json.loads(exc.read(4096) or b"{}")
    except (ValueError, OSError):
        return ""
    error_type = body.get("error", {}).get("type") if isinstance(body, dict) and isinstance(body.get("error"), dict) else ""
    return error_type if isinstance(error_type, str) and re.fullmatch(r"[a-z0-9-]{1,80}", error_type) else ""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def query_key(term):
    return " ".join(term.split()).casefold()


class ApifyGoogleSearch:
    identifier_name = ACTOR_ID

    def __init__(self, config, deadline):
        self.config = config
        self.deadline = deadline
        self.opener = build_opener(NoRedirect())

    def request(self, path, *, parameters=None, payload=None, deadline=None):
        deadline = min(self.deadline, deadline or self.deadline)
        url = f"https://api.apify.com/v2/{path}"
        if parameters:
            url += "?" + urlencode(parameters)
        request = Request(url, data=json.dumps(payload).encode() if payload is not None else None, headers={
            "Authorization": f"Bearer {self.config.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        })
        for attempt in range(3):
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise CollectionError("timeout", "Apify execution exceeded its time limit.")
            delay = 2 ** attempt
            try:
                with self.opener.open(request, timeout=min(15, remaining)) as response:
                    raw = response.read(MAX_RESPONSE_BYTES + 1)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise CollectionError("provider_response", "Apify response exceeds the supported size.")
                return json.loads(raw)
            except HTTPError as exc:
                code = exc.code
                retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
                apify_error = _apify_error_type(exc)
                exc.close()
                if apify_error:
                    # Apify's error type (e.g. max-total-charge-usd-below-minimum) is safe to log.
                    logger.warning("Apify rejected a request.", extra={"status_code": code, "apify_error": apify_error})
                if code in {401, 403}:
                    raise CollectionError("provider_auth", "Apify rejected the configured credentials.") from None
                if code not in TRANSIENT or (payload is not None and code != 429):
                    raise CollectionError("provider_http", "Apify rejected the request.") from None
                if retry_after.isdecimal() and len(retry_after) <= 5:
                    delay = max(delay, int(retry_after))
                error = CollectionError("rate_limit" if code == 429 else "provider_http", "Apify is rate limited or unavailable.")
            except (URLError, OSError):
                error = CollectionError("provider_network", "Apify network request failed or timed out.")
                # A lost response to a start request can still mean the Actor was launched.
                if payload is not None:
                    raise error from None
            except (ValueError, RecursionError):
                raise CollectionError("provider_response", "Apify returned invalid JSON.") from None
            if attempt == 2 or monotonic() + delay >= deadline:
                raise error from None
            sleep(delay)

    def collect(self, queries, charge_limit):
        timeout = min(self.config.actor_timeout, int(self.deadline - monotonic()) - 15)
        if timeout < 15:
            raise CollectionError("timeout", "There is insufficient time to start another Apify batch.")
        response = self.request("acts/apify~google-search-scraper/runs", parameters={
            "timeout": timeout,
            # Apify rejects runs of this Actor whose ceiling is below its minimum (HTTP 400,
            # max-total-charge-usd-below-minimum). The ceiling is only an upper bound: actual cost
            # is one results page per query, at most BATCH_SIZE queries per run.
            "maxTotalChargeUsd": str(max(Decimal(str(charge_limit)), MINIMUM_RUN_CHARGE)),
            "restartOnError": "false",
        }, payload={
            "queries": "\n".join(queries),
            "countryCode": self.config.country,
            "languageCode": self.config.language,
            "maxPagesPerQuery": 1,
            "saveHtml": False,
            "saveHtmlToKeyValueStore": False,
            "includeUnfilteredResults": False,
            "aiOverview": {"scrapeFullAiOverview": False},
            "aiModeSearch": {"enableAiMode": False},
            "geminiSearch": {"enableGemini": False},
            "perplexitySearch": {"enablePerplexity": False},
            "chatGptSearch": {"enableChatGpt": False},
            "copilotSearch": {"enableCopilot": False},
            "websiteContentScraper": {"enable": False},
        })
        run = self.run_data(response)
        poll_deadline = min(self.deadline, monotonic() + timeout + 15)
        while run.get("status") in RUN_STATUSES:
            if monotonic() + 2 >= poll_deadline:
                raise CollectionError("timeout", "Apify Actor did not complete before the deadline.")
            sleep(2)
            run_id = self.identifier(run.get("id"))
            run = self.run_data(self.request(f"actor-runs/{run_id}", deadline=poll_deadline))
        if run.get("status") != "SUCCEEDED":
            raise CollectionError("actor_failed", "Apify Actor did not complete successfully.")
        dataset = self.identifier(run.get("defaultDatasetId"))
        return self.organic_results(dataset, queries)

    @staticmethod
    def identifier(value):
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9]{1,64}", value):
            raise CollectionError("provider_response", "Apify returned an invalid identifier.")
        return value

    @staticmethod
    def run_data(response):
        if not isinstance(response, dict) or not isinstance(response.get("data"), dict):
            raise CollectionError("provider_response", "Apify returned an invalid Actor run response.")
        return response["data"]

    def organic_results(self, dataset, queries):
        candidates = {query_key(query): [] for query in queries}
        for offset in range(0, len(queries) + PAGE_SIZE, PAGE_SIZE):
            rows = self.request(f"datasets/{dataset}/items", parameters={
                "offset": offset, "limit": PAGE_SIZE, "format": "json", "fields": "searchQuery,organicResults",
            })
            if not isinstance(rows, list) or len(rows) > PAGE_SIZE:
                raise CollectionError("provider_response", "Apify returned an invalid dataset page.")
            for row in rows:
                if not isinstance(row, dict) or not isinstance(row.get("searchQuery"), dict):
                    raise CollectionError("provider_response", "Apify returned an invalid search record.")
                term = row["searchQuery"].get("term")
                organic = row.get("organicResults")
                if not isinstance(term, str) or not isinstance(organic, list):
                    raise CollectionError("provider_response", "Apify returned an invalid organic result list.")
                if query_key(term) in candidates:
                    results = candidates[query_key(term)]
                    for entry in organic[:max(0, self.config.max_results - len(results))]:
                        if isinstance(entry, dict):
                            results.append({"searchQuery": row["searchQuery"], **entry})
            if len(rows) < PAGE_SIZE:
                break
        return candidates


@dataclass(frozen=True)
class CoverageTargets:
    min_videos: int
    min_courses: int

    @classmethod
    def from_environment(cls):
        return cls(
            bounded_int("LEARNING_RESOURCE_MIN_VIDEOS", 5, 5, 20),
            bounded_int("LEARNING_RESOURCE_MIN_COURSES", 5, 5, 20),
        )
