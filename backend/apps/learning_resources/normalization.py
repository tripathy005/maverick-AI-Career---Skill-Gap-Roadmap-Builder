import re
from dataclasses import dataclass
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


def plain_text(value, length):
    if not isinstance(value, str):
        return ""
    # Strip markup after entity decoding and remove any remaining angle brackets.
    plain = strip_tags(unescape(value[:4000])).replace("<", "").replace(">", "")
    return " ".join("".join(char if char.isprintable() else " " for char in plain).split())[:length]


def source_url(value):
    if not isinstance(value, str) or len(value) > 1500 or any(c.isspace() or c in "\\<>" for c in value):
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


def normalize_result(raw, kind, collected_at):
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
        if re.search(r"\b(series|part [0-9]+)\b", title_text):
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
    return Candidate(kind, platform, external_id, url, {
        "title": title,
        "description": description or None,
        "format": content_format,
        "difficulty": difficulty if difficulty != "mixed" else "unknown",
        "pricing": pricing,
        "certification_related": kind == "course" and bool(re.search(r"\b(certification|certificate)\b", text, re.I)),
        "project_based": kind == "course" and bool(re.search(r"\b(project.based|hands.on project|guided project)\b", text, re.I)),
        "channel": None,
        "availability": "unknown",
        "collected_at": collected_at,
    })
