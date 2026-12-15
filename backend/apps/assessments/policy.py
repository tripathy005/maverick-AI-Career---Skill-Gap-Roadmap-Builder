"""Deterministic backend policies: difficulty progression, daily limit, growth formula, configuration."""
import os
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

from .constants import DIFFICULTY_LEVELS, MAX_DIFFICULTY, MIN_DIFFICULTY, QUESTION_COUNT
from .models import Assessment

TWO_PLACES = Decimal("0.01")
MAX_GROWTH_SCORE = Decimal("100.00")
GROWTH_DIVISOR = Decimal(5)


def _bounded_int(name, default, minimum, maximum):
    try:
        value = int(os.environ.get(name, default))
    except ValueError:
        raise ImproperlyConfigured(f"{name} must be an integer.") from None
    if not minimum <= value <= maximum:
        raise ImproperlyConfigured(f"{name} must be between {minimum} and {maximum}.")
    return value


def daily_limit():
    return _bounded_int("ASSESSMENT_DAILY_LIMIT", 5, 1, 50)


def expiry_minutes():
    return _bounded_int("ASSESSMENT_EXPIRY_MINUTES", 60, 5, 24 * 60)


def generation_timeout_seconds():
    # Leave time for API publication and serialization before the 120-second ingress/worker limit.
    return min(_bounded_int("ASSESSMENT_GENERATION_TIMEOUT_SECONDS", 90, 10, 300), 110)


def max_generation_attempts():
    return _bounded_int("ASSESSMENT_MAX_GENERATION_ATTEMPTS", 3, 1, 5)


def assessment_timezone():
    name = os.environ.get("ASSESSMENT_TIMEZONE", "Asia/Kolkata").strip()
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ImproperlyConfigured("ASSESSMENT_TIMEZONE must be a valid IANA timezone.") from None


# ---------------------------------------------------------------- difficulty

@dataclass(frozen=True)
class DifficultyPlan:
    level: int
    label: str
    description: str
    sequence_number: int
    previous_assessment_id: object


def next_difficulty_level(previous_level):
    """next = min(previous + 1, 10); the first assessment is level 1."""
    if previous_level is None:
        return MIN_DIFFICULTY
    return min(previous_level + 1, MAX_DIFFICULTY)


def plan_next_assessment(student, target_role):
    last = (
        Assessment.objects.filter(student=student, target_role=target_role)
        .order_by("-sequence_number")
        .only("id", "sequence_number", "difficulty_level")
        .first()
    )
    level = next_difficulty_level(last.difficulty_level if last else None)
    label, description = DIFFICULTY_LEVELS[level]
    return DifficultyPlan(
        level=level,
        label=label,
        description=description,
        sequence_number=(last.sequence_number + 1) if last else 1,
        previous_assessment_id=last.id if last else None,
    )


# ---------------------------------------------------------------- daily limit

def day_window(now=None):
    """Return the [start, end) of the current calendar day in the configured timezone."""
    zone = assessment_timezone()
    local_date = (now or timezone.now()).astimezone(zone).date()
    start = datetime.combine(local_date, time.min, tzinfo=zone)
    end = datetime.combine(local_date + timedelta(days=1), time.min, tzinfo=zone)
    return start, end


def daily_usage(student, now=None):
    start, end = day_window(now)
    used = Assessment.objects.filter(student=student, created_at__gte=start, created_at__lt=end).count()
    limit = daily_limit()
    return {
        "daily_limit": limit,
        "tests_used": used,
        "tests_remaining": max(limit - used, 0),
        "reset_at": end.isoformat(),
    }


# ---------------------------------------------------------------- scoring

def growth_points_for(correct_answers):
    """growth_points = correct_answers / 5, so a 10-question assessment awards at most 2.00."""
    if not 0 <= correct_answers <= QUESTION_COUNT:
        raise ValueError("correct_answers out of range")
    return (Decimal(correct_answers) / GROWTH_DIVISOR).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def apply_growth(previous_score, points):
    """Return the new score, capped at 100 and never lower than the previous score."""
    return min(MAX_GROWTH_SCORE, previous_score + max(points, Decimal(0))).quantize(TWO_PLACES)


def score_percentage(correct_answers, total):
    return (Decimal(correct_answers) * 100 / Decimal(total)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
