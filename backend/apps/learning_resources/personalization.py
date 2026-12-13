from dataclasses import dataclass

from apps.onboarding.options import DOMAIN_ROLES, SUGGESTIONS

from .provider import query_key

DOMAIN_SKILLS = {
    "software_development": ("Python", "JavaScript", "REST APIs", "SQL", "Git", "Docker"),
    "artificial_intelligence_and_machine_learning": ("Python", "Machine Learning", "PyTorch", "TensorFlow", "NumPy"),
    "data_science_and_analytics": ("SQL", "Python", "Data Analysis", "pandas", "Power BI"),
    "cybersecurity": ("Cybersecurity", "Networking", "Linux", "Python", "Security Monitoring"),
    "cloud_computing_and_devops": ("Docker", "Linux", "AWS", "Kubernetes", "Terraform"),
    "mobile_app_development": ("Kotlin", "Swift", "Flutter", "REST APIs", "Git"),
    "software_testing_and_quality_assurance": ("Software Testing", "Postman", "Playwright", "Python", "REST APIs"),
    "ui_ux_design": ("Figma", "Prototyping", "Usability Testing", "HTML", "CSS"),
    "networking_and_it_infrastructure": ("Networking", "Linux", "TCP/IP", "DNS", "Python"),
    "database_management": ("SQL", "PostgreSQL", "MySQL", "Database Management", "Database Indexing"),
}
ROLE_SKILLS = {
    "backend_developer": ("Django", "REST APIs", "PostgreSQL", "Docker"),
    "frontend_developer": ("JavaScript", "React", "CSS", "TypeScript"),
    "cloud_engineer": ("AWS", "Terraform", "Linux"),
    "ios_developer": ("Swift", "SwiftUI"),
    "android_developer": ("Kotlin", "Android"),
    "flutter_developer": ("Flutter", "Dart"),
    "react_native_developer": ("React Native", "TypeScript"),
    "nlp_engineer": ("Natural Language Processing", "Python"),
    "computer_vision_engineer": ("OpenCV", "Python"),
}
TECHNICAL_TERMS = {
    query_key(term): term
    for group in (*SUGGESTIONS.values(), *DOMAIN_SKILLS.values(), *ROLE_SKILLS.values())
    for term in group
}
COURSE_SITES = ("udemy.com/course", "coursera.org/learn", "edx.org/learn", "freecodecamp.org/learn")
LEVELS = {"beginner": "beginner", "intermediate": "intermediate", "advanced": "advanced", "expert": "advanced"}


@dataclass(frozen=True)
class Search:
    kind: str
    term: str


@dataclass(frozen=True)
class ProfilePlan:
    role: str
    skills: dict
    initial: tuple
    fallback: tuple
    prefer_projects: bool = False
    short_preparation: bool = False
    role_key: str = ""
    # (skill, level) pairs that drive the initial searches, in priority order.
    selected: tuple = ()


def profile_skill_levels(profile):
    """Ordered {canonical skill term: self-reported level} for a profile's role.

    Shared by the learning-resource planner and the assessment prompt, so assessment
    question skills use the same names as search planning.
    """
    skills = {}
    for entry in sorted(profile.knowledge.all(), key=lambda item: (item.category, item.normalized_name)):
        term = TECHNICAL_TERMS.get(query_key(entry.name))
        if term:
            skills.setdefault(term, LEVELS.get(entry.proficiency, "beginner"))
    for name in sorted(profile.tools_and_technologies, key=query_key):
        term = TECHNICAL_TERMS.get(query_key(name))
        if term:
            skills.setdefault(term, "beginner")
    for term in (*ROLE_SKILLS.get(profile.target_job_role, ()), *DOMAIN_SKILLS.get(profile.career_domain, ())):
        skills.setdefault(term, "beginner")
    return skills


def apply_skill_stages(profile, skills):
    """Replace self-reported levels with assessment-demonstrated levels where evidence exists.

    Weak skills (low assessment accuracy) move to the front so they are searched first.
    """
    from apps.assessments.models import SkillStage

    stages = {
        stage.skill: stage
        for stage in SkillStage.objects.filter(student_id=profile.user_id, target_role=profile.target_job_role)
    }
    if not stages:
        return skills
    for term, stage in stages.items():
        if term in skills:
            skills[term] = stage.level
    weak = [term for term in skills if term in stages and stages[term].weak]
    return {term: skills[term] for term in (*weak, *(term for term in skills if term not in weak))}


def topic_lookup(role_key, selected):
    from .models import TopicPlan

    if not role_key or not selected:
        return {}
    rows = TopicPlan.objects.filter(role=role_key, skill__in=[term for term, _ in selected]).only(
        "skill", "level", "topics",
    )
    return {(row.skill, row.level): list(row.topics) for row in rows if row.topics}


CATEGORY_SKILLS = 3  # skills that get all four categories in the first collection round


def category_searches(term, subject, level, one_shot_subject=None):
    """The four Learning Hub categories for one skill: playlist, one-shot video, paid and free course."""
    return (
        Search("video", f"site:youtube.com/playlist {subject} {level} playlist"),
        Search("video", f"site:youtube.com/watch {one_shot_subject or subject} {level} one shot full course"),
        Search("course", f"site:udemy.com/course {subject} {level} course"),
        Search("course", f"site:freecodecamp.org/learn {term} {level}"),
    )


def plan_for(profile):
    role = dict(DOMAIN_ROLES.get(profile.career_domain, ())).get(profile.target_job_role)
    if not role:
        return ProfilePlan("", {}, (), ())
    skills = apply_skill_stages(profile, profile_skill_levels(profile))
    selected = list(skills.items())[:5]
    topics = topic_lookup(profile.target_job_role, selected)
    focused = "project" if profile.career_objective in {"internship", "first_job", "career_switch"} else "tutorial"
    pace = "quick" if profile.preparation_duration == "1_month" else "practical"

    initial = []
    fallback = []
    for index, (term, level) in enumerate(selected):
        # AI-planned next topics (validated and cached). The skill term stays in every query
        # so results still match the skill during ranking.
        planned = topics.get((term, level), [])
        subject = " ".join(filter(None, (term, planned[0] if planned else "")))
        # Without an AI topic, the role keeps the one-shot video search role-relevant.
        one_shot_subject = subject if planned else f"{term} {role}"
        searches = category_searches(term, subject, level, one_shot_subject)
        if index < CATEGORY_SKILLS:
            initial.extend(searches)
        else:
            fallback.extend((searches[1], searches[2]))  # one-shot video and a course
        # Second AI topic (or a practice focus) as a supplemental video and free-course search.
        alternative = planned[1] if len(planned) > 1 else ""
        fallback.extend((
            Search("video", " ".join(filter(None, (
                "site:youtube.com/watch", term, alternative, level, pace, focused, "tutorial")))),
            Search("course", " ".join(filter(None, ("site:edx.org/learn", term, alternative, level, "free course")))),
        ))
    for term, level in list(skills.items())[5:7]:
        fallback.extend(category_searches(term, term, level)[1:3])
    return ProfilePlan(
        role, skills, tuple(initial), tuple(fallback), focused == "project", pace == "quick",
        role_key=profile.target_job_role, selected=tuple(selected),
    )
