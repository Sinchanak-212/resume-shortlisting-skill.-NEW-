---
name: resume-shortlisting-engine
description: Local, privacy-preserving resume parser, semantic skill matcher, and explainable candidate ranker. Evaluates single-column, multi-column, and scanned PDF resumes against a job description completely on the user's machine with zero external API keys required.
---

# Resume Shortlisting Engine Skill

## Overview
Runs a local multi-stage resume screening pipeline on a folder of PDF resumes against a Job Description (JD). All resume parsing, OCR fallback, grade normalization, semantic skill matching (all-MiniLM-L6-v2), weighted scoring, and report generation execute 100% locally on the user's machine - candidate PII is never sent to external APIs.

## Prerequisites & Local Setup
1. Install Python dependencies:
   pip install -r requirements.txt
2. Download the small spaCy English model:
   python -m spacy download en_core_web_sm
- Zero API keys required: Runs offline deterministically and semantically by default. (If GEMINI_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY is set, LLM extraction and explanations activate automatically.)

## How to Run
- Using a Job Description file:
  python scripts/main.py --resumes_dir "/path/to/resumes" --jd_text_file "/path/to/jd.txt" --output_dir "./shortlist_reports"
- Passing raw Job Description text:
  python scripts/main.py --resumes_dir "/path/to/resumes" --jd_text "Backend Engineer: Python, FastAPI, PostgreSQL, Docker. Min CGPA 7.0. Slots: 3" --output_dir "./shortlist_reports"
- Using a built-in preset role (backend_developer, ml_engineer, frontend_developer, data_analyst, fullstack_developer):
  python scripts/main.py --resumes_dir "/path/to/resumes" --role_type backend_developer --slots 5 --output_dir "./shortlist_reports"

## Outputs & Presentation Rules
Generates <role>_report.md, <role>_report.json, <role>_report.csv, and <role>_parse_quality_report.csv in --output_dir.
After running:
1. Read <role>_report.json or <role>_report.md.
2. Present a summary table of Rank, Candidate Name, Score (/100), Normalized CGPA, Status (Shortlisted / Reserve / Failed Parse), and Key Matched & Missing Skills.
3. Flag any Failed Parse or Low confidence resumes for manual review.
4. Consult references/scoring_methodology.md when explaining scoring weights or CGPA normalization.
