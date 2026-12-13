QUESTION_COUNT = 10
OPTION_KEYS = ("A", "B", "C", "D")
MIN_DIFFICULTY = 1
MAX_DIFFICULTY = 10

DIFFICULTY_ALGORITHM_VERSION = "linear-v1"
PROMPT_VERSION = "assessment-v3"
# Allowed for the one "supporting knowledge" question; not mapped to searchable skills.
SUPPORTING_SKILLS = ("Problem Solving", "Debugging", "Software Engineering Practices", "System Design", "Communication")
MAX_ALLOWED_SKILLS = 25
ASSESSMENT_TYPE = "career_growth"

DIFFICULTY_LEVELS = {
    1: ("Beginner", "Basic concepts and definitions"),
    2: ("Beginner+", "Basic application and understanding"),
    3: ("Easy", "Simple practical problems"),
    4: ("Easy+", "Multi-concept questions"),
    5: ("Intermediate", "Practical technical scenarios"),
    6: ("Intermediate+", "Debugging and applied problem-solving"),
    7: ("Advanced", "Complex technical scenarios"),
    8: ("Advanced+", "Architecture and optimization"),
    9: ("Expert", "Advanced trade-offs and complex problem-solving"),
    10: ("Expert+", "Senior-level technical reasoning and system-level scenarios"),
}

QUESTION_TYPES = (
    ("conceptual", "Conceptual"),
    ("application", "Application"),
    ("scenario", "Scenario"),
    ("problem_solving", "Problem solving"),
    ("role_specific", "Role specific"),
)

# Text limits applied to AI output before anything is stored.
MAX_SKILL_LENGTH = 80
MAX_TOPIC_LENGTH = 80
MAX_QUESTION_LENGTH = 1500
MAX_OPTION_LENGTH = 400
MAX_EXPLANATION_LENGTH = 1500
