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
- Pricing (pay per event, free tier, read from Apify on 2026-12-17): $0.01 per run plus $0.0049
  per job. Each search is costed up front: its estimate and a per-run `maxTotalChargeUsd` ceiling are
  derived from the number of jobs it asks for, and the searches of a batch are funded in order
  until JOB_MAX_CHARGE_USD is used up (the rest wait for the next run instead of failing it).
One Actor run is started per search. At most MAX_PARALLEL_RUNS run at once (the Apify free plan
allows 5 concurrent runs), and each wave is polled within the deadline.
"""
import logging
import os
import re
from collections import Counter
from dataclasses import dataclass
from datetime import timedelta, timezone as dt_timezone
from decimal import ROUND_UP, Decimal
from time import monotonic, sleep
from types import SimpleNamespace

from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.learning_resources.provider import RUN_STATUSES, ApifyGoogleSearch, CollectionError, bounded_int

logger = logging.getLogger("maverick.jobs")

ACTOR_ID = "agentx/all-jobs-scraper"
ACTOR_PATH = "agentx~all-jobs-scraper"
START_FEE = Decimal("0.01")
RESULT_FEE = Decimal("0.0049")  # per job, free tier (Actor pricing since 2026-11-30)
MIN_RUN_CAP = Decimal("0.05")  # smallest maxTotalChargeUsd verified to be accepted for this Actor
CAP_MARGIN = Decimal("1.1")
MAX_PARALLEL_RUNS = 3
RUN_TIMEOUT_SECONDS = 180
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
    """Jobs kept for each role search across all platforms (the Actor itself only limits per platform)."""
    return bounded_int("JOB_RESULTS_PER_SEARCH", 10, 1, 100)


def supplement_results():
    """Jobs kept for each supplemental (skill or level focused) search of a role."""
    return bounded_int("JOB_RESULTS_PER_SUPPLEMENT", 3, 1, 30)


@dataclass(frozen=True)
class PlannedSearch:
    search: object
    keep: int
    per_platform: int
    estimate: Decimal
    cap: Decimal


def plan_searches(searches, settings, platform_count):
    """Cost each search up front: the Actor's max_results is per platform, so ask each platform for an
    equal share (rounded up) and keep `keep` jobs afterwards."""
    base_keep = min(results_per_search(), settings.max_per_role)
    supplement_keep = min(supplement_results(), base_keep)
    planned = []
    for search in searches:
        keep = supplement_keep if search.modifier else base_keep
        per_platform = -(-keep // platform_count)
        estimate = START_FEE + RESULT_FEE * per_platform * platform_count
        cap = max(MIN_RUN_CAP, (estimate * CAP_MARGIN).quantize(Decimal("0.01"), rounding=ROUND_UP))
        planned.append(PlannedSearch(search, keep, per_platform, estimate, cap))
    return planned


def fund_searches(planned, charge):
    """The longest prefix of `planned` whose estimated cost fits in `charge`, and that cost."""
    funded, total = [], Decimal(0)
    for item in planned:
        if total + item.estimate > charge:
            break
        funded.append(item)
        total += item.estimate
    return funded, total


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
        # Totals across every collect() call of one collection, printed by the scheduled command.
        self.stats = Counter()

    def collect(self, searches, settings, *, deadline):
        if not searches:
            return {}
        country = COUNTRY_NAMES.get(settings.country)
        if country is None:
            raise CollectionError("configuration", "JOB_SEARCH_COUNTRY is not supported by the jobs Actor.")
        platforms = configured_platforms()
        planned = plan_searches(searches, settings, len(platforms))
        funded, estimate = fund_searches(planned, settings.max_charge)
        if not funded:
            raise CollectionError("configuration", "JOB_MAX_CHARGE_USD is too low to fund even one job search.")
        # Searches beyond the budget return no jobs now; the scheduled run picks the neediest roles first
        # and the rest are collected on a later day, so a small budget never fails the whole run.
        self.stats["requested"] += len(planned)
        self.stats["funded"] += len(funded)
        self.stats["estimated_usd"] += estimate
        if len(funded) < len(planned):
            logger.warning("The job budget funds part of this batch.")

        client = ApifyGoogleSearch(SimpleNamespace(token=self.token), deadline)
        posted_since = (timezone.now() - timedelta(days=POSTED_WITHIN_DAYS)).date().isoformat()
        results = {item.search: [] for item in planned}
        started = succeeded = 0
        last_error = None
        for offset in range(0, len(funded), MAX_PARALLEL_RUNS):
            run_timeout = min(int(deadline - monotonic()) - 20, RUN_TIMEOUT_SECONDS)
            if run_timeout < 30:
                break  # not enough time to start another wave; keep what has been collected
            wave = {}
            for item in funded[offset:offset + MAX_PARALLEL_RUNS]:
                payload = {
                    "keyword": " ".join(filter(None, (item.search.title, item.search.modifier))),
                    "country": country,
                    "max_results": item.per_platform,
                    "platforms": platforms,
                    "posted_since": posted_since,
                    "job_type": "internship" if item.search.modifier == "internship" else "all",
                }
                if settings.location and settings.location.casefold() != country.casefold():
                    payload["location"] = settings.location
                try:
                    response = client.request(f"acts/{ACTOR_PATH}/runs", parameters={
                        "timeout": run_timeout, "maxTotalChargeUsd": str(item.cap), "restartOnError": "false",
                    }, payload=payload)
                    wave[item] = client.run_data(response)
                    started += 1
                except CollectionError as error:
                    last_error = error  # one rejected start must not discard the other roles
            while any(run.get("status") in RUN_STATUSES for run in wave.values()):
                if monotonic() + POLL_SECONDS >= deadline:
                    break
                sleep(POLL_SECONDS)
                for item, run in wave.items():
                    if run.get("status") in RUN_STATUSES:
                        wave[item] = client.run_data(client.request(f"actor-runs/{client.identifier(run.get('id'))}"))
            for item, run in wave.items():
                if run.get("status") != "SUCCEEDED":
                    self.stats["failed"] += 1  # failed, timed out or unfinished: this role waits for the next run
                    continue
                dataset = client.identifier(run.get("defaultDatasetId"))
                rows = client.request(f"datasets/{dataset}/items", parameters={
                    "format": "json", "clean": "true", "limit": item.per_platform * len(platforms),
                    "fields": OUTPUT_FIELDS,
                })
                if not isinstance(rows, list):
                    raise CollectionError("provider_response", "The jobs Actor returned an invalid dataset.")
                results[item.search] = balanced([record for row in rows if (record := to_record(row))], item.keep)
                succeeded += 1
                self.stats["succeeded"] += 1
        if not started:
            raise last_error or CollectionError("timeout", "There is insufficient time to start the jobs Actor.")
        if not succeeded:
            raise CollectionError("actor_failed", "The jobs Actor did not complete successfully.")
        return results
