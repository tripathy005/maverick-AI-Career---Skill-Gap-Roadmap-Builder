import json
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from html import unescape
from urllib.parse import parse_qs, urlsplit

from django.utils.html import strip_tags

VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
PLAYLIST_ID = re.compile(r"[A-Za-z0-9_-]{10,100}")
COURSE_PATHS = {
    "udemy.com": ("udemy", r"/course/[A-Za-z0-9_-]+"),
    "coursera.org": ("coursera", r"/(?:learn|specializations|professional-certificates)/[A-Za-z0-9_-]+"),
    "edx.org": ("edx", r"/(?:learn/[A-Za-z0-9_-]+|course)/[A-Za-z0-9_-]+"),
    "freecodecamp.org": ("freecodecamp", r"/learn/(?:[A-Za-z0-9_-]+/){0,2}[A-Za-z0-9_-]+"),
}
EDUCATIONAL = re.compile(r"\b(tutorial|learn|course|training|guide|lesson|workshop|walkthrough|build|playlist)\b", re.I)


@dataclass(frozen=True)
class Candidate:
    kind: str
    platform: str
    external_id: str
    url: str
    metadata: dict
    provider_metadata: dict = field(default_factory=dict)


def plain_text(value, length):
    if not isinstance(value, str):
        return ""
    # Strip markup after entity decoding and remove any remaining angle brackets.
    plain = strip_tags(unescape(value[:4000])).replace("<", "").replace(">", "")
    return " ".join("".join(char if char.isprintable() else " " for char in plain).split())[:length]


def source_url(value):
    if not isinstance(value, str) or len(value) > 1500 or any(not c.isprintable() or c.isspace() or c in "\\<>" for c in value):
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme == "https" and parsed.hostname and parsed.netloc.lower() == parsed.hostname:
            return parsed
    except ValueError:
        pass
    return None


def normalize_video(parsed):
    host = parsed.hostname
    params = parse_qs(parsed.query)
    if host == "youtu.be":
        video = parsed.path.removeprefix("/")
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        if parsed.path == "/playlist":
            ids = params.get("list", [])
            if len(ids) == 1 and PLAYLIST_ID.fullmatch(ids[0]):
                playlist = ids[0]
                return "youtube", f"playlist:{playlist}", f"https://www.youtube.com/playlist?list={playlist}", "playlist"
            return None
        ids = params.get("v", [])
        video = ids[0] if parsed.path == "/watch" and len(ids) == 1 else ""
        if parsed.path.startswith(("/shorts/", "/live/")):
            video = parsed.path.split("/")[-1] if parsed.path.count("/") == 2 else ""
    else:
        return None
    if VIDEO_ID.fullmatch(video):
        return "youtube", video, f"https://www.youtube.com/watch?v={video}", "video"
    return None


def normalize_course(parsed):
    host = parsed.hostname.removeprefix("www.")
    rule = COURSE_PATHS.get(host)
    path = parsed.path.rstrip("/")
    if rule and len(path) <= 230 and re.fullmatch(rule[1], path):
        return rule[0], path, f"https://www.{host}{path}", "course"
    return None


RAW_FIELDS = (
    "title", "websiteTitle", "url", "displayedUrl", "description", "emphasizedKeywords",
    "siteLinks", "productInfo", "type", "position", "date", "searchQuery", "channel",
    "publisher", "instructor", "organization", "thumbnailUrl", "duration", "viewCount",
    "publishedDate", "language", "price", "currency", "rating", "averageRating",
    "numberOfReviews", "certificationAvailable",
)


def bounded_record(raw):
    if not isinstance(raw, dict):
        return {}
    result = {}
    size = 0
    for field_name in RAW_FIELDS:
        if field_name not in raw:
            continue
        try:
            encoded = json.dumps(raw[field_name], allow_nan=False, ensure_ascii=False)
            byte_size = len(encoded.encode("utf-8"))
        except (ValueError, TypeError, RecursionError):
            continue
        if "\\u0000" not in encoded and byte_size <= 4096 and size + byte_size <= 12000:
            result[field_name] = raw[field_name]
            size += byte_size
    return result


def safe_integer(value):
    return value if type(value) is int and 0 <= value <= 2**53 - 1 else None


def explicit_date(value):
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            pass
    return None


def decimal_value(value, maximum):
    if type(value) not in (int, float, str) or len(str(value)) > 24:
        return None
    try:
        number = Decimal(str(value))
        if number.is_finite() and 0 <= number <= maximum:
            return str(number)
    except InvalidOperation:
        pass
    return None


def optional_metadata(raw, kind):
    thumbnail = source_url(raw.get("thumbnailUrl"))
    thumbnail_url = None
    if thumbnail and thumbnail.hostname in {"i.ytimg.com", "img.youtube.com"}:
        thumbnail_url = thumbnail.geturl()
    duration = raw.get("duration")
    if isinstance(duration, str):
        duration = plain_text(duration, 60) or None
    else:
        duration = safe_integer(duration)
    currency = raw.get("currency")
    certified = raw.get("certificationAvailable")
    rating = raw["rating"] if "rating" in raw else raw.get("averageRating")
    return {
        "channel": plain_text(raw.get("channel"), 150) or None,
        "publisher": plain_text(raw.get("publisher"), 150) or None,
        "instructor": plain_text(raw.get("instructor"), 150) or None,
        "organization": plain_text(raw.get("organization"), 150) or None,
        "thumbnail_url": thumbnail_url,
        "duration": duration,
        "view_count": safe_integer(raw.get("viewCount")),
        "published_date": explicit_date(raw.get("publishedDate") or raw.get("date")),
        "language": plain_text(raw.get("language"), 32) or None,
        "currency": currency if kind == "course" and isinstance(currency, str) and re.fullmatch("[A-Z]{3}", currency) else None,
        "price": decimal_value(raw.get("price"), 10000000) if kind == "course" else None,
        "rating": decimal_value(rating, 5) if kind == "course" else None,
        "certification_available": certified if kind == "course" and type(certified) is bool else None,
    }


def normalize_result(raw, kind, collected_at, *, query=None, provider="apify/google-search-scraper"):
    if not isinstance(raw, dict) or raw.get("type") not in (None, "organic"):
        return None
    title = plain_text(raw.get("title"), 240)
    description = plain_text(raw.get("description"), 800)
    parsed = source_url(raw.get("url"))
    if not title or not parsed:
        return None
    identity = normalize_video(parsed) if kind == "video" else normalize_course(parsed)
    if not identity:
        return None
    platform, external_id, url, content_format = identity
    text = f"{title} {description}"
    if not EDUCATIONAL.search(text):
        return None
    title_text = title.casefold()
    if kind == "video" and content_format != "playlist":
        if re.search(r"\bone[- ]?shot\b|\bfull course\b|\bcomplete course\b|\bin one video\b", title_text):
            content_format = "one_shot"
        elif re.search(r"\b(series|part [0-9]+)\b", title_text):
            content_format = "series"
        elif re.search(r"\b(build|hands-on|demo|project|walkthrough)\b", title_text):
            content_format = "practical"
        else:
            content_format = "tutorial"

    difficulty = "unknown"
    for label, pattern in (
        ("beginner", r"\b(beginner[s]?|fundamentals|getting started|introduction|basics)\b"),
        ("intermediate", r"\bintermediate\b"), ("advanced", r"\badvanced\b"),
    ):
        if re.search(pattern, text, re.I):
            difficulty = label if difficulty == "unknown" else "mixed"
    pricing = "unknown"
    if kind == "course":
        lowered = text.casefold()
        if re.search(r"\bfree (online )?course\b|\b100% free\b", lowered) and not re.search(
            r"\b(trial|preview|sample|paid|subscription|free to audit)\b", lowered,
        ):
            pricing = "free"
        elif re.search(r"\bpaid (online )?course\b|\b(?:enroll|enrol) for (?:\$|₹|€|£)\s*\d", lowered):
            pricing = "paid"
    optional = optional_metadata(raw, kind)
    if optional["price"] and optional["currency"] and Decimal(optional["price"]) > 0:
        pricing = "paid"
    if kind == "course" and pricing == "unknown" and not re.search(
        r"\b(free|trial|paid|price|subscription|audit)\b", text, re.I,
    ):
        # Platform defaults only when the text has no pricing evidence at all: freeCodeCamp is
        # always free and Udemy courses are paid. Ambiguous text (e.g. "free trial") stays unknown.
        pricing = {"freecodecamp": "free", "udemy": "paid"}.get(platform, "unknown")
    return Candidate(kind, platform, external_id, url, {
        **optional,
        "original_url": raw["url"],
        "source_provider": provider,
        "search_query": query,
        "search_position": safe_integer(raw.get("position")),
        "title": title,
        "description": description or None,
        "format": content_format,
        "difficulty": difficulty if difficulty != "mixed" else "unknown",
        "pricing": pricing,
        "certification_related": kind == "course" and bool(re.search(r"\b(certification|certificate)\b", text, re.I)),
        "project_based": kind == "course" and bool(re.search(r"\b(project.based|hands.on project|guided project)\b", text, re.I)),
        "availability": "unknown",
        "collected_at": collected_at,
    }, bounded_record(raw))
