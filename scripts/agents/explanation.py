from typing import List
from utils.llm import LLMClient
from models.schemas import ParsedResume, ParsedJD, SkillMatchDetail
from config import logger


class ExplanationAgent:
    def __init__(self, llm_client: LLMClient):
        self.llm_client = llm_client

    def generate_explanation(self, parsed_resume: ParsedResume, parsed_jd: ParsedJD, skill_matches: List[SkillMatchDetail], score: float, normalized_cgpa: float, confidence: str) -> List[str]:
        matched_req = [m for m in skill_matches if m.match_type != "none" and m.skill in parsed_jd.required_skills]
        matched_pref = [m for m in skill_matches if m.match_type != "none" and m.skill in parsed_jd.preferred_skills]
        req_missing = [m.skill for m in skill_matches if m.match_type == "none" and m.skill in parsed_jd.required_skills]
        pref_missing = [m.skill for m in skill_matches if m.match_type == "none" and m.skill in parsed_jd.preferred_skills]

        if self.llm_client and self.llm_client.provider != "mock":
            try:
                prompt = f"Candidate: {parsed_resume.name or 'Unknown'} | Role: {parsed_jd.role_name} | Score: {score}/100 | CGPA: {normalized_cgpa:.2f} (Min: {parsed_jd.min_cgpa:.2f}) | Matched: {[m.skill for m in matched_req]} | Missing: {req_missing}"
                raw = self.llm_client.query(prompt, system_instruction="Output EXACTLY THREE plain bullet points: 1. Strengths, 2. Missing skills, 3. CGPA & fit.")
                bullets = [l.strip().lstrip("*- ").strip() for l in raw.splitlines() if l.strip()]
                if len(bullets) >= 3:
                    return bullets[:3]
            except Exception as e:
                logger.warning(f"LLM explanation failed ({e}); using deterministic explanation.")

        matched_summary = ", ".join([f"{m.skill} ({m.match_type})" for m in (matched_req + matched_pref)[:5]]) or "general technical background"
        exp_total = len(parsed_resume.experience) + len(parsed_resume.internships)
        bullet1 = f"Strengths: Scored {score:.1f}/100 with {len(matched_req)}/{len(parsed_jd.required_skills)} required skills matched ({matched_summary}), {len(parsed_resume.projects)} project(s), and {exp_total} experience/internship entry(s)."

        gap_parts = []
        if req_missing:
            gap_parts.append(f"missing required skills: {', '.join(req_missing)}")
        if pref_missing:
            gap_parts.append(f"missing preferred skills: {', '.join(pref_missing[:4])}")
        bullet2 = f"Skill Gaps: {'; '.join(gap_parts).capitalize()}." if gap_parts else "Skill Gaps: All required and preferred JD skills are covered."

        cgpa_status = "meets" if normalized_cgpa >= parsed_jd.min_cgpa else "falls below"
        bullet3 = f"Academic & Parse Fit: Normalized CGPA {normalized_cgpa:.2f}/10 {cgpa_status} the {parsed_jd.min_cgpa:.2f} threshold (parse confidence: {confidence})."
        return [bullet1, bullet2, bullet3]
