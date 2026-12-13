"""Canonical role keys and the shared skill vocabulary.

Roles come from the onboarding catalog, so "Full Stack Developer", "full-stack developer" and
"FULL_STACK_DEVELOPER" all resolve to the key `full_stack_developer`. Skill names are the same
canonical terms used by assessments, skill stages and learning-resource search.
"""
import re

from apps.assessments.constants import SUPPORTING_SKILLS
from apps.learning_resources.personalization import DOMAIN_SKILLS, ROLE_SKILLS, TECHNICAL_TERMS
from apps.onboarding.options import DOMAIN_ROLES, TARGET_JOB_ROLES

ROLE_LABELS = dict(TARGET_JOB_ROLES)
ROLE_DOMAINS = {role: domain for domain, roles in DOMAIN_ROLES.items() for role, _ in roles}


def _compact(text):
    return re.sub(r"[^a-z0-9]+", "", str(text).casefold())


_ROLE_LOOKUP = {}
for _key, _label in TARGET_JOB_ROLES:
    _ROLE_LOOKUP[_compact(_key)] = _key
    _ROLE_LOOKUP[_compact(_label)] = _key


def normalize_role(text):
    """Return the catalog role key for free-form role text, or None when it is not a catalog role."""
    if not isinstance(text, str) or len(text) > 100:
        return None
    return _ROLE_LOOKUP.get(_compact(text))


def skill_vocabulary():
    """Every canonical skill a roadmap checkpoint may reference, in a stable order."""
    technical = sorted(set(TECHNICAL_TERMS.values()), key=str.casefold)
    return [*technical, *(skill for skill in SUPPORTING_SKILLS if skill not in technical)]


def role_focus_skills(role_key):
    """Skills the existing catalog associates with a role, used as a hint for roadmap generation."""
    domain = ROLE_DOMAINS.get(role_key, "")
    skills = []
    for term in (*ROLE_SKILLS.get(role_key, ()), *DOMAIN_SKILLS.get(domain, ())):
        if term not in skills:
            skills.append(term)
    return skills
