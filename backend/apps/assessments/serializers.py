"""Request validation and explicit response shapes.

Public (pre-submission) payloads are built field by field from an allowlist so
the answer key and explanations can never leak through a generic serializer.
"""
from rest_framework import serializers

from apps.onboarding.options import TARGET_JOB_ROLES
from apps.onboarding.serializers import StrictObjectSerializer

from .constants import OPTION_KEYS, QUESTION_COUNT

ROLE_LABELS = dict(TARGET_JOB_ROLES)


class GenerateSerializer(StrictObjectSerializer):
    target_role = serializers.CharField(max_length=100, required=False, trim_whitespace=True)


class AnswerSerializer(StrictObjectSerializer):
    question_id = serializers.UUIDField()
    selected_answer = serializers.ChoiceField(choices=OPTION_KEYS)


class SubmitSerializer(StrictObjectSerializer):
    answers = serializers.ListField(child=AnswerSerializer(), min_length=QUESTION_COUNT, max_length=QUESTION_COUNT)


def _role(assessment):
    return {"target_role": assessment.target_role, "target_role_label": ROLE_LABELS.get(assessment.target_role, "")}


def public_question(question):
    return {
        "question_id": str(question.id),
        "question_number": question.question_number,
        "skill": question.skill,
        "question_text": question.question_text,
        "options": {key: question.options[key] for key in OPTION_KEYS},
    }


def assessment_detail(assessment):
    return {
        "assessment_id": str(assessment.id),
        "status": assessment.status,
        **_role(assessment),
        "difficulty_level": assessment.difficulty_level,
        "difficulty_label": assessment.difficulty_label,
        "question_count": assessment.total_questions,
        "created_at": assessment.created_at,
        "expires_at": assessment.expires_at,
        "submitted_at": assessment.submitted_at,
        "questions": [public_question(question) for question in assessment.questions.all()],
    }


def assessment_result(assessment):
    result = assessment.result
    answers = {answer.question_id: answer for answer in assessment.answers.all()}
    review = []
    for question in assessment.questions.all():
        answer = answers.get(question.id)
        review.append({
            **public_question(question),
            "selected_answer": answer.selected_option if answer else None,
            "correct_answer": question.correct_answer,
            "is_correct": bool(answer and answer.is_correct),
            "explanation": question.explanation,
        })
    return {
        "assessment_id": str(assessment.id),
        "status": assessment.status,
        **_role(assessment),
        "difficulty_level": assessment.difficulty_level,
        "submitted_at": assessment.submitted_at,
        "result": {
            "total_questions": result.total_questions,
            "correct_answers": result.correct_answers,
            "incorrect_answers": result.incorrect_answers,
            "score_percentage": result.score_percentage,
            "growth_points_awarded": result.growth_points_awarded,
        },
        "answer_review": review,
    }


def history_item(assessment):
    result = getattr(assessment, "result", None)
    return {
        "assessment_id": str(assessment.id),
        "status": assessment.status,
        **_role(assessment),
        "difficulty_level": assessment.difficulty_level,
        "difficulty_label": assessment.difficulty_label,
        "created_at": assessment.created_at,
        "submitted_at": assessment.submitted_at,
        "expires_at": assessment.expires_at,
        "correct_answers": result.correct_answers if result else None,
        "score_percentage": result.score_percentage if result else None,
        "growth_points_awarded": result.growth_points_awarded if result else None,
    }
