"""Deterministic (no AI) skill stages computed from submitted assessment answers.

Difficulty tiers: levels 1-3 beginner, 4-6 intermediate, 7-10 advanced.
- A tier is mastered when at least MIN_EVIDENCE answers at that tier are >= MASTERY_ACCURACY correct.
- The stage level is the tier after the highest mastered one (advanced stays advanced).
- Without a mastered tier, the stage is the lowest tier with enough evidence (still learning it).
- A skill is weak when its overall accuracy is below WEAK_ACCURACY.
Skills with fewer than MIN_EVIDENCE answers keep their self-reported level (no stage row).
"""
from collections import defaultdict

from django.db import transaction
from django.utils import timezone

from apps.learning_resources.personalization import TECHNICAL_TERMS
from apps.learning_resources.provider import query_key

from .models import Assessment, SkillStage, StudentAnswer

TIERS = ("beginner", "intermediate", "advanced")
NEXT_TIER = {"beginner": "intermediate", "intermediate": "advanced", "advanced": "advanced"}
MIN_EVIDENCE = 3
MASTERY_ACCURACY = 0.7
WEAK_ACCURACY = 0.5
RECENT_ASSESSMENTS = 10


def tier_for(difficulty_level):
    if difficulty_level <= 3:
        return "beginner"
    return "intermediate" if difficulty_level <= 6 else "advanced"


def stage_from_answers(answers):
    """`answers` is a list of (difficulty_level, is_correct). Returns a dict or None (not enough evidence)."""
    if len(answers) < MIN_EVIDENCE:
        return None
    by_tier = defaultdict(lambda: [0, 0])
    for difficulty, correct in answers:
        counts = by_tier[tier_for(difficulty)]
        counts[0] += 1
        counts[1] += bool(correct)
    mastered = ""
    for tier in TIERS:
        answered, correct = by_tier.get(tier, (0, 0))
        if answered >= MIN_EVIDENCE and correct / answered >= MASTERY_ACCURACY:
            mastered = tier
    if mastered:
        level = NEXT_TIER[mastered]
    else:
        level = next(
            (tier for tier in TIERS if by_tier.get(tier, (0, 0))[0] >= MIN_EVIDENCE),
            tier_for(min(difficulty for difficulty, _ in answers)),
        )
    total_correct = sum(bool(correct) for _, correct in answers)
    return {
        "level": level,
        "mastered_level": mastered,
        "weak": total_correct / len(answers) < WEAK_ACCURACY,
        "questions_answered": len(answers),
        "correct_answers": total_correct,
    }


def compute_stages(profile):
    """{canonical skill term: stage dict} for the profile's current target role."""
    recent = list(
        Assessment.objects.filter(
            student_id=profile.user_id, target_role=profile.target_job_role, status=Assessment.Status.COMPLETED,
        ).order_by("-submitted_at").values_list("pk", flat=True)[:RECENT_ASSESSMENTS]
    )
    grouped = defaultdict(list)
    rows = StudentAnswer.objects.filter(assessment_id__in=recent).values_list(
        "question__skill", "question__difficulty_level", "is_correct",
    )
    for skill, difficulty, correct in rows:
        term = TECHNICAL_TERMS.get(query_key(skill))
        if term:  # supporting or soft-skill questions do not map to searchable skills
            grouped[term].append((difficulty, correct))
    stages = {}
    for term, answers in grouped.items():
        stage = stage_from_answers(answers)
        if stage:
            stages[term] = stage
    return stages


def refresh_skill_stages(profiles):
    """Recompute and replace stored stages for the given onboarding profiles. Returns rows written."""
    now = timezone.now()
    written = 0
    for profile in profiles:
        stages = compute_stages(profile)
        with transaction.atomic():
            SkillStage.objects.filter(student_id=profile.user_id).delete()
            SkillStage.objects.bulk_create([
                SkillStage(
                    student_id=profile.user_id, target_role=profile.target_job_role, skill=term,
                    computed_at=now, **stage,
                )
                for term, stage in stages.items()
            ])
        written += len(stages)
    return written
