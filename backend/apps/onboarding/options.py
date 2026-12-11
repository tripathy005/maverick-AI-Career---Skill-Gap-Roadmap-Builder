from django.utils.text import slugify

CURRENT_STATUSES = (
    ("student", "Student"),
    ("fresher", "Fresher"),
    ("working_professional", "Working Professional"),
    ("career_switcher", "Career Switcher"),
)
QUALIFICATIONS = (
    ("diploma", "Diploma"), ("bca", "BCA"), ("mca", "MCA"), ("btech", "B.Tech"),
    ("mtech", "M.Tech"), ("bsc", "B.Sc"), ("msc", "M.Sc"), ("bcom", "B.Com"),
    ("mba", "MBA"), ("other", "Other"),
)
WORK_EXPERIENCE = (
    ("none", "No Experience"),
    ("less_than_1_year", "Less Than 1 Year"),
    ("1_2_years", "1–2 Years"),
    ("2_5_years", "2–5 Years"),
    ("more_than_5_years", "More Than 5 Years"),
)
CAREER_OBJECTIVES = (
    ("internship", "Internship"), ("first_job", "First Job"),
    ("skill_development", "Skill Development"), ("career_switch", "Career Switch"),
    ("career_advancement", "Career Advancement"),
)
PREPARATION_DURATIONS = (
    ("1_month", "1 Month"), ("3_months", "3 Months"), ("6_months", "6 Months"),
    ("12_months", "12 Months"), ("flexible", "Flexible"),
)
PROFICIENCIES = (
    ("beginner", "Beginner"), ("intermediate", "Intermediate"),
    ("advanced", "Advanced"), ("expert", "Expert"),
)

CAREER_CATALOG = {
    "software_development": (
        "Software Development",
        ("Frontend Developer", "Backend Developer", "Full Stack Developer", "Software Engineer"),
    ),
    "artificial_intelligence_and_machine_learning": (
        "Artificial Intelligence and Machine Learning",
        ("AI Engineer", "Machine Learning Engineer", "NLP Engineer", "Computer Vision Engineer"),
    ),
    "data_science_and_analytics": (
        "Data Science and Analytics",
        ("Data Analyst", "Data Scientist", "Data Engineer", "Business Intelligence Developer"),
    ),
    "cybersecurity": ("Cybersecurity", ("Security Analyst", "Security Engineer", "Penetration Tester")),
    "cloud_computing_and_devops": (
        "Cloud Computing and DevOps", ("Cloud Engineer", "DevOps Engineer", "Site Reliability Engineer"),
    ),
    "mobile_app_development": (
        "Mobile App Development", ("Android Developer", "iOS Developer", "Flutter Developer", "React Native Developer"),
    ),
    "software_testing_and_quality_assurance": (
        "Software Testing and Quality Assurance", ("QA Engineer", "Software Tester", "Automation Test Engineer"),
    ),
    "ui_ux_design": ("UI/UX Design", ("UI Designer", "UX Designer", "Product Designer")),
    "networking_and_it_infrastructure": (
        "Networking and IT Infrastructure", ("Network Engineer", "System Administrator"),
    ),
    "database_management": ("Database Management", ("Database Administrator", "Database Developer")),
}
CAREER_DOMAINS = tuple((key, label) for key, (label, _) in CAREER_CATALOG.items())
DOMAIN_ROLES = {
    key: tuple((slugify(role).replace("-", "_"), role) for role in roles)
    for key, (_, roles) in CAREER_CATALOG.items()
}
TARGET_JOB_ROLES = tuple(role for roles in DOMAIN_ROLES.values() for role in roles)

SUGGESTIONS = {
    "programming_languages": (
        "Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "PHP", "Go", "Rust", "Kotlin", "Swift",
    ),
    "technical_skills": (
        "HTML", "CSS", "SQL", "REST APIs", "Data Structures and Algorithms", "Networking", "Database Management",
        "Machine Learning", "Data Analysis", "Cybersecurity", "Software Testing",
    ),
    "tools_and_technologies": (
        "Git", "GitHub", "VS Code", "Postman", "Docker", "Kubernetes", "AWS", "Azure", "Linux", "React", "Django",
        "Flask", "FastAPI", "Node.js", "PostgreSQL", "MySQL", "MongoDB", "Figma",
    ),
}


def labeled_choices(choices):
    return [{"value": value, "label": label} for value, label in choices]


def form_options():
    return {
        "current_status": labeled_choices(CURRENT_STATUSES),
        "qualification": labeled_choices(QUALIFICATIONS),
        "work_experience": labeled_choices(WORK_EXPERIENCE),
        "career_domains": [
            {"value": value, "label": label, "roles": labeled_choices(DOMAIN_ROLES[value])}
            for value, label in CAREER_DOMAINS
        ],
        "career_objective": labeled_choices(CAREER_OBJECTIVES),
        "preparation_duration": labeled_choices(PREPARATION_DURATIONS),
        "proficiency": labeled_choices(PROFICIENCIES),
        "suggestions": SUGGESTIONS,
    }
