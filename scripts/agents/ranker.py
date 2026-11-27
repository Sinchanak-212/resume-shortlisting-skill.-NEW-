import re
import csv
import json
from pathlib import Path
from typing import List, Optional
from models.schemas import MatchResult, ParsedJD
from config import REPORTS_DIR


def _sanitize_slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower().strip())
    return re.sub(r"_+", "_", slug).strip("_") or "role"


class RankingAgent:
    def rank_and_allocate_slots(self, candidates: List[MatchResult], parsed_jd: ParsedJD) -> List[MatchResult]:
        valid = [c for c in candidates if c.parse_quality != "Failed"]
        failed = [c for c in candidates if c.parse_quality == "Failed"]
        valid.sort(key=lambda c: c.score, reverse=True)

        shortlisted_count = 0
        for cand in valid:
            if shortlisted_count < parsed_jd.slots and cand.score > 0 and cand.normalized_cgpa >= parsed_jd.min_cgpa:
                cand.is_shortlisted = True
                cand.is_reserve = False
                shortlisted_count += 1
            else:
                cand.is_shortlisted = False
                cand.is_reserve = True

        for cand in failed:
            cand.is_shortlisted = False
            cand.is_reserve = False
            cand.score = 0.0

        return valid + failed

    def export_reports(self, ranked_candidates: List[MatchResult], parsed_jd: ParsedJD, prefix: str = "", output_dir: Optional[Path] = None) -> dict:
        out_dir = Path(output_dir) if output_dir else REPORTS_DIR
        out_dir.mkdir(parents=True, exist_ok=True)
        role_slug = f"{prefix}_{_sanitize_slug(parsed_jd.role_name)}" if prefix else _sanitize_slug(parsed_jd.role_name)

        csv_path = out_dir / f"{role_slug}_report.csv"
        json_path = out_dir / f"{role_slug}_report.json"
        md_path = out_dir / f"{role_slug}_report.md"
        quality_path = out_dir / f"{role_slug}_parse_quality_report.csv"

        with open(csv_path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Candidate Name", "Resume File", "Score", "Parse Quality", "Confidence", "CGPA", "Status", "Reasoning"])
            for c in ranked_candidates:
                status = "Shortlisted" if c.is_shortlisted else ("Reserve" if c.is_reserve else "Failed Parse")
                writer.writerow([c.candidate_name, c.resume_file, c.score, c.parse_quality, c.confidence, f"{c.normalized_cgpa:.2f}", status, " | ".join(c.explanation)])

        with open(json_path, mode="w", encoding="utf-8") as f:
            json.dump({"role_name": parsed_jd.role_name, "slots": parsed_jd.slots, "min_cgpa_required": parsed_jd.min_cgpa, "candidates": [c.model_dump() for c in ranked_candidates]}, f, indent=2)

        with open(md_path, mode="w", encoding="utf-8") as f:
            f.write(f"# Candidate Shortlisting Report: {parsed_jd.role_name}\n\n- **Available Slots**: {parsed_jd.slots}\n- **Minimum CGPA**: {parsed_jd.min_cgpa:.2f}\n- **Evaluated**: {len(ranked_candidates)}\n\n")
            for c in ranked_candidates:
                status = "Shortlisted" if c.is_shortlisted else ("Reserve" if c.is_reserve else "Failed Parse")
                f.write(f"### {c.candidate_name} ({status}) - {c.score:.2f}/100\n- **File**: `{c.resume_file}` | **CGPA**: {c.normalized_cgpa:.2f} | **Quality**: {c.parse_quality} ({c.confidence})\n")
                for b in c.explanation:
                    f.write(f"  - {b}\n")
                f.write("\n")

        with open(quality_path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Resume File", "Candidate Name", "Parse Quality", "Confidence"])
            for c in ranked_candidates:
                writer.writerow([c.resume_file, c.candidate_name, c.parse_quality, c.confidence])

        return {"csv": str(csv_path), "json": str(json_path), "markdown": str(md_path), "quality_report": str(quality_path)}