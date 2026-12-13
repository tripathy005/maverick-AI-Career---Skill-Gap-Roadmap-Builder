"""Adapter for the third-party Apify Actor `agentx/all-jobs-scraper`.

Contract verified on 2026-12-13 from the Actor's published input and dataset schemas:
- Input (required): `keyword`, `country` (a country *name*, e.g. "India"), `max_results` (rows per
  platform). Optional: `platforms`, `location`, `posted_since` (date), `job_type`
  (all, fulltime, parttime, internship, contract).
- Output items: `title`, `company_name`, `platform`, `platform_url`, `official_url`, `location`
  {raw, country, ...}, `description`, `job_type`, `job_level`, `work_mode`, `is_remote`, `skills`
  (text), `experience_range`, `salary_minimum`, `salary_maximum`, `salary_currency`,
  `salary_period`, `posted_date`, `valid_through`, `company_industry`, `company_website`,
  `company_logo`. Contact fields (`emails`, `phones`) are never requested or stored.
- Pricing: pay per event, a start fee per run plus a fee per dataset item. Each run is capped
  with `maxTotalChargeUsd`, and the whole collection stays within JOB_MAX_CHARGE_USD.
One Actor run is started per search and all runs are polled together, within the deadline.
"""
import os
import re
from datetime import timedelta, timezone as dt_timezone
from decimal import ROUND_DOWN, Decimal
from time import monotonic, sleep
from types import SimpleNamespace

from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.learning_resources.provider import RUN_STATUSES, ApifyGoogleSearch, CollectionError, bounded_int

ACTOR_ID = "agentx/all-jobs-scraper"
ACTOR_PATH = "agentx~all-jobs-scraper"
START_FEE = Decimal("0.01")
RESULT_FEE = Decimal("0.0035")  # highest published per-item price (free tier)
POSTED_WITHIN_DAYS = 30
POLL_SECONDS = 3
# The Actor's `country` input takes country names. Add entries after checking the Actor's list.
COUNTRY_NAMES = {"IN": "India"}
SUPPORTED_PLATFORMS = frozenset({
    "LinkedIn", "Indeed", "Naukri.com", "ZipRecruiter", "Jooble", "Glassdoor", "Jobstreet", "Stepstone",
    "InfoJobs", "Talent.com", "foundit", "Glints", "Totaljobs", "Freelancer.com", "Jobright", "Bayt.com",
    "Reed.co.uk", "CV-Library", "Greenhouse", "Lever", "Ashby",
})
DEFAULT_PLATFORMS = ("LinkedIn", "Indeed", "Naukri.com")
OUTPUT_FIELDS = ",".join((
    "platform", "platform_url", "official_url", "title", "posted_date", "valid_through", "location", "is_remote",
    "description", "job_type", "job_level", "skills", "work_mode", "experience_range", "salary_period",
    "salary_minimum", "salary_maximum", "salary_currency", "company_name", "company_industry",
    "company_website", "company_logo",
))


def results_per_search():
    """Total jobs kept per search across all platforms (the Actor itself only limits per platform)."""
    return bounded_int("JOB_RESULTS_PER_SEARCH", 10, 1, 100)


def balanced(records, limit):
    """Take up to `limit` records round-robin by platform, so every platform stays represented."""
    groups = {}
    for record in records:
        groups.setdefault(record.get("source_name") or "", []).append(record)
    picked, queues = [], [list(items) for items in groups.values()]
    while len(picked) < limit and any(queues):
        for queue in queues:
            if queue and len(picked) < limit:
                picked.append(queue.pop(0))
    return picked


def configured_platforms():
    raw = os.getenv("JOB_PLATFORMS", ",".join(DEFAULT_PLATFORMS))
    platforms = list(dict.fromkeys(item.strip() for item in raw.split(",") if item.strip()))
    if not 1 <= len(platforms) <= 5 or any(item not in SUPPORTED_PLATFORMS for item in platforms):
        raise CollectionError("configuration", "JOB_PLATFORMS must list 1 to 5 supported job platforms.")
    return platforms


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _timestamp(value):
    """ISO date or datetime text -> ISO text the normalizer accepts; anything else -> None."""
    value = _text(value)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return value
    try:
        parsed = parse_datetime(value) if value else None
    except ValueError:
        return None
    if parsed is None:
        return None
    if timezone.is_naive(parsed):
        parsed = parsed.replace(tzinfo=dt_timezone.utc)
    return parsed.isoformat()


BOILERPLATE_LINES = {"show more", "show less"}


def clean_description(value):
    """Turn the Actor's Markdown description into plain readable text with line breaks."""
    lines = []
    for line in _text(value).splitlines():
        line = re.sub(r"\\([*_#\-])", r"\1", line)        # escaped Markdown characters
        line = re.sub(r"\*{2,}|_{2,}", "", line)           # bold / italic markers
        line = re.sub(r"^\s*#{1,6}\s*", "", line)           # headings
        line = re.sub(r"^\s*[-*•]\s+", "• ", line)         # list items
        line = re.sub(r"^\*+(?=\S)|(?<=\S)\*+$", "", line.strip())  # stray asterisks at the edges
        if line.casefold() in BOILERPLATE_LINES:
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def _employment(value):
    compact = re.sub(r"[^a-z]", "", _text(value).casefold())
    for needle, label in (("intern", "internship"), ("fulltime", "full_time"), ("parttime", "part_time"),
                          ("contract", "contract"), ("temporary", "temporary"), ("temp", "temporary")):
        if needle in compact:
            return label
    return "unknown"


def _work_mode(row):
    text = _text(row.get("work_mode")).casefold()
    if "hybrid" in text:
        return "hybrid"
    if row.get("is_remote") is True or "remote" in text or "home" in text:
        return "remote"
    if "site" in text or "office" in text:
        return "onsite"
    return "unknown"


def _years(value):
    numbers = [float(item) for item in re.findall(r"\d+(?:\.\d+)?", _text(value))[:2]]
    numbers = [number for number in numbers if number <= 80]
    if not numbers:
        return None, None
    low = numbers[0]
    high = numbers[1] if len(numbers) > 1 and numbers[1] >= low else None
    return int(low) if low.is_integer() else low, (int(high) if high is not None and high.is_integer() else high)


def _experience(level, minimum_years):
    text = _text(level).casefold()
    if any(word in text for word in ("intern", "entry", "junior", "fresher", "graduate", "trainee")):
        return "entry_level"
    if any(word in text for word in ("senior", "mid", "lead", "manager", "principal", "director", "experienced")):
        return "experienced"
    if minimum_years is not None:
        return "entry_level" if minimum_years <= 1 else "experienced"
    return "unknown"


def _period(value):
    text = _text(value).casefold()
    for needle, label in (("year", "year"), ("annual", "year"), ("month", "month"), ("week", "week"),
                          ("day", "day"), ("daily", "day"), ("hour", "hour")):
        if needle in text:
            return label
    return None


def _number(value):
    return value if type(value) in (int, float) and value >= 0 else None


def to_record(row):
    """Map one Actor dataset item onto the internal record read by normalization.normalized()."""
    if not isinstance(row, dict):
        return None
    title, company = _text(row.get("title")), _text(row.get("company_name"))
    listing, official = _text(row.get("platform_url")), _text(row.get("official_url"))
    if not title or not company or not (listing or official):
        return None
    platform = _text(row.get("platform"))
    location = row.get("location")
    location = location if isinstance(location, dict) else {"raw": location}
    minimum_years, maximum_years = _years(row.get("experience_range"))
    currency = _text(row.get("salary_currency")).upper()
    skills = [item.strip() for item in re.split(r"[,;|\n]", _text(row.get("skills"))) if item.strip()][:30]
    posted = _timestamp(row.get("posted_date"))
    links = []
    if official:
        links.append({"url": official, "source": "Company website"})
    if listing and listing != official:
        links.append({"url": listing, "source": platform or "Job board"})
    return {
        "title": title, "company": company, "source_url": listing or official, "application_links": links,
        "location": _text(location.get("raw")), "city": _text(location.get("city")),
        "state": _text(location.get("state")), "country": _text(location.get("country")),
        "description": clean_description(row.get("description")), "industry": _text(row.get("company_industry")),
        "company_website": _text(row.get("company_website")), "company_logo_url": _text(row.get("company_logo")),
        "employment_type": _employment(row.get("job_type")), "work_mode": _work_mode(row),
        "experience_level": _experience(row.get("job_level"), minimum_years),
        "experience_min": minimum_years, "experience_max": maximum_years,
        "currency": currency if re.fullmatch(r"[A-Z]{3}", currency) else "",
        "salary_min": _number(row.get("salary_minimum")), "salary_max": _number(row.get("salary_maximum")),
        "salary_period": _period(row.get("salary_period")),
        "posted_at": posted, "relative_posted": None if posted else _text(row.get("posted_date")) or None,
        "application_deadline": _timestamp(row.get("valid_through")),
        "required_skills": skills, "source_name": platform or None,
        "provider_metadata": {"source": platform},
    }


class AllJobsScraper:
    identifier = ACTOR_ID

    def __init__(self, credentials):
        self.token = credentials.token

    def collect(self, searches, settings, *, deadline):
        if not searches:
            return {}
        country = COUNTRY_NAMES.get(settings.country)
        if country is None:
            raise CollectionError("configuration", "JOB_SEARCH_COUNTRY is not supported by the jobs Actor.")
        platforms = configured_platforms()
        client = ApifyGoogleSearch(SimpleNamespace(token=self.token), deadline)
        budget = (settings.max_charge / len(searches)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        affordable = int((budget - START_FEE) / RESULT_FEE) if budget > START_FEE else 0
        if affordable < len(platforms):
            raise CollectionError("configuration", "JOB_MAX_CHARGE_USD is too low for the selected job platforms.")
        # JOB_RESULTS_PER_SEARCH (e.g. 10) is the total for this batch, split across its searches; a
        # batch of supplemental searches therefore adds at most that many more. The Actor's
        # max_results is per platform, so ask each platform for an equal share (rounded up) and
        # trim to the share afterwards.
        total = min(results_per_search(), settings.max_per_role)
        shares = {
            search: max(1, total // len(searches) + (1 if index < total % len(searches) else 0))
            for index, search in enumerate(searches)
        }
        largest = max(shares.values())
        per_platform = max(1, min(-(-largest // len(platforms)), affordable // len(platforms)))
        timeout = int(deadline - monotonic()) - 20
        if timeout < 30:
            raise CollectionError("timeout", "There is insufficient time to start the jobs Actor.")
        posted_since = (timezone.now() - timedelta(days=POSTED_WITHIN_DAYS)).date().isoformat()

        runs = {}
        for search in searches:
            payload = {
                "keyword": " ".join(filter(None, (search.title, search.modifier))),
                "country": country,
                "max_results": per_platform,
                "platforms": platforms,
                "posted_since": posted_since,
                "job_type": "internship" if search.modifier == "internship" else "all",
            }
            if settings.location and settings.location.casefold() != country.casefold():
                payload["location"] = settings.location
            response = client.request(f"acts/{ACTOR_PATH}/runs", parameters={
                "timeout": timeout, "maxTotalChargeUsd": str(budget), "restartOnError": "false",
            }, payload=payload)
            runs[search] = client.run_data(response)

        while any(run.get("status") in RUN_STATUSES for run in runs.values()):
            if monotonic() + POLL_SECONDS >= deadline:
                raise CollectionError("timeout", "The jobs Actor did not complete before the deadline.")
            sleep(POLL_SECONDS)
            for search, run in runs.items():
                if run.get("status") in RUN_STATUSES:
                    run_id = client.identifier(run.get("id"))
                    runs[search] = client.run_data(client.request(f"actor-runs/{run_id}"))

        if not any(run.get("status") == "SUCCEEDED" for run in runs.values()):
            raise CollectionError("actor_failed", "The jobs Actor did not complete successfully.")
        results = {}
        for search, run in runs.items():
            if run.get("status") != "SUCCEEDED":
                results[search] = []  # one failed search must not discard the others
                continue
            dataset = client.identifier(run.get("defaultDatasetId"))
            rows = client.request(f"datasets/{dataset}/items", parameters={
                "format": "json", "clean": "true", "limit": per_platform * len(platforms), "fields": OUTPUT_FIELDS,
            })
            if not isinstance(rows, list):
                raise CollectionError("provider_response", "The jobs Actor returned an invalid dataset.")
            results[search] = balanced([record for row in rows if (record := to_record(row))], shares[search])
        return results
