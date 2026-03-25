"""ATS Resume Tailor — Streamlit UI."""

import os

import pdfplumber
import streamlit as st
from openai import OpenAI

from export import export_docx, export_pdf
from resume_tailor import compute_match_score, extract_keywords, tailor_resume

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(page_title="ATS Resume Tailor", page_icon="📄", layout="wide")

st.markdown(
    """
    <style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1a1a2e;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        font-size: 1rem;
        color: #666;
        margin-bottom: 2rem;
    }
    .score-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1.5rem;
        border-radius: 12px;
        text-align: center;
        margin-bottom: 1rem;
    }
    .score-number {
        font-size: 3rem;
        font-weight: 800;
    }
    .keyword-tag-matched {
        display: inline-block;
        background: #d4edda;
        color: #155724;
        padding: 3px 10px;
        border-radius: 15px;
        margin: 2px;
        font-size: 0.85rem;
    }
    .keyword-tag-missing {
        display: inline-block;
        background: #f8d7da;
        color: #721c24;
        padding: 3px 10px;
        border-radius: 15px;
        margin: 2px;
        font-size: 0.85rem;
    }
    </style>
""",
    unsafe_allow_html=True,
)

st.markdown('<div class="main-header">ATS Resume Tailor</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-header">Generate ATS-optimized, keyword-matched resumes tailored to any job description</div>',
    unsafe_allow_html=True,
)

# ── Sidebar — API Key ───────────────────────────────────────────────────────
with st.sidebar:
    st.header("Settings")
    api_key = st.text_input(
        "OpenAI API Key",
        type="password",
        value=os.environ.get("OPENAI_API_KEY", ""),
        help="Get your key at platform.openai.com/api-keys",
    )
    st.divider()
    st.markdown("**How it works**")
    st.markdown(
        """
    1. Paste your base resume (or upload PDF)
    2. Paste the target job description
    3. AI extracts keywords & tailors your resume
    4. Download as PDF or DOCX
    """
    )
    st.divider()
    st.caption("Powered by OpenAI GPT")

# ── Main layout ──────────────────────────────────────────────────────────────
col1, col2 = st.columns(2)

with col1:
    st.subheader("Your Base Resume")
    uploaded_file = st.file_uploader(
        "Upload PDF resume (optional)", type=["pdf"], key="resume_upload"
    )

    resume_text = ""
    if uploaded_file:
        with pdfplumber.open(uploaded_file) as pdf:
            resume_text = "\n".join(
                page.extract_text() or "" for page in pdf.pages
            )

    base_resume = st.text_area(
        "Or paste your resume text below:",
        value=resume_text,
        height=400,
        placeholder="Paste your full resume here including contact info, experience, education, skills...",
    )

with col2:
    st.subheader("Target Job Description")
    job_description = st.text_area(
        "Paste the full job posting:",
        height=400,
        placeholder="Paste the complete job description here...",
    )

# ── Generate button ──────────────────────────────────────────────────────────
st.divider()

if st.button("🚀 Tailor My Resume", type="primary", use_container_width=True):
    if not api_key:
        st.error("Please enter your OpenAI API key in the sidebar.")
    elif not base_resume.strip():
        st.error("Please provide your base resume.")
    elif not job_description.strip():
        st.error("Please provide the target job description.")
    else:
        client = OpenAI(api_key=api_key)

        with st.status("Tailoring your resume...", expanded=True) as status:
            # Step 1: Extract keywords
            st.write("Analyzing job description for ATS keywords...")
            try:
                keywords = extract_keywords(job_description, client)
            except Exception as e:
                st.error(f"Failed to extract keywords: {e}")
                st.stop()

            st.write(
                f"Found {len(keywords.get('hard_skills', []))} hard skills, "
                f"{len(keywords.get('soft_skills', []))} soft skills"
            )

            # Step 2: Tailor resume (split into multiple focused LLM calls)
            try:
                tailored = tailor_resume(
                    base_resume,
                    job_description,
                    keywords,
                    client,
                    on_status=lambda msg: st.write(msg),
                )
            except Exception as e:
                st.error(f"Failed to tailor resume: {e}")
                st.stop()

            # Step 3: Compute score
            st.write("Computing ATS match score...")
            match_result = compute_match_score(tailored, keywords)

            status.update(label="Resume tailored successfully!", state="complete")

        # ── Results ──────────────────────────────────────────────────────
        st.divider()
        st.subheader("Results")

        res_col1, res_col2 = st.columns([1, 2])

        with res_col1:
            # Score card
            score = match_result["score"]
            color = "#28a745" if score >= 70 else "#ffc107" if score >= 50 else "#dc3545"
            st.markdown(
                f"""
                <div class="score-card">
                    <div style="font-size: 0.9rem; opacity: 0.9;">ATS Match Score</div>
                    <div class="score-number" style="color: {color};">{score}%</div>
                </div>
            """,
                unsafe_allow_html=True,
            )

            # Keyword breakdown
            st.markdown("**Matched Keywords**")
            for kw in match_result["matched_hard_skills"] + match_result["matched_soft_skills"]:
                st.markdown(
                    f'<span class="keyword-tag-matched">{kw}</span>',
                    unsafe_allow_html=True,
                )

            if match_result["missing_hard_skills"] or match_result["missing_soft_skills"]:
                st.markdown("**Missing Keywords**")
                for kw in match_result["missing_hard_skills"] + match_result["missing_soft_skills"]:
                    st.markdown(
                        f'<span class="keyword-tag-missing">{kw}</span>',
                        unsafe_allow_html=True,
                    )

        with res_col2:
            # Preview
            st.markdown("**Tailored Resume Preview**")
            preview = f"## {tailored.name}\n"
            contact = " | ".join(
                p for p in [tailored.email, tailored.phone, tailored.location] if p
            )
            if contact:
                preview += f"*{contact}*\n\n"
            if tailored.summary:
                preview += f"### Professional Summary\n{tailored.summary}\n\n"
            if tailored.skills:
                preview += f"### Skills\n{' • '.join(tailored.skills)}\n\n"
            if tailored.experience:
                preview += "### Experience\n"
                for exp in tailored.experience:
                    preview += f"**{exp.get('title', '')}** at {exp.get('company', '')}  \n"
                    preview += f"*{exp.get('dates', '')}*\n"
                    for b in exp.get("bullets", []):
                        preview += f"- {b}\n"
                    preview += "\n"
            if tailored.education:
                preview += "### Education\n"
                for edu in tailored.education:
                    preview += f"**{edu.get('degree', '')}** — {edu.get('school', '')}"
                    if edu.get("dates"):
                        preview += f" ({edu['dates']})"
                    preview += "\n"
                preview += "\n"
            if tailored.certifications:
                preview += "### Certifications\n"
                for cert in tailored.certifications:
                    preview += f"- {cert}\n"

            st.markdown(preview)

        # ── Download buttons ─────────────────────────────────────────────
        st.divider()
        dl_col1, dl_col2, _ = st.columns([1, 1, 2])

        with dl_col1:
            docx_buf = export_docx(tailored)
            st.download_button(
                label="📥 Download DOCX",
                data=docx_buf,
                file_name="tailored_resume.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                use_container_width=True,
            )

        with dl_col2:
            pdf_buf = export_pdf(tailored)
            st.download_button(
                label="📥 Download PDF",
                data=pdf_buf,
                file_name="tailored_resume.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
