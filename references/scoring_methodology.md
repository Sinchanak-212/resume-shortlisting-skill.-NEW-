# Resume Shortlisting Scoring & Ranking Methodology

## 1. Weighted 100-Point Scoring Rubric
- **Required Skills Match (45 pts):** 4-tier matching (Exact = 1.0, Synonym = 1.0, Whole-String-Gated Fuzzy >= 80% = ratio * confidence, Semantic Cosine Similarity >= 0.70 = similarity * confidence). If `preferred_skills` is empty, all 15 preferred points roll into Required Skills (60 pts max).
- **Preferred Skills Match (15 pts):** Same 4-tier matching across nice-to-have skills.
- **Projects (10 pts):** 1 project = 6 pts; 2+ projects = 10 pts.
- **Experience & Internships (10 pts):** 1 role/internship = 6 pts; 2+ = 10 pts.
- **Academic CGPA Alignment (10 pts):** Normalized to a 10-point scale (`percentage / 9.5`, `4-pt GPA * 2.5`, `5-pt GPA * 2.0`). Meeting or exceeding `min_cgpa` awards 10 pts; below `min_cgpa` scales proportionally `(cgpa / min_cgpa) * 10`. Unknown grades score 0.0.
- **Certifications (5 pts):** 1 certification = 3 pts; 2+ = 5 pts.
- **Education Context (5 pts):** Base 3 pts; 5 pts for CS/IT/AI/Data Science degrees or recognized Tier-1 engineering institutions.

## 2. Slot Allocation & Reserve Rules
1. Candidates with `parse_quality == "Failed"` receive `0.0` and are flagged for manual review.
2. Valid candidates are sorted by total score descending.
3. Top candidates up to `slots` who satisfy `normalized_cgpa >= min_cgpa` and `score > 0` are marked **Shortlisted**. Candidates failing the CGPA floor move to **Reserve** and the next qualifying candidate backfills the slot.