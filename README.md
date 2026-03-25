# ATS Resume Tailor

Generate ATS-optimized, keyword-matched resumes tailored to any job description.

## Features

- **AI-powered tailoring** — Uses GPT to analyze job descriptions and rewrite resume sections for maximum keyword match
- **Section-wise pipeline** — Each resume section is processed independently (zero truncation)
- **ATS match score** — Shows keyword match percentage with matched vs missing keywords
- **PDF & DOCX export** — Clean, ATS-friendly formatting
- **PDF upload** — Extract text from uploaded PDF resumes
- **Streamlit UI** — Simple two-column interface

## How It Works

1. Paste your base resume (or upload a PDF)
2. Paste the target job description
3. AI extracts ATS keywords, then rewrites each section individually
4. Download your tailored resume as PDF or DOCX

## Run Locally

```bash
git clone https://github.com/YOUR_USERNAME/ats-resume-tailor.git
cd ats-resume-tailor
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Enter your OpenAI API key in the sidebar.

## Tech Stack

- Python, Streamlit
- OpenAI GPT-4o-mini
- python-docx, fpdf2, pdfplumber
