import re
from typing import List
from utils.llm import LLMClient
from models.schemas import ParsedResume, ProjectDetail, ExperienceDetail
from config import logger, SKILL_SYNONYMS


class ResumeExtractorAgent:
    def __init__(self, llm_client: LLMClient):
        self.llm_client = llm_client

    def extract_resume_info(self, raw_text: str) -> ParsedResume:
        if self.llm_client and self.llm_client.provider != "mock":
            logger.info("Extracting structured info via configured LLM provider...")
            system_instruction = (
                "You are an expert AI Resume Parser. Read unstructured resume text "
                "and extract information into structured JSON. Do not guess; leave missing fields null or empty."
            )
            prompt = (
                "Parse the following resume text into JSON:\n\n"
                f"--- RAW RESUME TEXT ---\n{raw_text}\n--- END OF RAW RESUME TEXT ---\n"
            )
            try:
                parsed = self.llm_client.query_json(
                    prompt=prompt,
                    schema=ParsedResume,
                    system_instruction=system_instruction,
                )
                logger.info(f"Extracted resume details for: {parsed.name or 'Unknown'}")
                return parsed
            except Exception as e:
                logger.warning(f"LLM extraction failed ({e}); falling back to local deterministic parser.")

        return self._extract_locally(raw_text)

    def _extract_locally(self, raw_text: str) -> ParsedResume:
        logger.info("Running local zero-API-key resume extraction...")
        lines = [line.strip() for line in raw_text.splitlines() if line.strip()]

        email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw_text)
        email = email_match.group(0) if email_match else None

        phone_match = re.search(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{3}\)?[\s-]?)?\d{3}[\s-]?\d{4}", raw_text)
        phone = phone_match.group(0).strip() if phone_match else None

        github_match = re.search(r"https?://(?:www\.)?github\.com/[A-Za-z0-9_-]+", raw_text, re.I)
        linkedin_match = re.search(r"https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+", raw_text, re.I)

        name = None
        for line in lines[:8]:
            if line.startswith("---") or "@" in line or "http" in line.lower():
                continue
            if re.search(r"\d{4,}", line):
                continue
            cleaned = re.sub(r"^(?:name|candidate)\s*[:|-]?\s*", "", line, flags=re.I)
            cleaned = re.sub(r"[^A-Za-z\s.]", "", cleaned).strip()
            if 2 <= len(cleaned.split()) <= 4 and len(cleaned) >= 4:
                name = cleaned.title()
                break

        degree_match = re.search(
            r"\b(B\.?Tech|B\.?E\.?|M\.?Tech|M\.?E\.?|B\.?Sc|M\.?Sc|BCA|MCA|B\.?S\.?|M\.?S\.?|Bachelor|Master)[^\n,;]*",
            raw_text,
            re.I,
        )
        degree = degree_match.group(0).strip()[:80] if degree_match else None

        branch_match = re.search(
            r"\b(Computer Science|Information Technology|Artificial Intelligence|Data Science|Electronics|Software Engineering|CSE|ISE|ECE|AI\s*&\s*DS)\b",
            raw_text,
            re.I,
        )
        branch = branch_match.group(0).strip() if branch_match else None

        college_match = re.search(
            r"([A-Z][A-Za-z\s&.,'-]+(?:University|Institute of Technology|College of Engineering|Academy|School of Engineering))",
            raw_text,
        )
        college = college_match.group(1).strip()[:100] if college_match else None

        cgpa = None
        cgpa_m = re.search(r"(?:cgpa|sgpa)\s*(?:of|is|:|-)?\s*(\d{1,2}\.\d{1,2})", raw_text, re.I)
        if cgpa_m:
            cgpa = float(cgpa_m.group(1))

        gpa = None
        gpa_m = re.search(r"\bgpa\s*(?:of|is|:|-)?\s*([0-4]\.\d{1,2})(?:\s*/\s*[45])?", raw_text, re.I)
        if gpa_m:
            gpa = float(gpa_m.group(1))

        found_skills = set()
        lower_text = raw_text.lower()
        for canonical, synonyms in SKILL_SYNONYMS.items():
            for term in [canonical] + synonyms:
                if re.search(r"\b" + re.escape(term.lower()) + r"\b", lower_text):
                    found_skills.add(canonical)
                    break

        skills_sec = self._extract_section(raw_text, ["skills", "technical skills", "technologies", "tech stack"])
        if skills_sec:
            tokens = re.split(r"[,|/\n:]+", skills_sec)
            for tok in tokens:
                clean_tok = tok.strip(" -*\t")
                if 2 <= len(clean_tok) <= 28 and len(clean_tok.split()) <= 3:
                    found_skills.add(clean_tok)

        projects: List[ProjectDetail] = []
        proj_sec = self._extract_section(raw_text, ["projects", "academic projects", "personal projects", "key projects"])
        if proj_sec:
            proj_lines = [l.strip(" -*\t") for l in proj_sec.splitlines() if len(l.strip()) > 6]
            for i in range(0, min(len(proj_lines), 8), 2):
                title = proj_lines[i][:90]
                desc = proj_lines[i + 1][:220] if i + 1 < len(proj_lines) else title
                projects.append(ProjectDetail(title=title, description=desc))

        internships: List[ExperienceDetail] = []
        experience: List[ExperienceDetail] = []
        exp_sec = self._extract_section(raw_text, ["experience", "work experience", "internships", "internship", "employment"])
        if exp_sec:
            exp_lines = [l.strip(" -*\t") for l in exp_sec.splitlines() if len(l.strip()) > 5]
            for line in exp_lines[:6]:
                if any(k in line.lower() for k in ["intern", "engineer", "developer", "analyst", "research", "associate"]):
                    detail = ExperienceDetail(company="Organization", role=line[:80], duration="Listed")
                    if "intern" in line.lower():
                        internships.append(detail)
                    else:
                        experience.append(detail)

        certifications: List[str] = []
        cert_sec = self._extract_section(raw_text, ["certifications", "certificates", "courses", "achievements"])
        if cert_sec:
            for line in cert_sec.splitlines():
                c = line.strip(" -*\t")
                if 4 <= len(c) <= 100:
                    certifications.append(c)

        return ParsedResume(
            name=name,
            email=email,
            phone=phone,
            college=college,
            degree=degree,
            branch=branch,
            cgpa=cgpa,
            gpa=gpa,
            skills=sorted(found_skills),
            projects=projects[:5],
            internships=internships[:4],
            experience=experience[:4],
            certifications=certifications[:5],
            github=github_match.group(0) if github_match else None,
            linkedin=linkedin_match.group(0) if linkedin_match else None,
        )

    def _extract_section(self, text: str, headers: List[str]) -> str:
        pattern = r"(?im)^(?:#+\s*)?(?:" + "|".join(re.escape(h) for h in headers) + r")\s*:?\s*$"
        match = re.search(pattern, text)
        if not match:
            return ""
        start = match.end()
        next_header = re.search(
            r"(?im)^(?:#+\s*)?(?:education|experience|work experience|internships|projects|skills|technical skills|certifications|achievements|summary|objective|publications|--- COLUMN)\b.*$",
            text[start:],
        )
        end = start + next_header.start() if next_header else min(len(text), start + 1800)
        return text[start:end].strip()