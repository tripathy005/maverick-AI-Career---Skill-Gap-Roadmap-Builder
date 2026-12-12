from datetime import timedelta
from decimal import Decimal

from django.db.models import Q
from django.utils import timezone

from apps.learning_resources.provider import query_key

from .models import Job
from .planning import declared_skills

EXPERIENCE_YEARS = {
    "none": (0, 0), "less_than_1_year": (0, 1), "1_2_years": (1, 2),
    "2_5_years": (2, 5), "more_than_5_years": (5, None),
}
PROFICIENCY = {"beginner": 1, "intermediate": 2, "advanced": 3, "expert": 4}


def available_jobs(profile, now):
    return Job.objects.filter(
        role_links__career_domain=profile.career_domain, role_links__job_role=profile.target_job_role,
        latest_snapshot__isnull=False,
    ).exclude(availability="expired").filter(
        Q(application_deadline__isnull=True) | Q(application_deadline__gt=now),
    ).select_related("latest_snapshot__run").defer("latest_snapshot__provider_metadata")


def job_match(profile, skills, details, employment_type, experience_level):
    required = details["required_skills"]
    preferred = details["preferred_skills"]
    matched = [item for item in dict.fromkeys([*required, *preferred]) if query_key(item) in skills]
    missing = [item for item in required if query_key(item) not in skills]
    minimum, maximum = details["experience_min"], details["experience_max"]
    low, high = EXPERIENCE_YEARS.get(profile.work_experience, (None, None))
    experience = "unknown"
    if low is not None and (minimum is not None or maximum is not None):
        if (minimum is not None and high is not None and Decimal(minimum) > high) or (
            maximum is not None and Decimal(maximum) < low
        ):
            experience = "outside_reported_range"
        else:
            experience = "overlaps_reported_range"
    elif experience_level == "entry_level" and profile.work_experience in {"none", "less_than_1_year"}:
        experience = "matches_entry_level"
    objective = (profile.career_objective == "internship" and employment_type == "internship") or (
        profile.career_objective == "first_job" and experience_level == "entry_level"
    )
    qualification = profile.qualification in details["qualification_codes"]
    reasons = ["Matches target role"]
    if matched:
        reasons.append("Matches self-reported skills")
    if objective:
        reasons.append("Matches career objective")
    if qualification:
        reasons.append("Matches a listed qualification")
    if experience in {"overlaps_reported_range", "matches_entry_level"}:
        reasons.append("Compatible with reported experience")
    score = (
        experience != "outside_reported_range", objective, len(required) - len(missing), -len(missing),
        len(matched), sum(PROFICIENCY.get(skills[query_key(item)], 0) for item in matched),
        qualification, experience != "unknown",
    )
    return score, {
        "role_relevance": "target_role", "matched_skills": matched, "skills_not_listed_in_profile": missing,
        "experience_compatibility": experience, "recommendation_reasons": reasons,
    }


def fresh(job, settings, now):
    return job.last_collected_at >= now - timedelta(hours=settings.freshness_hours)


def ranked(profile, rows, settings, now):
    skills = declared_skills(profile)
    ranked_rows = []
    for job in rows:
        score, match = job_match(profile, skills, job.latest_snapshot.details, job.employment_type, job.experience_level)
        ranked_rows.append(((fresh(job, settings, now), *score, job.posted_at or job.last_collected_at, job.pk), job, match))
    return [(job, match) for _, job, match in sorted(ranked_rows, key=lambda row: row[0], reverse=True)]


def coverage_count(profile, settings, now):
    rows = available_jobs(profile, now).filter(last_collected_at__gte=now - timedelta(hours=settings.freshness_hours))
    return sum(match["experience_compatibility"] != "outside_reported_range"
               for _, match in ranked(profile, rows, settings, now))

