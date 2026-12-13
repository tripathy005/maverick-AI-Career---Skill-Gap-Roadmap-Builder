"""Backend-only answer evaluation and career growth updates (single transaction, awarded once)."""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from apps.roadmaps.progress import advance_after_submission

from . import policy
from .models import Assessment, AssessmentResult, CareerGrowth, GrowthHistory, StudentAnswer

User = get_user_model()


class SubmissionRejected(Exception):
    def __init__(self, error_code, message, status, errors=None):
        self.error_code = error_code
        self.status = status
        self.errors = errors
        super().__init__(message)


def expire_if_needed(assessment, now=None):
    """Lazily mark an overdue in-progress assessment as expired. Returns True if it is expired."""
    now = now or timezone.now()
    if assessment.status == Assessment.Status.IN_PROGRESS and now >= assessment.expires_at:
        Assessment.objects.filter(pk=assessment.pk, status=Assessment.Status.IN_PROGRESS).update(
            status=Assessment.Status.EXPIRED,
        )
        assessment.status = Assessment.Status.EXPIRED
    return assessment.status == Assessment.Status.EXPIRED


def submit_assessment(student, assessment_id, answers):
    """`answers` is a validated list of {"question_id": UUID, "selected_answer": "A".."D"}.

    Returns the Assessment (completed). Raises SubmissionRejected for every refusal.
    """
    now = timezone.now()
    with transaction.atomic():
        # Lock order (user row, then assessment) matches generation and prevents concurrent growth races.
        User.objects.select_for_update().only("pk").get(pk=student.pk)
        assessment = Assessment.objects.select_for_update().filter(pk=assessment_id, student=student).first()
        if assessment is None:
            raise SubmissionRejected("NOT_FOUND", "Assessment not found.", 404)
        if assessment.status == Assessment.Status.COMPLETED:
            raise SubmissionRejected("ALREADY_SUBMITTED", "This assessment has already been submitted.", 409)
        expired = assessment.status == Assessment.Status.EXPIRED or now >= assessment.expires_at
        if expired:
            if assessment.status != Assessment.Status.EXPIRED:
                assessment.status = Assessment.Status.EXPIRED
                assessment.save(update_fields=["status"])
        else:
            questions = {question.id: question for question in assessment.questions.all()}
            errors = _answer_errors(answers, questions, assessment.total_questions)
            if errors:
                raise SubmissionRejected("INVALID_ANSWERS", "Validation failed.", 400, errors)
            if assessment.answers.exists():
                raise SubmissionRejected(
                    "INVALID_ANSWERS", "Validation failed.", 400,
                    {"answers": ["This assessment is being answered one question at a time. Answer the remaining questions."]},
                )
            _record(assessment, answers, questions, now)
            _finalize(student, assessment, now)
            return assessment
    # Raised after the block so the expiry status change above is committed.
    raise SubmissionRejected("ASSESSMENT_EXPIRED", "This assessment has expired and can no longer be submitted.", 409)


def answer_question(student, assessment_id, question_id, selected_answer):
    """Record one answer, lock it, and reveal that question's result.

    An answer can never be changed once revealed. The answer that completes the assessment
    also scores it, awards growth and updates checkpoint progress, in the same transaction.
    Returns (assessment, question, answer).
    """
    now = timezone.now()
    with transaction.atomic():
        User.objects.select_for_update().only("pk").get(pk=student.pk)
        assessment = Assessment.objects.select_for_update().filter(pk=assessment_id, student=student).first()
        if assessment is None:
            raise SubmissionRejected("NOT_FOUND", "Assessment not found.", 404)
        if assessment.status == Assessment.Status.COMPLETED:
            raise SubmissionRejected("ALREADY_SUBMITTED", "This assessment has already been submitted.", 409)
        if assessment.status == Assessment.Status.EXPIRED or now >= assessment.expires_at:
            if assessment.status != Assessment.Status.EXPIRED:
                assessment.status = Assessment.Status.EXPIRED
                assessment.save(update_fields=["status"])
        else:
            question = assessment.questions.filter(pk=question_id).first()
            if question is None:
                raise SubmissionRejected(
                    "INVALID_ANSWERS", "Validation failed.", 400,
                    {"question_id": ["This question does not belong to the assessment."]},
                )
            if StudentAnswer.objects.filter(question=question).exists():
                raise SubmissionRejected("ALREADY_ANSWERED", "This question has already been answered.", 409)
            answer = StudentAnswer.objects.create(
                assessment=assessment, question=question, selected_option=selected_answer,
                is_correct=selected_answer == question.correct_answer, submitted_at=now,
            )
            if assessment.answers.count() == assessment.total_questions:
                _finalize(student, assessment, now)
            return assessment, question, answer
    raise SubmissionRejected("ASSESSMENT_EXPIRED", "This assessment has expired and can no longer be answered.", 409)


def _answer_errors(answers, questions, total):
    if len(answers) != total:
        return {"answers": [f"Answer all {total} questions."]}
    ids = [answer["question_id"] for answer in answers]
    if len(set(ids)) != len(ids):
        return {"answers": ["Each question may be answered only once."]}
    if set(ids) != set(questions):
        return {"answers": ["Every answer must reference a question in this assessment."]}
    return None


def _record(assessment, answers, questions, now):
    StudentAnswer.objects.bulk_create([
        StudentAnswer(
            assessment=assessment, question=questions[answer["question_id"]],
            selected_option=answer["selected_answer"],
            is_correct=answer["selected_answer"] == questions[answer["question_id"]].correct_answer,
            submitted_at=now,
        )
        for answer in answers
    ])


def _finalize(student, assessment, now):
    """Score the stored answers and award growth once. Caller holds the user-row lock."""
    correct = assessment.answers.filter(is_correct=True).count()
    growth, _ = CareerGrowth.objects.get_or_create(student=student)
    previous = growth.score
    new_score = policy.apply_growth(previous, policy.growth_points_for(correct))
    awarded = new_score - previous
    growth.score = new_score
    growth.save(update_fields=["score", "updated_at"])

    total = assessment.total_questions
    AssessmentResult.objects.create(
        assessment=assessment, total_questions=total, correct_answers=correct,
        incorrect_answers=total - correct, score_percentage=policy.score_percentage(correct, total),
        growth_points_awarded=awarded,
    )
    GrowthHistory.objects.create(
        student=student, assessment=assessment, target_role=assessment.target_role,
        previous_score=previous, growth_points=awarded, new_score=new_score,
    )
    assessment.status = Assessment.Status.COMPLETED
    assessment.submitted_at = now
    assessment.save(update_fields=["status", "submitted_at"])
    # Same transaction and user-row lock: result, growth and checkpoint progress commit together.
    advance_after_submission(student, assessment, now)
