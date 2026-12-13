"""Checkpoint participation progress and checkpoint transitions.

Progress (%) = qualifying assessment days / checkpoint duration days x 100, capped at 100.
A qualifying day is a calendar day (ASSESSMENT_TIMEZONE) with at least one submitted
assessment for that checkpoint. Days are derived from stored submission times, so several
submissions on one day count once and no client date is ever used. Participation is not
accuracy, skill proficiency or career growth.
"""
import os
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ImproperlyConfigured
from django.db.models import Avg, Count
from django.db.models.functions import TruncDate

from apps.assessments.models import Assessment, AssessmentResult
from apps.assessments.policy import assessment_timezone

from .models import CheckpointProgress, RoadmapEnrollment

TWO_PLACES = Decimal("0.01")
HUNDRED = Decimal(100)
ACCURACY_GATE_WINDOW = 5


def completion_min_accuracy():
    """Optional accuracy gate for completing a checkpoint. 0 (the default) disables it."""
    try:
        value = int(os.environ.get("ROADMAP_COMPLETION_MIN_ACCURACY", 0))
    except ValueError:
        raise ImproperlyConfigured("ROADMAP_COMPLETION_MIN_ACCURACY must be an integer.") from None
    if not 0 <= value <= 100:
        raise ImproperlyConfigured("ROADMAP_COMPLETION_MIN_ACCURACY must be between 0 and 100.")
    return value


def _submitted(student, checkpoint_ids):
    return Assessment.objects.filter(
        student=student, checkpoint_id__in=checkpoint_ids, status=Assessment.Status.COMPLETED,
        submitted_at__isnull=False,
    )


def qualifying_days_by_checkpoint(student, checkpoint_ids):
    """{checkpoint_id: number of distinct local calendar days with a submitted assessment}."""
    rows = (
        _submitted(student, checkpoint_ids)
        .values("checkpoint_id")
        .annotate(days=Count(TruncDate("submitted_at", tzinfo=assessment_timezone()), distinct=True))
    )
    return {row["checkpoint_id"]: row["days"] for row in rows}


def progress_percentage(qualifying_days, duration_days):
    if duration_days <= 0:
        return Decimal("0.00")
    value = Decimal(min(qualifying_days, duration_days)) * HUNDRED / Decimal(duration_days)
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def overall_percentage(days_by_checkpoint, checkpoints):
    total = sum(checkpoint.duration_days for checkpoint in checkpoints)
    if not total:
        return Decimal("0.00")
    counted = sum(min(days_by_checkpoint.get(item.pk, 0), item.duration_days) for item in checkpoints)
    return (Decimal(counted) * HUNDRED / Decimal(total)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _meets_accuracy_gate(student, checkpoint_id):
    minimum = completion_min_accuracy()
    if not minimum:
        return True
    recent = list(
        _submitted(student, [checkpoint_id]).order_by("-submitted_at").values_list("pk", flat=True)[
            :ACCURACY_GATE_WINDOW
        ]
    )
    average = AssessmentResult.objects.filter(assessment_id__in=recent).aggregate(value=Avg("score_percentage"))
    return average["value"] is not None and average["value"] >= minimum


def advance_after_submission(student, assessment, now):
    """Complete the active checkpoint and activate the next one when its criteria are met.

    Called inside the submission transaction, which already holds the student's user-row lock,
    so concurrent submissions for one student are serialized and cannot double-advance.
    Returns the completed CheckpointProgress or None.
    """
    if assessment.checkpoint_id is None:
        return None
    current = (
        CheckpointProgress.objects.select_for_update()
        .filter(
            enrollment__student=student, enrollment__status=RoadmapEnrollment.Status.ACTIVE,
            checkpoint_id=assessment.checkpoint_id, status=CheckpointProgress.Status.ACTIVE,
        )
        .select_related("checkpoint", "enrollment").first()
    )
    if current is None:
        return None
    days = qualifying_days_by_checkpoint(student, [current.checkpoint_id]).get(current.checkpoint_id, 0)
    if days < current.checkpoint.duration_days or not _meets_accuracy_gate(student, current.checkpoint_id):
        return None

    current.status = CheckpointProgress.Status.COMPLETED
    current.completed_at = now
    current.save(update_fields=["status", "completed_at"])
    upcoming = (
        CheckpointProgress.objects.select_for_update()
        .filter(
            enrollment=current.enrollment, status=CheckpointProgress.Status.UPCOMING,
            checkpoint__order__gt=current.checkpoint.order,
        )
        .order_by("checkpoint__order").first()
    )
    if upcoming is not None:
        upcoming.status = CheckpointProgress.Status.ACTIVE
        upcoming.started_at = now
        upcoming.save(update_fields=["status", "started_at"])
    else:
        enrollment = current.enrollment
        enrollment.status = RoadmapEnrollment.Status.COMPLETED
        enrollment.completed_at = now
        enrollment.save(update_fields=["status", "completed_at", "updated_at"])
    return current
