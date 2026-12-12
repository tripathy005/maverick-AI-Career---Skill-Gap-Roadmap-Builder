import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from itertools import islice, zip_longest

from apps.learning_resources.personalization import TECHNICAL_TERMS
from apps.learning_resources.provider import query_key
from apps.onboarding.models import OnboardingProfile
from apps.onboarding.options import DOMAIN_ROLES


@dataclass(frozen=True)
class Search:
    domain: str
    role: str
    title: str
    modifier: str = ""

    @property
    def term(self):
        return " ".join(filter(None, (self.title, self.modifier, "jobs")))


def eligible_profiles(user_id=None, job_role=None):
    rows = OnboardingProfile.objects.filter(completed=True, user__is_active=True)
    if user_id is not None:
        rows = rows.filter(user_id=user_id)
    if job_role:
        rows = rows.filter(target_job_role=job_role)
    return [
        row for row in rows.order_by("pk").prefetch_related("knowledge")
        if row.target_job_role in dict(DOMAIN_ROLES.get(row.career_domain, ()))
    ]


def declared_skills(profile):
    skills = {query_key(entry.name): entry.proficiency for entry in profile.knowledge.all()}
    for tool in profile.tools_and_technologies:
        skills.setdefault(query_key(tool), "")
    return skills


def role_search(profile):
    title = dict(DOMAIN_ROLES[profile.career_domain])[profile.target_job_role]
    return Search(profile.career_domain, profile.target_job_role, title)


def supplemental(profile):
    base = role_search(profile)
    focus = {
        "internship": "internship", "first_job": "entry level",
    }.get(profile.career_objective)
    if not focus and profile.work_experience in {"none", "less_than_1_year"}:
        focus = "entry level"
    terms = [TECHNICAL_TERMS[skill] for skill in sorted(declared_skills(profile)) if skill in TECHNICAL_TERMS][:3]
    if focus:
        terms.insert(0, focus)
    return tuple(Search(base.domain, base.role, base.title, term) for term in terms)


def requirements_key(profile, settings):
    base = role_search(profile)
    requirements = [
        base.domain, base.role, settings.country, settings.location,
        sorted(declared_skills(profile).items()), profile.work_experience, profile.qualification,
        profile.career_objective, [item.modifier for item in supplemental(profile)],
    ]
    return hashlib.sha256(json.dumps(requirements).encode()).hexdigest()


def grouped_searches(profiles, limit):
    groups = defaultdict(list)
    for profile in profiles:
        groups[role_search(profile)].append(profile)
    bases = list(groups)[:limit]
    supplements = [list(dict.fromkeys(
        query for profile in groups[base] for query in supplemental(profile)
    )) for base in bases]
    extras = (query for layer in zip_longest(*supplements) for query in layer if query is not None)
    return bases, list(islice(extras, limit - len(bases)))


def relevant_title(title, role):
    def tokens(value):
        return set(re.findall(r"[a-z0-9]+", value.casefold().replace("back-end", "backend").replace("front-end", "frontend")))

    role_tokens, title_tokens = tokens(role), tokens(title)
    synonyms = {"developer", "engineer", "programmer"}
    required = role_tokens - synonyms
    return required <= title_tokens and (not role_tokens & synonyms or bool(title_tokens & synonyms))

