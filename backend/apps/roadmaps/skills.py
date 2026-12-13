"""Demonstrated skill proficiency and skill gaps for a student's roadmap skills.

Proficiency (%) = correct answers / answered questions x 100 for one canonical skill, over that
skill's most recent EVIDENCE_WINDOW answers in submitted assessments for the role. Each answer
counts for its own skill only, so one exam is never credited to every skill it touched.
Self-reported onboarding levels are never used. With fewer than MIN_EVIDENCE answers the skill
has no percentage. Gap = max(0, target - proficiency). This is separate from checkpoint
participation and career growth.
"""
import os
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ImproperlyConfigured

from apps.assessments.models import Assessment, StudentAnswer

EVIDENCE_WINDOW = 50
MIN_EVIDENCE = 3
MAX_ROWS = 5000
TWO_PLACES = Decimal("0.01")


def target_percentage():
    try:
        value = int(os.environ.get("ROADMAP_SKILL_TARGET_PERCENT", 80))
    except ValueError:
        raise ImproperlyConfigured("ROADMAP_SKILL_TARGET_PERCENT must be an integer.") from None
    if not 1 <= value <= 100:
        raise ImproperlyConfigured("ROADMAP_SKILL_TARGET_PERCENT must be between 1 and 100.")
    return Decimal(value).quantize(TWO_PLACES)


def roadmap_skills(checkpoints):
    """Ordered unique canonical skills of a roadmap, with the checkpoint orders that use each."""
    skills = {}
    for checkpoint in checkpoints:
        for skill in checkpoint.related_skill_keys:
            skills.setdefault(skill, []).append(checkpoint.order)
    return skills


def _confidence(answered):
    if answered < MIN_EVIDENCE:
        return None
    return "low" if answered < 10 else "medium" if answered < 30 else "high"


def _action(skill, status, gap):
    if status == "not_assessed":
        return f"Take assessments in a checkpoint that covers {skill} to measure it."
    if status == "insufficient_evidence":
        return f"Answer a few more {skill} questions for a reliable measurement."
    if gap > 0:
        return f"Practise {skill} with the learning resources, then reassess."
    return f"Target reached for {skill}. Keep practising to maintain it."


def skill_gaps(student, role_key, checkpoints):
    skills = roadmap_skills(checkpoints)
    rows = (
        StudentAnswer.objects.filter(
            assessment__student=student, assessment__target_role=role_key,
            assessment__status=Assessment.Status.COMPLETED, question__skill__in=list(skills),
        )
        .order_by("-submitted_at", "-pk")
        .values_list("question__skill", "is_correct", "submitted_at", "question__difficulty_level")[:MAX_ROWS]
    )
    evidence = defaultdict(list)
    for skill, correct, submitted_at, difficulty in rows:
        if len(evidence[skill]) < EVIDENCE_WINDOW:
            evidence[skill].append((correct, submitted_at, difficulty))

    target = target_percentage()
    result = []
    for skill, orders in skills.items():
        answers = evidence.get(skill, [])
        answered = len(answers)
        correct = sum(1 for is_correct, _, _ in answers if is_correct)
        if answered == 0:
            status, proficiency, gap = "not_assessed", None, None
        elif answered < MIN_EVIDENCE:
            status, proficiency, gap = "insufficient_evidence", None, None
        else:
            status = "assessed"
            proficiency = (Decimal(correct) * 100 / Decimal(answered)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            gap = max(Decimal("0.00"), target - proficiency)
        result.append({
            "skill": skill,
            "evidence_status": status,
            "current_proficiency": proficiency,
            "target_proficiency": target,
            "remaining_gap": gap,
            "questions_answered": answered,
            "correct_answers": correct,
            "confidence": _confidence(answered),
            "average_difficulty": (
                (Decimal(sum(d for _, _, d in answers)) / answered).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
                if answers else None
            ),
            "last_assessed_at": answers[0][1] if answers else None,
            "checkpoint_orders": orders,
            "recommended_action": _action(skill, status, gap or 0),
        })
    return result
