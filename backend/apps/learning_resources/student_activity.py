"""Each student's saved / in-progress / completed state for the shared learning resources.

Recommendations are replaced by the daily refresh, but these per-student rows are not: a saved or
started resource stays in the student's Saved and Continue learning lists until they remove it.
A row with no saved flag and no progress is deleted, so untouched resources leave no trace.
"""
from datetime import datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from apps.assessments.policy import assessment_timezone

from .models import StudentResource
from .serialization import represent_resource

ACTIONS = ("save", "unsave", "start", "complete")
LIBRARY_LIMIT = 100
Status = StudentResource.Status


def week_start(now=None):
    """Monday 00:00 of the current week in the app timezone (ASSESSMENT_TIMEZONE)."""
    zone = assessment_timezone()
    local = (now or timezone.now()).astimezone(zone)
    return datetime.combine(local.date() - timedelta(days=local.weekday()), time.min, tzinfo=zone)


def apply_action(student, resource, action, now=None):
    """Apply one action and return the new state, or None when nothing is left to remember."""
    now = now or timezone.now()
    with transaction.atomic():
        state, _ = StudentResource.objects.select_for_update().get_or_create(student=student, resource=resource)
        if action == "save":
            state.saved, state.saved_at = True, state.saved_at or now
        elif action == "unsave":
            state.saved, state.saved_at = False, None
        elif action == "start":
            # Opening a completed resource again keeps it completed.
            if state.status != Status.COMPLETED:
                state.status = Status.IN_PROGRESS
            state.started_at = state.started_at or now
            state.last_opened_at = now
        elif action == "complete":
            state.status, state.completed_at = Status.COMPLETED, now
            state.started_at = state.started_at or now
        if not state.saved and state.status == Status.NOT_STARTED:
            state.delete()
            return None
        state.save()
    return state


def state_fields(state):
    return {
        "saved": bool(state and state.saved),
        "progress_status": state.status if state else Status.NOT_STARTED,
        "saved_at": state.saved_at if state else None,
        "started_at": state.started_at if state else None,
        "completed_at": state.completed_at if state else None,
    }


def states_for(student, resource_ids):
    return {
        state.resource_id: state
        for state in StudentResource.objects.filter(student=student, resource_id__in=resource_ids)
    }


def _library_item(state):
    resource = state.resource
    skills = sorted({link.skill for link in resource.skill_links.all()})
    return {**represent_resource(resource, resource.latest_snapshot, skills, None), **state_fields(state)}


def library(student, now=None):
    rows = (
        StudentResource.objects.filter(student=student)
        .select_related("resource__latest_snapshot")
        .prefetch_related("resource__skill_links")
    )
    in_progress = [
        _library_item(state)
        for state in rows.filter(status=Status.IN_PROGRESS).order_by("-last_opened_at", "-started_at")[:LIBRARY_LIMIT]
        if state.resource.latest_snapshot_id
    ]
    saved = [
        _library_item(state)
        for state in rows.filter(saved=True).order_by("-saved_at")[:LIBRARY_LIMIT]
        if state.resource.latest_snapshot_id
    ]
    counts = StudentResource.objects.filter(student=student)
    return {
        "in_progress": in_progress,
        "saved": saved,
        "stats": {
            "completed": counts.filter(status=Status.COMPLETED).count(),
            "completed_this_week": counts.filter(
                status=Status.COMPLETED, completed_at__gte=week_start(now),
            ).count(),
            "in_progress": counts.filter(status=Status.IN_PROGRESS).count(),
            "saved": counts.filter(saved=True).count(),
        },
    }
