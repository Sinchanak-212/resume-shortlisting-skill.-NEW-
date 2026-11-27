import re
from utils.llm import LLMClient
from models.schemas import ParsedJD
from config import logger, SKILL_SYNONYMS


class JDParserAgent:
    def __init__(self, llm_client: LLMClient):
        self.llm_client = llm_client

    def parse_jd(self, raw_jd_text: str) -> ParsedJD:
        if self.llm_client and self.llm_client.provider != "mock":
            try:
                return self.llm_client.query_json(
                    prompt=f"Parse this Job Description into JSON:\n\n{raw_jd_text}",
                    schema=ParsedJD,
                    system_instruction="Extract role_name, required_skills, preferred_skills, min_cgpa (10-point scale), and slots.",
                )
            except Exception as e:
                logger.warning(f"LLM JD parsing failed ({e}); falling back to local parser.")
        return self._parse_locally(raw_jd_text)

    def _parse_locally(self, raw_jd_text: str) -> ParsedJD:
        logger.info("Parsing Job Description locally (zero-API-key mode)...")
        lines = [l.strip() for l in raw_jd_text.splitlines() if l.strip()]

        role_match = re.search(r"(?:role|position|title|job title)\s*:\s*(.+)", raw_jd_text, re.I)
        if role_match:
            role_name = role_match.group(1).strip()[:80]
        elif lines:
            role_name = lines[0].split(":")[0].strip()[:60]
        else:
            role_name = "Software Engineer"

        slots_match = re.search(r"(?:slots|openings|positions|vacancies|headcount)\s*[:=-]?\s*(\d+)", raw_jd_text, re.I)
        slots = int(slots_match.group(1)) if slots_match else 5

        min_cgpa = 6.0
        cgpa_m = re.search(r"(?:min(?:imum)?\s*)?(?:cgpa|gpa)\s*[:=-]?\s*(\d+(?:\.\d+)?)", raw_jd_text, re.I)
        if cgpa_m:
            val = float(cgpa_m.group(1))
            min_cgpa = round(val * 2.5, 2) if val <= 4.0 else val
        else:
            pct_m = re.search(r"(?:min(?:imum)?\s*)?(?:percentage|aggregate|marks)\s*[:=-]?\s*(\d{2}(?:\.\d+)?)\s*%", raw_jd_text, re.I)
            if pct_m:
                min_cgpa = round(float(pct_m.group(1)) / 9.5, 2)

        req_block = raw_jd_text
        pref_block = ""
        pref_split = re.split(r"(?i)(?:preferred|nice to have|good to have|bonus|optional)\s*(?:skills|qualifications)?\s*:", raw_jd_text, maxsplit=1)
        if len(pref_split) == 2:
            req_block, pref_block = pref_split[0], pref_split[1]

        req_skills = self._extract_skills_from_block(req_block)
        pref_skills = [s for s in self._extract_skills_from_block(pref_block) if s not in req_skills]

        return ParsedJD(
            role_name=role_name,
            required_skills=req_skills,
            preferred_skills=pref_skills,
            min_cgpa=min_cgpa,
            slots=slots,
        )

    def _extract_skills_from_block(self, text: str) -> list[str]:
        found = []
        lower_text = text.lower()
        for canonical, synonyms in SKILL_SYNONYMS.items():
            for term in [canonical] + synonyms:
                if re.search(r"\b" + re.escape(term.lower()) + r"\b", lower_text):
                    if canonical not in found:
                        found.append(canonical)
                    break
        return found