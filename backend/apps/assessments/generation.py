"""Assessment generation: eligibility, AI call (no locks held), validation, dedup and atomic publication."""
import logging
import uuid
from collections import Counter
from datetime import timedelta
from time import monotonic

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.ai_engine.openrouter import OpenRouterClient, OpenRouterError
from apps.learning_resources.personalization import profile_skill_levels
from apps.onboarding import options as onboarding_options
from apps.onboarding.models import OnboardingProfile

from . import policy
from .constants import (
    DIFFICULTY_ALGORITHM_VERSION,
    MAX_ALLOWED_SKILLS,
    PROMPT_VERSION,
    QUESTION_COUNT,
    SUPPORTING_SKILLS,
)
from .dedup import find_duplicates
from .models import Assessment, AssessmentQuestion, GenerationLease, StudentAnswer
from .prompts import build_messages, response_json_schema
from .validation import InvalidAssessment, validate_assessment

logger = logging.getLogger("maverick.assessments")
User = get_user_model()

HISTORY_SIMILARITY_WINDOW = 300   # recent questions compared lexically
PROMPT_PREVIOUS_QUESTIONS = 40    # recent questions summarized for the model
PROMPT_TEXT_CHARS = 160


class GenerationRejected(Exception):
    def __init__(self, error_code, message, status, **extra):
        self.error_code = error_code
        self.status = status
        self.extra = extra
        super().__init__(message)


def get_ai_client():
    return OpenRouterClient.from_environment()


# ---------------------------------------------------------------- eligibility

def resolve_target_role(profile, requested):
    role = profile.target_job_role
    if requested is None:
        return role
    label = dict(onboarding_options.TARGET_JOB_ROLES).get(role, "")
    if " ".join(str(requested).split()).casefold() not in {role.casefold(), label.casefold()}:
        raise GenerationRejected(
            "TARGET_ROLE_MISMATCH",
            "Assessments are generated for the target role in your profile. Update your profile to change it.",
            400,
        )
    return role


def limit_rejection(usage):
    return GenerationRejected(
        "DAILY_ASSESSMENT_LIMIT_REACHED",
        "You have completed your five assessments for today. Continue tomorrow, "
        "and use your time to strengthen your skills."
        if usage["daily_limit"] == 5 else "You have reached today's assessment limit. Continue tomorrow.",
        429,
        daily_limit=usage["daily_limit"],
        tests_used=usage["tests_used"],
        tests_remaining=0,
        next_available_at=usage["reset_at"],
    )


# ---------------------------------------------------------------- lease

def acquire_lease(student, seconds):
    now = timezone.now()
    token = uuid.uuid4()
    with transaction.atomic():
        User.objects.select_for_update().only("pk").get(pk=student.pk)
        lease = GenerationLease.objects.filter(student=student).first()
        if lease is not None and lease.expires_at > now:
            return None
        GenerationLease.objects.update_or_create(
            student=student, defaults={"token": token, "expires_at": now + timedelta(seconds=seconds)},
        )
    return token


def release_lease(student, token):
    GenerationLease.objects.filter(student=student, token=token).delete()


# ---------------------------------------------------------------- AI context

def allowed_skills(profile):
    """Canonical skill names (same vocabulary as learning-resource search) for question tagging."""
    return list(profile_skill_levels(profile))[:MAX_ALLOWED_SKILLS]


def build_student_context(profile, plan, role, previous_texts):
    """Minimized, untrusted student data. No name, email, college or free-text project descriptions."""
    labels = {
        "role": dict(onboarding_options.TARGET_JOB_ROLES),
        "domain": dict(onboarding_options.CAREER_DOMAINS),
        "qualification": dict(onboarding_options.QUALIFICATIONS),
        "status": dict(onboarding_options.CURRENT_STATUSES),
        "experience": dict(onboarding_options.WORK_EXPERIENCE),
        "objective": dict(onboarding_options.CAREER_OBJECTIVES),
    }
    knowledge = list(profile.knowledge.all()[:100])
    completed = list(
        Assessment.objects.filter(student=profile.user, target_role=role, status=Assessment.Status.COMPLETED)
        .select_related("result").order_by("-submitted_at")[:5]
    )
    wrong = Counter(
        StudentAnswer.objects.filter(assessment__in=completed, is_correct=False)
        .values_list("question__skill", flat=True)
    )
    return {
        "target_role": labels["role"].get(role, role),
        "career_domain": labels["domain"].get(profile.career_domain, profile.career_domain),
        "requested_difficulty": plan.level,
        "difficulty_label": plan.label,
        "education": {
            "qualification": labels["qualification"].get(profile.qualification, ""),
            "specialization": profile.specialization[:150],
            "current_status": labels["status"].get(profile.current_status, ""),
        },
        "experience_level": labels["experience"].get(profile.work_experience, ""),
        "career_objective": labels["objective"].get(profile.career_objective, ""),
        "existing_skills": [
            {"name": entry.name, "category": entry.category, "self_reported_proficiency": entry.proficiency}
            for entry in knowledge if entry.proficiency != "beginner"
        ],
        # Onboarding has no separate "currently learning" field; beginner-level entries are the closest signal.
        "skills_currently_learning": [entry.name for entry in knowledge if entry.proficiency == "beginner"],
        "tools_and_technologies": list(profile.tools_and_technologies[:50]),
        "certifications_self_declared": list(profile.certifications[:50]),
        "previous_assessments": [
            {"difficulty_level": item.difficulty_level, "score_percentage": float(item.result.score_percentage)}
            for item in completed if hasattr(item, "result")
        ],
        "allowed_skills": allowed_skills(profile),
        "supporting_skills": list(SUPPORTING_SKILLS),
        "weak_skills": [skill for skill, _ in wrong.most_common(5)],
        "previous_questions": [text[:PROMPT_TEXT_CHARS] for text in previous_texts[:PROMPT_PREVIOUS_QUESTIONS]],
    }


# ---------------------------------------------------------------- main flow

def generate_assessment(student, requested_role=None):
    profile = (
        OnboardingProfile.objects.filter(user=student, completed=True).prefetch_related("knowledge").first()
    )
    if profile is None:
        raise GenerationRejected("ONBOARDING_REQUIRED", "Complete your onboarding profile first.", 400)
    role = resolve_target_role(profile, requested_role)

    usage = policy.daily_usage(student)
    if usage["tests_used"] >= usage["daily_limit"]:
        raise limit_rejection(usage)

    timeout = policy.generation_timeout_seconds()
    token = acquire_lease(student, timeout + 30)
    if token is None:
        raise GenerationRejected(
            "GENERATION_IN_PROGRESS", "An assessment is already being generated. Please wait.", 409,
        )
    try:
        return _generate_with_lease(student, profile, role, timeout)
    finally:
        release_lease(student, token)


def _generate_with_lease(student, profile, role, timeout):
    plan = policy.plan_next_assessment(student, role)
    history_rows = list(
        AssessmentQuestion.objects.filter(student=student, target_role=role)
        .order_by("-assessment__created_at", "question_number")
        .values_list("fingerprint", "question_text")
    )
    all_fingerprints = [(digest, "") for digest, _ in history_rows]
    recent = history_rows[:HISTORY_SIMILARITY_WINDOW]
    history = recent + all_fingerprints[len(recent):]
    previous_texts = [text for _, text in recent]

    try:
        client = get_ai_client()
    except OpenRouterError:
        logger.error("AI provider is not configured.")
        raise GenerationRejected("AI_UNAVAILABLE", "Assessment generation is temporarily unavailable.", 503) from None

    context = build_student_context(profile, plan, role, previous_texts)
    deadline = monotonic() + timeout
    questions = None
    for attempt in range(1, policy.max_generation_attempts() + 1):
        if monotonic() >= deadline - 2:
            break
        try:
            payload = client.chat_json(
                build_messages(context), json_schema=response_json_schema(context["allowed_skills"]), deadline=deadline,
            )
        except OpenRouterError as error:
            logger.warning("Assessment generation provider failure.", extra={"ai_error": error.code, "attempt": attempt})
            if error.code == "malformed_json" or (error.code == "invalid_response" and monotonic() < deadline - 5):
                continue
            raise GenerationRejected(
                "AI_RATE_LIMITED" if error.code == "rate_limited" else "AI_UNAVAILABLE",
                "Assessment generation is temporarily unavailable. No daily attempt was used. Please try again shortly.",
                503,
            ) from None
        try:
            candidates = validate_assessment(
                payload, requested_difficulty=plan.level, allowed_skills=context["allowed_skills"],
            )
        except InvalidAssessment as error:
            logger.warning("AI assessment failed validation.", extra={"reason": str(error), "attempt": attempt})
            continue
        duplicates = find_duplicates(candidates, history)
        if duplicates:
            logger.info("AI assessment contained repeated questions.", extra={"count": len(duplicates), "attempt": attempt})
            context["previous_questions"] = (
                [candidates[index]["question_text"][:PROMPT_TEXT_CHARS] for index in sorted(duplicates)]
                + context["previous_questions"]
            )[:PROMPT_PREVIOUS_QUESTIONS + QUESTION_COUNT]
            continue
        questions = candidates
        break

    if questions is None:
        raise GenerationRejected(
            "AI_GENERATION_FAILED",
            "We could not generate a valid assessment right now. No daily attempt was used. Please try again.",
            503,
        )
    return publish(student, profile, role, plan, questions, client.model)


def publish(student, profile, role, plan, questions, model_name):
    now = timezone.now()
    try:
        with transaction.atomic():
            # Serializes publication per student: the daily count and role sequence cannot race.
            User.objects.select_for_update().only("pk").get(pk=student.pk)
            usage = policy.daily_usage(student, now)
            if usage["tests_used"] >= usage["daily_limit"]:
                raise limit_rejection(usage)
            current = policy.plan_next_assessment(student, role)
            if current.sequence_number != plan.sequence_number:
                raise GenerationRejected("GENERATION_CONFLICT", "Please retry generating your assessment.", 409)
            assessment = Assessment.objects.create(
                student=student,
                target_role=role,
                career_domain=profile.career_domain,
                sequence_number=plan.sequence_number,
                previous_assessment_id=plan.previous_assessment_id,
                difficulty_level=plan.level,
                difficulty_label=plan.label,
                difficulty_algorithm_version=DIFFICULTY_ALGORITHM_VERSION,
                ai_model=model_name,
                prompt_version=PROMPT_VERSION,
                total_questions=QUESTION_COUNT,
                started_at=now,
                expires_at=now + timedelta(minutes=policy.expiry_minutes()),
            )
            AssessmentQuestion.objects.bulk_create([
                AssessmentQuestion(
                    assessment=assessment, student=student, target_role=role,
                    question_number=question["question_number"], skill=question["skill"],
                    question_type=question["question_type"], difficulty_level=question["difficulty_level"],
                    question_text=question["question_text"], options=question["options"],
                    correct_answer=question["correct_answer"], explanation=question["explanation"],
                    fingerprint=question["fingerprint"],
                )
                for question in questions
            ])
    except IntegrityError:
        logger.warning("Assessment publication hit an integrity constraint.")
        raise GenerationRejected("GENERATION_CONFLICT", "Please retry generating your assessment.", 409) from None
    return assessment
