"""Core logic for ATS resume tailoring using OpenAI.

Architecture: Chunked section-wise generation pipeline.
Each LLM call produces ~500-1000 tokens max → zero truncation risk.

Pipeline:
  1. Extract keywords from JD                    (~500 tok output)
  2. Parse resume into structured sections        (~1000 tok output)
  3. Rewrite summary                              (~200 tok output)
  4. Rewrite skills                               (~300 tok output)
  5. Rewrite EACH experience entry individually   (~300 tok output each)
  6. Rewrite education                            (~300 tok output)
  7. Rewrite certifications                       (~200 tok output)
  8. Merge all results locally (no LLM needed)
"""

import json
import re
from dataclasses import dataclass

from openai import OpenAI

MODEL = "gpt-4o-mini"


@dataclass
class ResumeData:
    name: str
    email: str
    phone: str
    location: str
    summary: str
    skills: list[str]
    experience: list[dict]
    education: list[dict]
    certifications: list[str]


# ── Low-level helper ─────────────────────────────────────────────────────────

def _call_gpt(client: OpenAI, system: str, user: str, max_tokens: int = 1024) -> dict:
    """Single small GPT call → parsed JSON dict. Max ~1k tokens output."""
    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=max_tokens,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    text = response.choices[0].message.content
    # Strip markdown fences if present
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if m:
        text = m.group(1)
    return json.loads(text.strip())


def _kw_block(keywords: dict) -> str:
    """Format keywords as a compact string for prompts."""
    parts = []
    for key in ("hard_skills", "soft_skills", "action_verbs"):
        items = keywords.get(key, [])
        if items:
            label = key.replace("_", " ").title()
            parts.append(f"{label}: {', '.join(items)}")
    return "\n".join(parts)


# ── Step 1: Keyword extraction ───────────────────────────────────────────────

def extract_keywords(job_description: str, client: OpenAI) -> dict:
    """Extract ATS keywords from JD. Output ~500 tokens."""
    return _call_gpt(
        client,
        system="You are an ATS keyword analyst. Respond with valid JSON only.",
        user=f"""Extract ATS keywords from this job description.

Return JSON:
{{"hard_skills": [...], "soft_skills": [...], "job_titles": [...], "certifications": [...], "action_verbs": [...]}}

Job Description:
{job_description}""",
        max_tokens=1024,
    )


# ── Step 2: Parse resume into sections ───────────────────────────────────────

def _parse_resume_sections(base_resume: str, client: OpenAI) -> dict:
    """Parse raw resume text into structured sections. Output ~1500 tokens."""
    return _call_gpt(
        client,
        system=(
            "You are a resume parser. Respond with valid JSON. "
            "Extract EVERY piece of information. Do NOT skip anything."
        ),
        user=f"""Parse this resume into structured sections. Extract EVERYTHING.

Return JSON:
{{
  "name": "Full Name",
  "email": "email",
  "phone": "phone",
  "location": "location",
  "summary": "existing summary or empty string",
  "skills": ["skill1", "skill2", ...],
  "experience": [
    {{"title": "Job Title", "company": "Company", "dates": "dates", "bullets": ["b1", "b2", ...]}}
  ],
  "education": [
    {{"degree": "Degree", "school": "School", "dates": "dates"}}
  ],
  "certifications": ["cert1", "cert2"]
}}

RESUME:
{base_resume}""",
        max_tokens=4096,
    )


# ── Step 3: Rewrite summary (~200 tok output) ───────────────────────────────

def _rewrite_summary(
    original_summary: str, skills: list, job_description: str, keywords: dict, client: OpenAI
) -> str:
    """Rewrite the professional summary. Output ~200 tokens."""
    result = _call_gpt(
        client,
        system="You are an ATS resume writer. Respond with valid JSON.",
        user=f"""Write a 2-3 sentence professional summary tailored to this job.
Use keywords naturally. Keep it truthful based on the original.

Return JSON: {{"summary": "the tailored summary"}}

Original summary: {original_summary}
Key skills: {', '.join(skills[:15])}
Keywords: {_kw_block(keywords)}
Job Description (first 500 chars): {job_description[:500]}""",
        max_tokens=512,
    )
    return result.get("summary", original_summary)


# ── Step 4: Rewrite skills (~300 tok output) ─────────────────────────────────

def _rewrite_skills(
    original_skills: list, job_description: str, keywords: dict, client: OpenAI
) -> list:
    """Optimize skills list for ATS. Output ~300 tokens."""
    result = _call_gpt(
        client,
        system="You are an ATS resume writer. Respond with valid JSON.",
        user=f"""Optimize this skills list for the job description.
Rules:
- Keep ALL original skills
- Add relevant skills from the job keywords that the person likely has
- Put most relevant skills first
- Do NOT fabricate obscure skills

Return JSON: {{"skills": ["skill1", "skill2", ...]}}

Original skills: {json.dumps(original_skills)}
Job keywords: {_kw_block(keywords)}
Job Description (first 500 chars): {job_description[:500]}""",
        max_tokens=512,
    )
    return result.get("skills", original_skills)


# ── Step 5: Rewrite ONE experience entry (~300 tok output) ───────────────────

def _rewrite_single_experience(
    exp: dict, job_description: str, keywords: dict, client: OpenAI
) -> dict:
    """Rewrite a single experience entry. Output ~300-500 tokens."""
    bullets_text = "\n".join(f"- {b}" for b in exp.get("bullets", []))
    result = _call_gpt(
        client,
        system="You are an ATS resume writer. Respond with valid JSON.",
        user=f"""Rewrite ONLY this single experience entry for ATS optimization.

Rules:
- Keep the same job title, company, and dates
- Rewrite each bullet to incorporate relevant keywords naturally
- Keep ALL bullets — return the SAME NUMBER of bullets as the input
- Keep under 120 words per bullet
- Use strong action verbs
- Keep truthful — only reword, do not fabricate

Return JSON:
{{"title": "...", "company": "...", "dates": "...", "bullets": ["...", "..."]}}

EXPERIENCE ENTRY:
Title: {exp.get('title', '')}
Company: {exp.get('company', '')}
Dates: {exp.get('dates', '')}
Bullets:
{bullets_text}

KEYWORDS: {_kw_block(keywords)}
Job (first 300 chars): {job_description[:300]}""",
        max_tokens=1024,
    )
    # Fallback: preserve original if LLM drops fields
    return {
        "title": result.get("title", exp.get("title", "")),
        "company": result.get("company", exp.get("company", "")),
        "dates": result.get("dates", exp.get("dates", "")),
        "bullets": result.get("bullets", exp.get("bullets", [])),
    }


# ── Step 6: Rewrite education (~300 tok output) ──────────────────────────────

def _rewrite_education(
    education: list, job_description: str, keywords: dict, client: OpenAI
) -> list:
    """Rewrite education entries. Output ~300 tokens."""
    if not education:
        return []
    result = _call_gpt(
        client,
        system="You are an ATS resume writer. Respond with valid JSON.",
        user=f"""Optimize these education entries for ATS. Keep ALL entries. Keep truthful.

Return JSON: {{"education": [{{"degree": "...", "school": "...", "dates": "..."}}]}}

Education: {json.dumps(education)}
Keywords: {_kw_block(keywords)}""",
        max_tokens=512,
    )
    return result.get("education", education)


# ── Step 7: Rewrite certifications (~200 tok output) ─────────────────────────

def _rewrite_certifications(
    certifications: list, keywords: dict, client: OpenAI
) -> list:
    """Optimize certifications. Output ~200 tokens."""
    if not certifications:
        return []
    result = _call_gpt(
        client,
        system="You are an ATS resume writer. Respond with valid JSON.",
        user=f"""Optimize these certifications for ATS. Keep ALL of them. Keep truthful.

Return JSON: {{"certifications": ["cert1", "cert2"]}}

Certifications: {json.dumps(certifications)}
Relevant keywords: {_kw_block(keywords)}""",
        max_tokens=512,
    )
    return result.get("certifications", certifications)


# ── Main pipeline ────────────────────────────────────────────────────────────

def tailor_resume(
    base_resume: str,
    job_description: str,
    keywords: dict,
    client: OpenAI,
    on_status=None,
) -> ResumeData:
    """Tailor resume using chunked section-wise pipeline.

    Each LLM call is tiny (~500-1000 tok) → ZERO truncation risk.

    Args:
        on_status: Optional callback(message: str) for UI progress.
    """

    def _status(msg):
        if on_status:
            on_status(msg)

    # Step 2: Parse resume into structured sections
    _status("Parsing resume into sections...")
    parsed = _parse_resume_sections(base_resume, client)

    # Step 3: Rewrite summary
    _status("Rewriting professional summary...")
    summary = _rewrite_summary(
        parsed.get("summary", ""),
        parsed.get("skills", []),
        job_description,
        keywords,
        client,
    )

    # Step 4: Rewrite skills
    _status("Optimizing skills for ATS...")
    skills = _rewrite_skills(
        parsed.get("skills", []), job_description, keywords, client
    )

    # Step 5: Rewrite each experience entry INDIVIDUALLY
    raw_experiences = parsed.get("experience", [])
    total_exp = len(raw_experiences)
    tailored_experiences = []

    for i, exp in enumerate(raw_experiences):
        _status(f"Rewriting experience {i + 1}/{total_exp}: {exp.get('title', 'Unknown')}...")
        tailored_exp = _rewrite_single_experience(exp, job_description, keywords, client)
        tailored_experiences.append(tailored_exp)

    # Step 6: Rewrite education
    _status("Optimizing education...")
    education = _rewrite_education(
        parsed.get("education", []), job_description, keywords, client
    )

    # Step 7: Rewrite certifications
    _status("Optimizing certifications...")
    certifications = _rewrite_certifications(
        parsed.get("certifications", []), keywords, client
    )

    # Step 8: Merge everything locally — no LLM needed
    return ResumeData(
        name=parsed.get("name", ""),
        email=parsed.get("email", ""),
        phone=parsed.get("phone", ""),
        location=parsed.get("location", ""),
        summary=summary,
        skills=skills,
        experience=tailored_experiences,
        education=education,
        certifications=certifications,
    )


# ── Scoring ──────────────────────────────────────────────────────────────────

def compute_match_score(resume_data: ResumeData, keywords: dict) -> dict:
    """Compute keyword match score between tailored resume and job keywords."""
    resume_text = " ".join(
        [
            resume_data.summary,
            " ".join(resume_data.skills),
            " ".join(
                b
                for exp in resume_data.experience
                for b in exp.get("bullets", [])
            ),
        ]
    ).lower()

    hard_skills = keywords.get("hard_skills", [])
    matched_hard = [s for s in hard_skills if s.lower() in resume_text]

    soft_skills = keywords.get("soft_skills", [])
    matched_soft = [s for s in soft_skills if s.lower() in resume_text]

    all_keywords = hard_skills + soft_skills
    all_matched = matched_hard + matched_soft
    score = (len(all_matched) / len(all_keywords) * 100) if all_keywords else 0

    return {
        "score": round(score, 1),
        "matched_hard_skills": matched_hard,
        "missing_hard_skills": [s for s in hard_skills if s not in matched_hard],
        "matched_soft_skills": matched_soft,
        "missing_soft_skills": [s for s in soft_skills if s not in matched_soft],
    }
