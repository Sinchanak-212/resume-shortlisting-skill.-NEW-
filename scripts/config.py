import os
import logging
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

SKILL_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = Path(os.getenv("SHORTLIST_OUTPUT_DIR", Path.cwd() / "shortlist_reports"))
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler()]
)

logger = logging.getLogger("ResumeShortlistingSkill")

SKILL_SYNONYMS = {
    "react": ["react.js", "reactjs", "react js"],
    "node": ["node.js", "nodejs", "node js"],
    "python": ["py", "python3", "python 3"],
    "javascript": ["js", "javascript", "ecmascript"],
    "typescript": ["ts", "typescript"],
    "mongodb": ["mongo", "mongodb"],
    "postgresql": ["postgres", "postgresql", "psql"],
    "mysql": ["mysql", "my sql"],
    "git": ["git", "github", "gitlab"],
    "redux": ["redux", "redux-toolkit", "redux toolkit"],
    "docker": ["docker", "dockerfile", "containerization"],
    "aws": ["aws", "amazon web services"],
    "gcp": ["gcp", "google cloud platform", "google cloud"],
    "kubernetes": ["k8s", "kubernetes"],
    "html": ["html", "html5"],
    "css": ["css", "css3"],
    "fastapi": ["fastapi", "fast api"],
    "flask": ["flask"],
    "django": ["django"],
    "pytorch": ["pytorch", "torch"],
    "tensorflow": ["tensorflow", "tf"],
    "scikit-learn": ["scikit-learn", "sklearn"],
    "sql": ["sql", "sqlite", "tsql", "pl/sql"],
    "java": ["java", "core java"],
    "c++": ["c++", "cpp"],
}

ENABLE_COLLEGE_BONUS = True

SCORE_WEIGHTS = {
    "required_skills": 45,
    "preferred_skills": 15,
    "experience": 10,
    "projects": 10,
    "cgpa": 10,
    "certifications": 5,
    "education": 5,
}
