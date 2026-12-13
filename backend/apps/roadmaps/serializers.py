"""Request validation and explicit, allowlisted response shapes for roadmap endpoints."""
from rest_framework import serializers

from apps.onboarding.serializers import StrictObjectSerializer

from .models import CheckpointProgress
from .progress import overall_percentage, progress_percentage, qualifying_days_by_checkpoint
from .vocabulary import ROLE_LABELS


class CreateRoadmapSerializer(StrictObjectSerializer):
    target_role = serializers.CharField(max_length=100, required=False, trim_whitespace=True)


def _progress_rows(enrollment):
    rows = list(
        CheckpointProgress.objects.filter(enrollment=enrollment).select_related("checkpoint")
        .order_by("checkpoint__order")
    )
    days = qualifying_days_by_checkpoint(enrollment.student_id, [row.checkpoint_id for row in rows])
    return rows, days


def checkpoint_summary(row, days):
    checkpoint = row.checkpoint
    qualifying = days.get(checkpoint.pk, 0)
    return {
        "checkpoint_id": checkpoint.pk,
        "order": checkpoint.order,
        "title": checkpoint.title,
        "description": checkpoint.description,
        "duration_days": checkpoint.duration_days,
        "status": row.status,
        "started_at": row.started_at,
        "completed_at": row.completed_at,
        "qualifying_days": qualifying,
        "progress_percentage": progress_percentage(qualifying, checkpoint.duration_days),
        "related_skills": list(checkpoint.related_skill_keys),
        "learning_objectives": list(checkpoint.learning_objectives),
    }


def checkpoint_detail(row, days):
    checkpoint = row.checkpoint
    return {
        **checkpoint_summary(row, days),
        "topics": list(checkpoint.topics),
        "prerequisites": list(checkpoint.prerequisites),
        "suggested_activities": list(checkpoint.suggested_activities),
        "expected_outcomes": list(checkpoint.expected_outcomes),
        "assessment_scope": checkpoint.assessment_scope,
    }


def enrollment_payload(enrollment):
    rows, days = _progress_rows(enrollment)
    template = enrollment.template
    active = next((row for row in rows if row.status == CheckpointProgress.Status.ACTIVE), None)
    return {
        "enrollment_id": str(enrollment.id),
        "status": enrollment.status,
        "target_role": enrollment.role_key,
        "target_role_label": ROLE_LABELS.get(enrollment.role_key, ""),
        "role_description": template.description,
        "roadmap_version": template.version,
        "total_duration_days": template.total_duration_days,
        "started_at": enrollment.started_at,
        "completed_at": enrollment.completed_at,
        "overall_progress_percentage": overall_percentage(days, [row.checkpoint for row in rows]),
        "active_checkpoint_id": active.checkpoint_id if active else None,
        "checkpoints": [checkpoint_summary(row, days) for row in rows],
    }
