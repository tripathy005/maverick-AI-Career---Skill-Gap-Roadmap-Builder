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


def plan_for(profile):
    role = dict(DOMAIN_ROLES.get(profile.career_domain, ())).get(profile.target_job_role)
    if not role:
        return ProfilePlan("", {}, (), ())
    skills = {}
    for entry in sorted(profile.knowledge.all(), key=lambda item: (item.category, item.normalized_name)):
        term = TECHNICAL_TERMS.get(query_key(entry.name))
        if term:
            skills.setdefault(term, LEVELS.get(entry.proficiency, "beginner"))
    for name in sorted(profile.tools_and_technologies, key=query_key):
        term = TECHNICAL_TERMS.get(query_key(name))
        if term:
            skills.setdefault(term, "beginner")
    for term in (*ROLE_SKILLS.get(profile.target_job_role, ()), *DOMAIN_SKILLS[profile.career_domain]):
        skills.setdefault(term, "beginner")
    selected = list(skills.items())[:5]
    focused = "project" if profile.career_objective in {"internship", "first_job", "career_switch"} else "tutorial"
    pace = "quick" if profile.preparation_duration == "1_month" else "practical"

    initial = []
    fallback = []
    for index, (term, level) in enumerate(selected):
        site = COURSE_SITES[index % len(COURSE_SITES)]
        next_site = COURSE_SITES[(index + 1) % len(COURSE_SITES)]
        initial.extend((
            Search("video", f"site:youtube.com/watch {term} {role} {level} tutorial"),
            Search("course", f"site:{site} {term} {level} course"),
        ))
        fallback.extend((
            Search("video", f"site:youtube.com/watch {term} {level} {pace} {focused} tutorial"),
            Search("course", f"site:{next_site} {term} {level} {focused} course"),
        ))
    for term, level in list(skills.items())[5:7]:
        fallback.extend((
            Search("video", f"site:youtube.com/watch {term} {level} tutorial"),
            Search("course", f"site:coursera.org/learn {term} {level} course"),
        ))
    return ProfilePlan(role, skills, tuple(initial), tuple(fallback), focused == "project", pace == "quick")
