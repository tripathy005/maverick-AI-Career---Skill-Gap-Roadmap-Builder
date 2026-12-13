"""Assessment generation: eligibility, AI call (no locks held), validation, dedup and atomic publication.

Every assessment is scoped to the student's active roadmap checkpoint. The AI receives only the
immediately preceding submitted exam for that checkpoint as question history, and new questions
are checked for repeats against the preceding exam only (not the student's whole history).
"""
import logging
import uuid
from contextvars import ContextVar
from datetime import timedelta
from time import monotonic

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.ai_engine.openrouter import OpenRouterClient, OpenRouterError
from apps.onboarding import options as onboarding_options
from apps.onboarding.models import OnboardingProfile
from apps.roadmaps import services as roadmap_services
from apps.roadmaps.models import CheckpointProgress, RoadmapEnrollment

from . import policy
from .constants import DIFFICULTY_ALGORITHM_VERSION, PROMPT_VERSION, QUESTION_COUNT
from .dedup import find_duplicates
from .models import Assessment, AssessmentQuestion, GenerationLease
from .prompts import build_messages, response_json_schema
from .validation import InvalidAssessment, validate_assessment

logger = logging.getLogger("maverick.assessments")
request_id = ContextVar("assessment_request_id", default=None)
User = get_user_model()

PROMPT_TEXT_CHARS = 300
PROMPT_ANSWER_CHARS = 200
PROMPT_AVOID_QUESTIONS = 30


def log_timing(phase, started):
    logger.info("Assessment generation timing.", extra={
        "assessment_phase": phase, "elapsed_ms": round((monotonic() - started) * 1000),
        "request_id": request_id.get(),
    })


class GenerationRejected(Exception):
    def __init__(self, error_code, message, status, **extra):
        self.error_code = error_code
        self.status = status
        self.extra = extra
        super().__init__(message)


def get_ai_client():
    return OpenRouterClient.from_environment()


def unavailable(error):
    logger.warning("Assessment provider failed.", extra={"ai_error": error.code, "request_id": request_id.get()})
    public_code = {
        "rate_limited": "AI_RATE_LIMITED",
        "timeout": "AI_TIMEOUT",
        "output_truncated": "AI_OUTPUT_TRUNCATED",
    }.get(error.code, "AI_UNAVAILABLE")
    return GenerationRejected(
        public_code, "Assessment generation is temporarily unavailable. No daily attempt was used.", 503,
        generation_failed=True,
    )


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
    token = uuid.uuid4()
    with transaction.atomic():
        User.objects.select_for_update().only("pk").get(pk=student.pk)
        now = timezone.now()
        if Assessment.objects.filter(
            student=student, status=Assessment.Status.IN_PROGRESS, expires_at__gt=now,
        ).exists():
            raise GenerationRejected("GENERATION_CONFLICT", "Resume your active assessment.", 409)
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

def last_submitted_exam(student, role, checkpoint):
    """The student's most recent submitted exam for this checkpoint, the only exam sent to the AI."""
    return (
        Assessment.objects.filter(
            student=student, target_role=role, checkpoint=checkpoint, status=Assessment.Status.COMPLETED,
        )
        .select_related("result").prefetch_related("questions", "answers")
        .order_by("-submitted_at").first()
    )


def _previous_exam_context(exam):
    if exam is None:
        return None
    answers = {answer.question_id: answer for answer in exam.answers.all()}
    questions = []
    for question in exam.questions.all():
        answer = answers.get(question.id)
        questions.append({
            "question_text": question.question_text[:PROMPT_TEXT_CHARS],
            "topic": question.topic,
            "skill": question.skill,
            "correct_answer_text": question.options.get(question.correct_answer, "")[:PROMPT_ANSWER_CHARS],
            "student_answer_text": (
                question.options.get(answer.selected_option, "")[:PROMPT_ANSWER_CHARS] if answer else None
            ),
            "is_correct": bool(answer and answer.is_correct),
        })
    result = getattr(exam, "result", None)
    return {
        "difficulty_level": exam.difficulty_level,
        "score_percentage": float(result.score_percentage) if result else None,
        "questions": questions,
    }


def build_student_context(profile, plan, role, checkpoint, previous_exam, avoid_texts):
    """Minimized, untrusted context. No name, email, college, self-reported skills or older exam history."""
    labels = {
        "role": dict(onboarding_options.TARGET_JOB_ROLES),
        "domain": dict(onboarding_options.CAREER_DOMAINS),
        "experience": dict(onboarding_options.WORK_EXPERIENCE),
    }
    return {
        "target_role": labels["role"].get(role, role),
        "career_domain": labels["domain"].get(profile.career_domain, profile.career_domain),
        "experience_level": labels["experience"].get(profile.work_experience, ""),
        "requested_difficulty": plan.level,
        "difficulty_label": plan.label,
        "active_checkpoint": {
            "title": checkpoint.title,
            "description": checkpoint.description,
            "learning_objectives": list(checkpoint.learning_objectives),
            "assessment_scope": checkpoint.assessment_scope,
        },
        "allowed_topics": list(checkpoint.topics),
        "allowed_skills": list(checkpoint.related_skill_keys),
        "previous_exam": _previous_exam_context(previous_exam),
        "avoid_questions": [text[:PROMPT_TEXT_CHARS] for text in avoid_texts[:PROMPT_AVOID_QUESTIONS]],
    }


# ---------------------------------------------------------------- main flow

def generate_assessment(student, requested_role=None):
    started = monotonic()
    profile = (
        OnboardingProfile.objects.filter(user=student, completed=True).first()
    )
    if profile is None:
        raise GenerationRejected("ONBOARDING_REQUIRED", "Complete your onboarding profile first.", 400)
    role = resolve_target_role(profile, requested_role)
    try:
        _, progress = roadmap_services.active_checkpoint(student, role)
    except roadmap_services.RoadmapRejected as rejection:
        raise GenerationRejected(rejection.error_code, str(rejection), rejection.status) from None

    timeout = policy.generation_timeout_seconds()
    token = acquire_lease(student, timeout + 30)
    if token is None:
        raise GenerationRejected(
            "GENERATION_IN_PROGRESS", "An assessment is already being generated. Please wait.", 409,
        )
    try:
        usage = policy.daily_usage(student)
        if usage["tests_used"] >= usage["daily_limit"]:
            raise limit_rejection(usage)
        log_timing("eligibility", started)
        return _generate_with_lease(student, profile, role, progress.checkpoint, timeout, token)
    finally:
        release_lease(student, token)
        log_timing("total", started)


def _generate_with_lease(student, profile, role, checkpoint, timeout, token):
    started = monotonic()
    plan = policy.plan_next_assessment(student, role)
    previous_exam = last_submitted_exam(student, role, checkpoint)
    # "The last exam": the immediately preceding generated exam (even if never submitted, the student
    # saw it) and the last submitted exam for this checkpoint. Older exams are not loaded.
    recent_ids = {plan.previous_assessment_id, previous_exam.id if previous_exam else None} - {None}
    history = list(
        AssessmentQuestion.objects.filter(assessment_id__in=recent_ids)
        .order_by("assessment_id", "question_number").values_list("fingerprint", "question_text")
    )

    try:
        client = get_ai_client()
    except OpenRouterError as error:
        raise unavailable(error) from None

    submitted_texts = {q.question_text for q in previous_exam.questions.all()} if previous_exam else set()
    context = build_student_context(
        profile, plan, role, checkpoint, previous_exam,
        [text for _, text in history if text not in submitted_texts],
    )
    schema = response_json_schema(context["allowed_skills"], context["allowed_topics"], difficulty=plan.level)
    # These Muse Ember endpoints support explicit effort. Reserve more of the
    # existing output budget for the ten questions and their explanations.
    reasoning_effort = "low" if client.model in {"meta/muse-ember-1.1", "meta/muse-ember-1.1:free"} else None
    log_timing("context", started)
    deadline = started + timeout
    questions = None
    for attempt in range(1, policy.max_generation_attempts() + 1):
        if monotonic() >= deadline - 2:
            break
        started = monotonic()
        messages = build_messages(context)
        log_timing("prompt", started)
        started = monotonic()
        try:
            payload = client.chat_json(
                messages, json_schema=schema, deadline=deadline, max_retries=1 if attempt == 1 else 0,
                reasoning_effort=reasoning_effort,
            )
        except OpenRouterError as error:
            if error.code == "malformed_json" or (error.code == "invalid_response" and monotonic() < deadline - 5):
                logger.warning("Invalid provider output.", extra={
                    "ai_error": error.code, "attempt": attempt, "request_id": request_id.get(),
                })
                continue
            raise unavailable(error) from None
        finally:
            log_timing("provider", started)
        started = monotonic()
        try:
            candidates = validate_assessment(
                payload, requested_difficulty=plan.level, allowed_skills=context["allowed_skills"],
                allowed_topics=context["allowed_topics"],
            )
        except InvalidAssessment as error:
            # Validator messages consist of fixed rules, never provider-written text.
            context["output_correction"] = str(error)
            logger.warning("AI assessment failed validation.", extra={
                "ai_error": "validation", "attempt": attempt, "request_id": request_id.get(),
            })
            continue
        finally:
            log_timing("validation", started)
        started = monotonic()
        duplicates = find_duplicates(candidates, history)
        log_timing("dedup", started)
        if duplicates:
            logger.info("AI assessment contained repeated questions.", extra={
                "ai_error": "duplicate_questions", "attempt": attempt, "request_id": request_id.get(),
            })
            context["avoid_questions"] = (
                [candidates[index]["question_text"][:PROMPT_TEXT_CHARS] for index in sorted(duplicates)]
                + context["avoid_questions"]
            )[:PROMPT_AVOID_QUESTIONS]
            continue
        questions = candidates
        break

    if questions is None:
        raise GenerationRejected(
            "AI_GENERATION_FAILED",
            "We could not generate a valid assessment right now. No daily attempt was used. Please try again.",
            503,
            generation_failed=True,
        )
    started = monotonic()
    try:
        return publish(student, profile, role, plan, checkpoint, questions, client.model, token)
    finally:
        log_timing("publication", started)


def publish(student, profile, role, plan, checkpoint, questions, model_name, token):
    try:
        with transaction.atomic():
            # Serializes publication per student: the daily count and role sequence cannot race.
            User.objects.select_for_update().only("pk").get(pk=student.pk)
            now = timezone.now()
            if not GenerationLease.objects.filter(student=student, token=token, expires_at__gt=now).exists():
                raise GenerationRejected("GENERATION_CONFLICT", "Please check assessment availability.", 409)
            usage = policy.daily_usage(student, now)
            if usage["tests_used"] >= usage["daily_limit"]:
                raise limit_rejection(usage)
            current = policy.plan_next_assessment(student, role)
            if current.sequence_number != plan.sequence_number:
                raise GenerationRejected("GENERATION_CONFLICT", "Please retry generating your assessment.", 409)
            # The checkpoint may have completed (via a submission) while the AI call ran.
            still_active = CheckpointProgress.objects.filter(
                enrollment__student=student, enrollment__role_key=role,
                enrollment__status=RoadmapEnrollment.Status.ACTIVE,
                checkpoint=checkpoint, status=CheckpointProgress.Status.ACTIVE,
            ).exists()
            if not still_active:
                raise GenerationRejected("GENERATION_CONFLICT", "Please retry generating your assessment.", 409)
            assessment = Assessment.objects.create(
                student=student,
                target_role=role,
                career_domain=profile.career_domain,
                checkpoint=checkpoint,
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
                    question_number=question["question_number"], skill=question["skill"], topic=question["topic"],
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
