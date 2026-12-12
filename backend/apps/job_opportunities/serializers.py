from rest_framework import serializers

from .normalization import AVAILABILITY, EMPLOYMENT, EXPERIENCE, WORK_MODE
from .recommendations import fresh


class JobFilters(serializers.Serializer):
    title = serializers.CharField(max_length=100, required=False)
    company = serializers.CharField(max_length=100, required=False)
    location = serializers.CharField(max_length=100, required=False)
    employment_type = serializers.ChoiceField(choices=sorted(EMPLOYMENT), required=False)
    work_mode = serializers.ChoiceField(choices=sorted(WORK_MODE), required=False)
    experience_level = serializers.ChoiceField(choices=sorted(EXPERIENCE), required=False)
    availability = serializers.ChoiceField(choices=sorted(AVAILABILITY - {"expired"}), required=False)
    skill = serializers.CharField(max_length=80, required=False)
    freshness = serializers.ChoiceField(choices=["fresh", "stale"], required=False)
    salary_min = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0, required=False)
    salary_max = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0, required=False)
    currency = serializers.RegexField(r"^[A-Z]{3}$", required=False)
    salary_period = serializers.ChoiceField(choices=["hour", "day", "week", "month", "year"], required=False)
    posted_since = serializers.DateField(required=False)

    def validate(self, attrs):
        if {"salary_min", "salary_max"} <= attrs.keys() and attrs["salary_min"] > attrs["salary_max"]:
            raise serializers.ValidationError("salary_min must not exceed salary_max.")
        if {"salary_min", "salary_max"} & attrs.keys() and not {"currency", "salary_period"} <= attrs.keys():
            raise serializers.ValidationError("Currency and salary period are required with salary bounds.")
        return attrs


def job_data(job, match, settings, now):
    snapshot = job.latest_snapshot
    details = snapshot.details
    links = details["application_links"]
    return {
        "id": str(job.pk), "title": job.title, "company": job.company,
        "description": details["description"], "industry": details["industry"],
        "company_website": details["company_website"], "company_logo_url": details["company_logo_url"],
        "location": {"display": job.location or None, "city": details["city"], "state": details["state"],
                     "country": details["country"]},
        "employment_type": job.employment_type, "work_mode": job.work_mode,
        "experience_level": job.experience_level,
        "experience_min": details["experience_min"], "experience_max": details["experience_max"],
        "qualifications": details["qualifications"], "required_skills": details["required_skills"],
        "preferred_skills": details["preferred_skills"],
        "salary": {"text": details["salary_text"], "minimum": str(job.salary_min) if job.salary_min is not None else None,
                   "maximum": str(job.salary_max) if job.salary_max is not None else None,
                   "currency": job.currency or None, "period": details["salary_period"]},
        "source_provider": snapshot.run.provider, "source_name": details["source_name"],
        "source_url": details["source_url"], "canonical_url": details["canonical_url"],
        "application_url": links[0]["url"] if links else None, "application_links": links,
        "application_deadline": job.application_deadline, "posted_at": job.posted_at,
        "relative_posted": details["relative_posted"], "first_collected_at": job.first_collected_at,
        "last_collected_at": job.last_collected_at, "last_verified_at": job.last_verified_at,
        "availability": job.availability, "freshness": "fresh" if fresh(job, settings, now) else "stale",
        **match,
    }

