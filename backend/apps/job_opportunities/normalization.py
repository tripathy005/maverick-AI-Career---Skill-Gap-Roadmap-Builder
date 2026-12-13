import hashlib
import ipaddress
import json
import re
from datetime import datetime, time, timezone as utc
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from apps.learning_resources.normalization import plain_text


EMPLOYMENT = {"internship", "full_time", "part_time", "contract", "temporary", "unknown"}
WORK_MODE = {"remote", "hybrid", "onsite", "unknown"}
EXPERIENCE = {"entry_level", "experienced", "unknown"}
AVAILABILITY = {"active", "expired", "unknown"}
TRACKING = {"gclid", "fbclid", "ref", "referrer", "source", "trackingid"}
SENSITIVE_QUERY_FIELDS = {"password", "token", "access_token", "session", "sessionid", "email", "api_key"}
CONTACT = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|(?<!\w)\+\d[\d ().-]{8,}\d")


def text(value, limit):
    return CONTACT.sub("[contact removed]", plain_text(value, limit))[:limit]


def multiline_text(value, limit):
    """Like text(), but keeps line breaks (one blank line at most) so descriptions stay readable."""
    if not isinstance(value, str):
        return ""
    lines, blank = [], False
    for raw in value[:8000].splitlines():
        line = text(raw, limit)
        if line:
            lines.append(line)
            blank = False
        elif lines and not blank:
            lines.append("")
            blank = True
    return "\n".join(lines).strip()[:limit]


def public_url(value):
    if not isinstance(value, str) or len(value) > 1500 or any(
        not char.isprintable() or char.isspace() or char in '\\<>"' for char in value
    ):
        return ""
    try:
        url = urlsplit(value)
        host = (url.hostname or "").encode("idna").decode("ascii").lower()
        if url.scheme != "https" or url.username is not None or url.port is not None:
            return ""
        if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}", host):
            return ""
        if host.endswith((".local", ".localhost", ".internal", ".invalid", ".test", ".onion")):
            return ""
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            return ""
        parameters = parse_qsl(url.query, max_num_fields=50, errors="strict")
        if any(key.casefold() in SENSITIVE_QUERY_FIELDS or CONTACT.search(value) for key, value in parameters):
            return ""
        return urlunsplit(("https", host, url.path or "/", url.query, ""))
    except (ValueError, UnicodeError):
        return ""


def canonical_url(value):
    if not value:
        return ""
    url = urlsplit(value)
    try:
        pairs = parse_qsl(url.query, keep_blank_values=True, max_num_fields=50, errors="strict")
    except (ValueError, UnicodeError):
        return ""
    pairs = [(key, val) for key, val in pairs if not key.casefold().startswith("utm_") and key.casefold() not in TRACKING]
    return urlunsplit((url.scheme, url.netloc, url.path.rstrip("/") or "/", urlencode(sorted(pairs)), ""))


def listing_url(value):
    if not value:
        return False
    url = urlsplit(value)
    # Generic company career pages cannot identify a vacancy.
    return bool(re.search(r"/(?:jobs?|vacanc(?:y|ies)|positions?|postings?|requisitions?|apply)/[^/]*\d", url.path, re.I) or any(
        re.sub(r"[-_]", "", key.casefold()) in {"jobid", "jk", "ghjid", "requisitionid", "postingid"}
        for key, _ in parse_qsl(url.query)
    ))


def timestamp(value, *, end_of_day=False):
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            day = parse_date(value)
            return datetime.combine(day, time.max if end_of_day else time.min, tzinfo=utc.utc) if day else None
        result = parse_datetime(value)
        return result if result and timezone.is_aware(result) else None
    except ValueError:
        return None


def number(value, upper):
    if type(value) not in (str, int, float) or len(str(value)) > 24:
        return None
    try:
        amount = Decimal(str(value))
        if amount.is_finite() and 0 <= amount <= upper and amount == amount.quantize(Decimal("0.01")):
            return amount.quantize(Decimal("0.01"))
    except InvalidOperation:
        pass
    return None


def labels(value, limit=80):
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(item for entry in value[:30] if (item := text(entry, limit))))


def choice(record, key, options):
    value = record.get(key)
    return value if isinstance(value, str) and value in options else "unknown"


def safe_metadata(raw):
    # Adapters provide only documented, useful fields. Keep text as data and strip contacts.
    fields = {"highlights", "qualifications", "responsibilities", "benefits", "salary", "application_options",
              "source", "job_id", "posting", "location", "description"}
    if not isinstance(raw, dict):
        return {}

    def scrub(value, depth=0):
        if isinstance(value, str):
            return text(value, 800)
        if depth < 3 and isinstance(value, list):
            return [scrub(item, depth + 1) for item in value[:15]]
        if depth < 3 and isinstance(value, dict):
            return {text(key, 60): scrub(item, depth + 1) for key, item in list(value.items())[:15]}
        if type(value) in (bool, int) and (type(value) is bool or abs(value) <= 2**53):
            return value
        return None

    output = {}
    for key in sorted(fields & raw.keys()):
        value = scrub(raw[key])
        if len(json.dumps({**output, key: value})) <= 12000:
            output[key] = value
    return output


def normalized(record):
    if not isinstance(record, dict):
        return None
    title, company = text(record.get("title"), 240), text(record.get("company"), 200)
    original = public_url(record.get("source_url"))
    links = {}
    if isinstance(record.get("application_links"), list):
        for option in record["application_links"][:20]:
            if isinstance(option, dict):
                url = public_url(option.get("url"))
                key = canonical_url(url)
                if key:
                    links.setdefault(key, {"url": url, "source": text(option.get("source"), 100) or None})
    if not title or not company or not (original or links):
        return None
    currency = record.get("currency")
    currency = currency if isinstance(currency, str) and re.fullmatch(r"[A-Z]{3}", currency) else ""
    salary_min, salary_max = (number(record.get(key), 999999999999) for key in ("salary_min", "salary_max"))
    years_min, years_max = (number(record.get(key), 80) for key in ("experience_min", "experience_max"))
    if salary_min is not None and salary_max is not None and salary_min > salary_max:
        salary_min = salary_max = None
    if years_min is not None and years_max is not None and years_min > years_max:
        years_min = years_max = None
    fields = {
        "title": title, "company": company, "location": text(record.get("location"), 240),
        "employment_type": choice(record, "employment_type", EMPLOYMENT),
        "work_mode": choice(record, "work_mode", WORK_MODE),
        "experience_level": choice(record, "experience_level", EXPERIENCE),
        "availability": choice(record, "availability", AVAILABILITY),
        "currency": currency, "salary_min": salary_min, "salary_max": salary_max,
        "posted_at": timestamp(record.get("posted_at")),
        "application_deadline": timestamp(record.get("application_deadline"), end_of_day=True),
        "last_verified_at": timestamp(record.get("last_verified_at")),
    }
    details = {key: text(record.get(key), limit) or None for key, limit in {
        "city": 100, "state": 100, "country": 100, "industry": 100,
        "salary_text": 240, "relative_posted": 100, "source_name": 100, "external_id": 200,
    }.items()}
    details["description"] = multiline_text(record.get("description"), 4000) or None
    details.update({
        "source_url": original or None, "canonical_url": canonical_url(original) or next(iter(links), None),
        "company_website": public_url(record.get("company_website")) or None,
        "company_logo_url": public_url(record.get("company_logo_url")) or None,
        "application_links": list(links.values()), "required_skills": labels(record.get("required_skills")),
        "preferred_skills": labels(record.get("preferred_skills")),
        "qualifications": labels(record.get("qualifications"), 160),
        "qualification_codes": labels(record.get("qualification_codes")),
        "experience_min": str(years_min) if years_min is not None else None,
        "experience_max": str(years_max) if years_max is not None else None,
        "salary_period": choice(record, "salary_period", {"hour", "day", "week", "month", "year"}),
    })
    return fields, details, safe_metadata(record.get("provider_metadata"))


def identity_keys(provider, fields, details):
    keys = []
    if details["external_id"]:
        keys.append(("provider", provider, details["external_id"]))
    for value in [details["canonical_url"], *(item["url"] for item in details["application_links"])]:
        url = canonical_url(value)
        if listing_url(url):
            # Company evidence reduces false merges across shared boards or aggregators.
            keys.append(("url", fields["company"].casefold(), url))
    if not keys:
        keys.append(("conservative", provider, fields["title"].casefold(), fields["company"].casefold(),
                     fields["location"].casefold(), str(fields["posted_at"]), details["canonical_url"], details["description"]))
    return list(dict.fromkeys(hashlib.sha256(json.dumps(key).encode()).hexdigest() for key in keys))

