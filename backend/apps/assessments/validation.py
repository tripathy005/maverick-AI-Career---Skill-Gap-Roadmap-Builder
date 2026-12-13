"""Strict server-side validation of AI-generated assessments. Nothing is saved unless this passes."""
import re
from unicodedata import category, normalize as unicode_normalize

from .constants import (
    ASSESSMENT_TYPE,
    MAX_EXPLANATION_LENGTH,
    MAX_OPTION_LENGTH,
    MAX_QUESTION_LENGTH,
    MAX_SKILL_LENGTH,
    MAX_TOPIC_LENGTH,
    OPTION_KEYS,
    QUESTION_COUNT,
    QUESTION_TYPES,
    SUPPORTING_SKILLS,
)
from .dedup import fingerprint

VALID_TYPES = {value for value, _ in QUESTION_TYPES}


class InvalidAssessment(Exception):
    """The AI output failed validation. The message is safe to log (it contains no answer keys)."""


def _text(value, name, max_length):
    if not isinstance(value, str):
        raise InvalidAssessment(f"{name} must be a string.")
    if any(category(char) in {"Cc", "Cs", "Co", "Cn"} and char not in "\n\t" for char in value):
        raise InvalidAssessment(f"{name} contains control characters.")
    cleaned = value.strip()
    if not cleaned:
        raise InvalidAssessment(f"{name} is empty.")
    if len(cleaned) > max_length:
        raise InvalidAssessment(f"{name} is too long.")
    return cleaned


def _integer(value, name):
    # bool is a subclass of int; reject it explicitly.
    if not isinstance(value, int) or isinstance(value, bool):
        raise InvalidAssessment(f"{name} must be an integer.")
    return value


def option_key(text):
    """Comparison key for answer options: only Unicode form and whitespace are normalized.

    Punctuation and case are kept because in code they change the answer:
    `5` vs `'5'`, `[1, 2]` vs `(1, 2)`, `True` vs `true`, `x = 5` vs `x == 5`.
    """
    return " ".join(unicode_normalize("NFKC", text).split())


def canonical_skill(raw, allowed_skills, supporting_skills=SUPPORTING_SKILLS):
    """Map a model-supplied skill onto the backend's skill vocabulary.

    Exact (case-insensitive) matches win. Otherwise the longest allowed skill that appears as a
    whole term inside the text is used, so "Python Fundamentals" becomes "Python".
    """
    key = " ".join(raw.split()).casefold()
    lookup = {skill.casefold(): skill for skill in (*allowed_skills, *supporting_skills)}
    if key in lookup:
        return lookup[key]
    matches = [
        skill for skill in allowed_skills
        if re.search(rf"(?<![\w+#]){re.escape(skill.casefold())}(?![\w+#])", key)
    ]
    if not matches:
        raise InvalidAssessment("A question skill is not one of the allowed skills.")
    return max(matches, key=len)


def canonical_topic(raw, allowed_topics):
    """Return the approved checkpoint topic matching `raw` (case and spacing ignored), or raise."""
    key = " ".join(raw.split()).casefold()
    for topic in allowed_topics:
        if " ".join(topic.split()).casefold() == key:
            return topic
    raise InvalidAssessment("A question topic is outside the active checkpoint.")


def validate_assessment(payload, *, requested_difficulty, allowed_skills=None, allowed_topics=None):
    """Return a list of 10 clean question dicts ordered by question_number, or raise InvalidAssessment.

    When `allowed_skills` is given, every question's skill is mapped onto that vocabulary.
    When `allowed_topics` is given (checkpoint scope), skills must come from `allowed_skills`
    only, with no supporting skills, and every topic must be one of the approved topics.
    """
    scoped = allowed_topics is not None
    if not isinstance(payload, dict) or set(payload) != {"assessment_metadata", "questions"}:
        raise InvalidAssessment("Unexpected top-level keys.")
    metadata = payload["assessment_metadata"]
    if not isinstance(metadata, dict):
        raise InvalidAssessment("assessment_metadata must be an object.")
    if _integer(metadata.get("difficulty_level"), "metadata difficulty") != requested_difficulty:
        raise InvalidAssessment("Metadata difficulty does not match the requested level.")
    if _integer(metadata.get("question_count"), "question_count") != QUESTION_COUNT:
        raise InvalidAssessment("question_count must be 10.")
    if metadata.get("assessment_type") != ASSESSMENT_TYPE:
        raise InvalidAssessment("Unexpected assessment_type.")

    questions = payload["questions"]
    if not isinstance(questions, list) or len(questions) != QUESTION_COUNT:
        raise InvalidAssessment("Exactly 10 questions are required.")

    cleaned, numbers, fingerprints = [], set(), set()
    expected_keys = {
        "question_number", "skill", "topic", "difficulty_level", "question_type", "question_text", "options",
        "correct_answer", "explanation",
    }
    for item in questions:
        if not isinstance(item, dict) or set(item) != expected_keys:
            raise InvalidAssessment("A question has missing or unexpected fields.")
        number = _integer(item["question_number"], "question_number")
        if not 1 <= number <= QUESTION_COUNT or number in numbers:
            raise InvalidAssessment("Question numbers must be unique values from 1 to 10.")
        numbers.add(number)
        if _integer(item["difficulty_level"], "question difficulty") != requested_difficulty:
            raise InvalidAssessment("Question difficulty does not match the requested level.")
        if not isinstance(item["question_type"], str) or item["question_type"] not in VALID_TYPES:
            raise InvalidAssessment("Unknown question_type.")

        options = item["options"]
        if not isinstance(options, dict) or set(options) != set(OPTION_KEYS):
            raise InvalidAssessment("Each question needs exactly options A, B, C and D.")
        clean_options = {key: _text(options[key], "option", MAX_OPTION_LENGTH) for key in OPTION_KEYS}
        if len({option_key(text) for text in clean_options.values()}) != len(OPTION_KEYS):
            raise InvalidAssessment("Options within a question must be distinct.")
        if item["correct_answer"] not in OPTION_KEYS:
            raise InvalidAssessment("correct_answer must be A, B, C or D.")

        question_text = _text(item["question_text"], "question_text", MAX_QUESTION_LENGTH)
        digest = fingerprint(question_text)
        if digest in fingerprints:
            raise InvalidAssessment("Duplicate question within the assessment.")
        fingerprints.add(digest)
        skill = " ".join(_text(item["skill"], "skill", MAX_SKILL_LENGTH).split())
        if allowed_skills:
            skill = canonical_skill(skill, allowed_skills, () if scoped else SUPPORTING_SKILLS)
        topic = " ".join(_text(item["topic"], "topic", MAX_TOPIC_LENGTH).split())
        if scoped:
            topic = canonical_topic(topic, allowed_topics)
        cleaned.append({
            "question_number": number,
            "skill": skill,
            "topic": topic,
            "difficulty_level": requested_difficulty,
            "question_type": item["question_type"],
            "question_text": question_text,
            "options": clean_options,
            "correct_answer": item["correct_answer"],
            "explanation": _text(item["explanation"], "explanation", MAX_EXPLANATION_LENGTH),
            "fingerprint": digest,
        })
    return sorted(cleaned, key=lambda question: question["question_number"])
