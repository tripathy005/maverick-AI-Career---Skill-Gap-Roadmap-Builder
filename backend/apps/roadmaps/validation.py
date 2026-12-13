"""Strict validation of AI-generated roadmaps. A roadmap is stored only when every field passes."""
import re
from unicodedata import category

from apps.assessments.validation import InvalidAssessment, canonical_skill

from .constants import (
    MAX_CHECKPOINT_DAYS,
    MAX_CHECKPOINTS,
    MAX_DESCRIPTION_LENGTH,
    MAX_ITEM_LENGTH,
    MAX_LIST_ITEMS,
    MAX_SCOPE_LENGTH,
    MAX_SKILLS_PER_CHECKPOINT,
    MAX_TITLE_LENGTH,
    MAX_TOPIC_LENGTH,
    MAX_TOPICS,
    MAX_TOTAL_DAYS,
    MIN_CHECKPOINT_DAYS,
    MIN_CHECKPOINTS,
    MIN_OBJECTIVES,
    MIN_TOPICS,
)
from .prompts import CHECKPOINT_FIELDS

URL_PATTERN = re.compile(r"https?://|www\.", re.IGNORECASE)


class InvalidRoadmap(Exception):
    """The AI roadmap failed validation. The message is safe to log."""


def _text(value, name, max_length, *, single_line=False):
    if not isinstance(value, str):
        raise InvalidRoadmap(f"{name} must be a string.")
    if any(category(char) in {"Cc", "Cs", "Co", "Cn"} and char not in "\n\t" for char in value):
        raise InvalidRoadmap(f"{name} contains control characters.")
    cleaned = " ".join(value.split()) if single_line else value.strip()
    if not cleaned:
        raise InvalidRoadmap(f"{name} is empty.")
    if len(cleaned) > max_length:
        raise InvalidRoadmap(f"{name} is too long.")
    if URL_PATTERN.search(cleaned):
        raise InvalidRoadmap(f"{name} must not contain URLs.")
    return cleaned


def _integer(value, name, minimum, maximum):
    if not isinstance(value, int) or isinstance(value, bool) or not minimum <= value <= maximum:
        raise InvalidRoadmap(f"{name} must be an integer from {minimum} to {maximum}.")
    return value


def _text_list(value, name, minimum, maximum, max_length, *, single_line=False):
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        raise InvalidRoadmap(f"{name} must list {minimum} to {maximum} items.")
    items = [_text(item, name, max_length, single_line=single_line) for item in value]
    if len({item.casefold() for item in items}) != len(items):
        raise InvalidRoadmap(f"{name} contains duplicates.")
    return items


def _skills(value, allowed_skills):
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_SKILLS_PER_CHECKPOINT:
        raise InvalidRoadmap(f"skill_keys must list 1 to {MAX_SKILLS_PER_CHECKPOINT} skills.")
    skills = []
    for raw in value:
        try:
            skill = canonical_skill(_text(raw, "skill", 80, single_line=True), allowed_skills)
        except InvalidAssessment:
            raise InvalidRoadmap("A checkpoint skill is not in the allowed vocabulary.") from None
        if skill not in skills:
            skills.append(skill)
    return skills


def validate_roadmap(payload, *, allowed_skills):
    """Return {"description", "total_duration_days", "checkpoints": [...]} or raise InvalidRoadmap."""
    if not isinstance(payload, dict) or set(payload) != {"role_description", "checkpoints"}:
        raise InvalidRoadmap("Unexpected top-level keys.")
    description = _text(payload["role_description"], "role_description", MAX_DESCRIPTION_LENGTH)
    raw = payload["checkpoints"]
    if not isinstance(raw, list) or not MIN_CHECKPOINTS <= len(raw) <= MAX_CHECKPOINTS:
        raise InvalidRoadmap(f"A roadmap needs {MIN_CHECKPOINTS} to {MAX_CHECKPOINTS} checkpoints.")

    checkpoints, titles, all_topics = [], set(), set()
    for item in raw:
        if not isinstance(item, dict) or set(item) != set(CHECKPOINT_FIELDS):
            raise InvalidRoadmap("A checkpoint has missing or unexpected fields.")
        checkpoints.append(item)
    checkpoints.sort(key=lambda item: item["checkpoint_number"] if isinstance(item["checkpoint_number"], int) else 0)

    cleaned = []
    for expected, item in enumerate(checkpoints, start=1):
        number = _integer(item["checkpoint_number"], "checkpoint_number", 1, MAX_CHECKPOINTS)
        if number != expected:
            raise InvalidRoadmap("Checkpoints must be numbered from 1 without gaps or repeats.")
        title = _text(item["title"], "title", MAX_TITLE_LENGTH, single_line=True)
        if title.casefold() in titles:
            raise InvalidRoadmap("Checkpoint titles must be unique.")
        titles.add(title.casefold())
        topics = _text_list(item["topics"], "topics", MIN_TOPICS, MAX_TOPICS, MAX_TOPIC_LENGTH, single_line=True)
        for topic in topics:
            if topic.casefold() in all_topics:
                raise InvalidRoadmap("A topic appears in more than one checkpoint.")
            all_topics.add(topic.casefold())
        prerequisites = item["prerequisites"]
        if not isinstance(prerequisites, list) or len(prerequisites) > MAX_CHECKPOINTS:
            raise InvalidRoadmap("prerequisites must be a list.")
        prerequisites = sorted({_integer(value, "prerequisite", 1, MAX_CHECKPOINTS) for value in prerequisites})
        if any(value >= number for value in prerequisites):
            raise InvalidRoadmap("Prerequisites must reference earlier checkpoints.")
        cleaned.append({
            "order": number,
            "title": title,
            "description": _text(item["description"], "description", MAX_DESCRIPTION_LENGTH),
            "duration_days": _integer(item["duration_days"], "duration_days", MIN_CHECKPOINT_DAYS, MAX_CHECKPOINT_DAYS),
            "topics": topics,
            "learning_objectives": _text_list(
                item["learning_objectives"], "learning_objectives", MIN_OBJECTIVES, MAX_LIST_ITEMS, MAX_ITEM_LENGTH,
            ),
            "related_skill_keys": _skills(item["skill_keys"], allowed_skills),
            "prerequisites": prerequisites,
            "suggested_activities": _text_list(
                item["suggested_activities"], "suggested_activities", 1, MAX_LIST_ITEMS, MAX_ITEM_LENGTH,
            ),
            "assessment_scope": _text(item["assessment_scope"], "assessment_scope", MAX_SCOPE_LENGTH),
            "expected_outcomes": _text_list(
                item["expected_outcomes"], "expected_outcomes", 1, MAX_LIST_ITEMS, MAX_ITEM_LENGTH,
            ),
        })

    total = sum(checkpoint["duration_days"] for checkpoint in cleaned)
    if total > MAX_TOTAL_DAYS:
        raise InvalidRoadmap(f"The total duration must not exceed {MAX_TOTAL_DAYS} days.")
    return {"description": description, "total_duration_days": total, "checkpoints": cleaned}
