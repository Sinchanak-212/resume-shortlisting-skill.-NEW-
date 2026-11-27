import os
import argparse
import sys
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from dotenv import load_dotenv

sys.path.append(str(Path(__file__).resolve().parent))

from config import logger, REPORTS_DIR
from utils.llm import LLMClient
from agents.parser import PDFParserAgent
from agents.ocr import OCRFallbackAgent
from agents.extractor import ResumeExtractorAgent
from agents.grade_normalizer import GradeNormalizerAgent
from agents.skill_extractor import SkillExtractionAgent
from agents.jd_parser import JDParserAgent
from agents.matcher import MatchingAgent
from agents.scoring import ScoringAgent
from agents.confidence import ConfidenceAgent
from agents.explanation import ExplanationAgent
from agents.ranker import RankingAgent
from models.schemas import MatchResult, ParsedJD
from jd_defaults import DEFAULT_JDS


def build_pipeline_agents() -> dict:
    llm_client = LLMClient()
    ocr_agent = OCRFallbackAgent()
    skill_extractor = SkillExtractionAgent()
    return {
        "parser_agent": PDFParserAgent(ocr_agent),
        "extractor_agent": ResumeExtractorAgent(llm_client),
        "normalizer_agent": GradeNormalizerAgent(),
        "skill_extractor": skill_extractor,
        "matcher": MatchingAgent(skill_extractor),
        "scoring_agent": ScoringAgent(),
        "confidence_agent": ConfidenceAgent(),
        "explanation_agent": ExplanationAgent(llm_client),
        "ranker_agent": RankingAgent(),
    }


def process_resumes(resumes_dir: str, parsed_jd: ParsedJD, limit: int = -1, output_dir: Path = REPORTS_DIR) -> tuple:
    resumes_path = Path(resumes_dir)
    if not resumes_path.exists():
        raise FileNotFoundError(f"Resumes directory not found: {resumes_dir}")
    pdf_files = sorted(resumes_path.glob("*.pdf"))
    if not pdf_files:
        raise ValueError(f"No PDF files found in directory: {resumes_dir}")
    if limit > 0:
        pdf_files = pdf_files[:limit]

    agents = build_pipeline_agents()
    parse_lock = threading.Lock()

    def _process_one(pdf_file: Path) -> MatchResult:
        t0 = time.perf_counter()
        candidate_name = pdf_file.stem
        try:
            with parse_lock:
                raw_text, parse_status, parse_reason = agents["parser_agent"].parse_pdf(str(pdf_file))
            if parse_status == "Failed" or not raw_text.strip():
                return MatchResult(candidate_name=candidate_name, resume_file=pdf_file.name, role_name=parsed_jd.role_name, score=0.0, parse_quality="Failed", confidence="Low", normalized_cgpa=0.0, explanation=["PDF text extraction failed.", "OCR failed to recover legible text.", "Manual CV review recommended."])

            parsed_resume = agents["extractor_agent"].extract_resume_info(raw_text)
            cand_name = parsed_resume.name or candidate_name
            normalized_cgpa, _ = agents["normalizer_agent"].normalize(parsed_resume, raw_text)
            quality, confidence = agents["confidence_agent"].evaluate_quality_and_confidence(parsed_resume, parse_status, parse_reason)

            if quality == "Failed":
                return MatchResult(candidate_name=cand_name, resume_file=pdf_file.name, role_name=parsed_jd.role_name, score=0.0, parse_quality="Failed", confidence="Low", normalized_cgpa=normalized_cgpa, explanation=["Missing candidate identifier (Name/Email).", "Insufficient structured text for scoring.", "Manual CV review recommended."])

            enriched_skills = agents["skill_extractor"].extract_and_enrich_skills(parsed_resume.skills, raw_text, parsed_resume.projects, parsed_resume.experience or parsed_resume.internships)
            skill_matches = agents["matcher"].match_candidate_to_jd(enriched_skills, parsed_jd)
            score, breakdown_str = agents["scoring_agent"].calculate_score(parsed_resume, normalized_cgpa, skill_matches, parsed_jd)
            explanation_bullets = agents["explanation_agent"].generate_explanation(parsed_resume, parsed_jd, skill_matches, score, normalized_cgpa, confidence)

            logger.info(f"Processed {pdf_file.name} in {time.perf_counter() - t0:.1f}s")
            return MatchResult(candidate_name=cand_name, resume_file=pdf_file.name, role_name=parsed_jd.role_name, score=score, parse_quality=quality, confidence=confidence, normalized_cgpa=normalized_cgpa, score_breakdown=breakdown_str, email=parsed_resume.email, college=parsed_resume.college, degree=parsed_resume.degree, branch=parsed_resume.branch, github=parsed_resume.github, linkedin=parsed_resume.linkedin, skills_extracted=[s["skill"] for s in enriched_skills], skills_matched=skill_matches, explanation=explanation_bullets)
        except Exception as e:
            logger.error(f"Pipeline error for {pdf_file.name}: {e}")
            return MatchResult(candidate_name=candidate_name, resume_file=pdf_file.name, role_name=parsed_jd.role_name, score=0.0, parse_quality="Failed", confidence="Low", normalized_cgpa=0.0, explanation=[f"Pipeline error: {str(e)}", "Manual CV review recommended.", "Check input PDF integrity."])

    workers = max(1, int(os.getenv("MAX_WORKERS", "3")))
    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_process_one, f) for f in pdf_files]
        for fut in as_completed(futures):
            results.append(fut.result())

    ranked = agents["ranker_agent"].rank_and_allocate_slots(results, parsed_jd)
    reports = agents["ranker_agent"].export_reports(ranked, parsed_jd, output_dir=output_dir)
    return ranked, reports


def main():
    parser = argparse.ArgumentParser(description="Local Resume Shortlisting Skill CLI")
    parser.add_argument("--resumes_dir", type=str, required=True)
    jd_group = parser.add_mutually_exclusive_group(required=True)
    jd_group.add_argument("--role_type", type=str, choices=list(DEFAULT_JDS.keys()))
    jd_group.add_argument("--jd_text_file", type=str)
    jd_group.add_argument("--jd_text", type=str)
    parser.add_argument("--slots", type=int, default=None)
    parser.add_argument("--min_cgpa", type=float, default=None)
    parser.add_argument("--limit", type=int, default=-1)
    parser.add_argument("--output_dir", type=str, default=str(REPORTS_DIR))
    args = parser.parse_args()
    load_dotenv()

    if args.role_type:
        parsed_jd = DEFAULT_JDS[args.role_type]
    else:
        raw_jd = Path(args.jd_text_file).read_text(encoding="utf-8") if args.jd_text_file else args.jd_text
        parsed_jd = JDParserAgent(LLMClient()).parse_jd(raw_jd)

    if args.slots is not None:
        parsed_jd.slots = args.slots
    if args.min_cgpa is not None:
        parsed_jd.min_cgpa = args.min_cgpa

    ranked, reports = process_resumes(args.resumes_dir, parsed_jd, limit=args.limit, output_dir=Path(args.output_dir))
    print("\n" + "=" * 80)
    print(f" SHORTLIST LEADERBOARD: {parsed_jd.role_name} (Slots: {parsed_jd.slots} | Min CGPA: {parsed_jd.min_cgpa})")
    print("=" * 80)
    for idx, c in enumerate(ranked, 1):
        status = "SHORTLISTED" if c.is_shortlisted else ("RESERVE" if c.is_reserve else "FAILED")
        print(f"#{idx:<3} | {c.candidate_name[:24]:<24} | {c.score:>6.2f}/100 | CGPA: {c.normalized_cgpa:>4.2f} | {status}")
    print("=" * 80)
    for k, v in reports.items():
        print(f"  - {k}: {v}")


if __name__ == "__main__":
    main()