"""Export tailored resume to PDF and DOCX formats."""

import io

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from fpdf import FPDF

from resume_tailor import ResumeData


def export_docx(data: ResumeData) -> io.BytesIO:
    """Generate a clean ATS-friendly DOCX resume."""
    doc = Document()

    # Set default font
    style = doc.styles["Normal"]
    font = style.font
    font.name = "Calibri"
    font.size = Pt(11)
    font.color.rgb = RGBColor(0x33, 0x33, 0x33)

    # Name header
    name_para = doc.add_paragraph()
    name_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    name_run = name_para.add_run(data.name)
    name_run.bold = True
    name_run.font.size = Pt(22)
    name_run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x2E)

    # Contact info
    contact_parts = [p for p in [data.email, data.phone, data.location] if p]
    if contact_parts:
        contact_para = doc.add_paragraph()
        contact_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        contact_run = contact_para.add_run(" | ".join(contact_parts))
        contact_run.font.size = Pt(10)
        contact_run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    def add_section_heading(text: str):
        para = doc.add_paragraph()
        para.space_before = Pt(12)
        para.space_after = Pt(4)
        run = para.add_run(text.upper())
        run.bold = True
        run.font.size = Pt(12)
        run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x2E)
        # Add bottom border via paragraph formatting
        pf = para.paragraph_format
        pf.space_after = Pt(2)

    # Summary
    if data.summary:
        add_section_heading("Professional Summary")
        summary_para = doc.add_paragraph(data.summary)
        summary_para.paragraph_format.space_after = Pt(6)

    # Skills
    if data.skills:
        add_section_heading("Skills")
        skills_para = doc.add_paragraph(" • ".join(data.skills))
        skills_para.paragraph_format.space_after = Pt(6)

    # Experience
    if data.experience:
        add_section_heading("Professional Experience")
        for exp in data.experience:
            # Title and company
            title_para = doc.add_paragraph()
            title_para.space_before = Pt(6)
            title_run = title_para.add_run(f"{exp.get('title', '')}")
            title_run.bold = True
            title_run.font.size = Pt(11)
            title_para.add_run(f"  |  {exp.get('company', '')}")

            # Dates
            if exp.get("dates"):
                dates_para = doc.add_paragraph()
                dates_run = dates_para.add_run(exp["dates"])
                dates_run.font.size = Pt(10)
                dates_run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

            # Bullets
            for bullet in exp.get("bullets", []):
                bullet_para = doc.add_paragraph(bullet, style="List Bullet")
                bullet_para.paragraph_format.space_after = Pt(2)

    # Education
    if data.education:
        add_section_heading("Education")
        for edu in data.education:
            edu_para = doc.add_paragraph()
            edu_run = edu_para.add_run(edu.get("degree", ""))
            edu_run.bold = True
            edu_para.add_run(f"  |  {edu.get('school', '')}")
            if edu.get("dates"):
                edu_para.add_run(f"  |  {edu['dates']}")

    # Certifications
    if data.certifications:
        add_section_heading("Certifications")
        for cert in data.certifications:
            doc.add_paragraph(cert, style="List Bullet")

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


_UNICODE_REPLACEMENTS = {
    "\u2013": "-",   # en-dash
    "\u2014": "-",   # em-dash
    "\u2018": "'",   # left single quote
    "\u2019": "'",   # right single quote
    "\u201c": '"',   # left double quote
    "\u201d": '"',   # right double quote
    "\u2022": "-",   # bullet
    "\u2026": "...", # ellipsis
    "\u00a0": " ",   # non-breaking space
    "\u200b": "",    # zero-width space
}


def _sanitize_for_pdf(text: str) -> str:
    """Replace Unicode characters that Helvetica cannot render with ASCII equivalents."""
    for char, replacement in _UNICODE_REPLACEMENTS.items():
        text = text.replace(char, replacement)
    # Catch any remaining non-latin1 characters
    text = text.encode("latin-1", errors="replace").decode("latin-1")
    return text


class ATSResumePDF(FPDF):
    """Custom PDF class for ATS-friendly resume generation."""

    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=20)

    def cell(self, *args, **kwargs):
        if args:
            args = list(args)
            for i, a in enumerate(args):
                if isinstance(a, str):
                    args[i] = _sanitize_for_pdf(a)
        for k, v in kwargs.items():
            if isinstance(v, str):
                kwargs[k] = _sanitize_for_pdf(v)
        return super().cell(*args, **kwargs)

    def multi_cell(self, *args, **kwargs):
        if args:
            args = list(args)
            for i, a in enumerate(args):
                if isinstance(a, str):
                    args[i] = _sanitize_for_pdf(a)
        for k, v in kwargs.items():
            if isinstance(v, str):
                kwargs[k] = _sanitize_for_pdf(v)
        return super().multi_cell(*args, **kwargs)

    def section_heading(self, text: str):
        self.set_font("Helvetica", "B", 12)
        self.set_text_color(26, 26, 46)
        self.cell(0, 8, text.upper(), new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(26, 26, 46)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(3)

    def body_text(self, text: str):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(51, 51, 51)
        self.multi_cell(0, 5, text)
        self.ln(2)

    def bullet_point(self, text: str):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(51, 51, 51)
        self.cell(5, 5, "-")
        self.multi_cell(0, 5, f" {text}")
        self.ln(1)


def export_pdf(data: ResumeData) -> io.BytesIO:
    """Generate a clean ATS-friendly PDF resume."""
    pdf = ATSResumePDF()
    pdf.add_page()
    pdf.set_margins(20, 15, 20)

    # Name
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(26, 26, 46)
    pdf.cell(0, 10, data.name, align="C", new_x="LMARGIN", new_y="NEXT")

    # Contact
    contact_parts = [p for p in [data.email, data.phone, data.location] if p]
    if contact_parts:
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(
            0, 6, " | ".join(contact_parts), align="C", new_x="LMARGIN", new_y="NEXT"
        )
    pdf.ln(4)

    # Summary
    if data.summary:
        pdf.section_heading("Professional Summary")
        pdf.body_text(data.summary)

    # Skills
    if data.skills:
        pdf.section_heading("Skills")
        pdf.body_text("  |  ".join(data.skills))

    # Experience
    if data.experience:
        pdf.section_heading("Professional Experience")
        for exp in data.experience:
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(51, 51, 51)
            pdf.cell(0, 6, exp.get("title", ""), new_x="LMARGIN", new_y="NEXT")

            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(80, 80, 80)
            company_line = exp.get("company", "")
            if exp.get("dates"):
                company_line += f"  |  {exp['dates']}"
            pdf.cell(0, 5, company_line, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)

            for bullet in exp.get("bullets", []):
                pdf.bullet_point(bullet)
            pdf.ln(2)

    # Education
    if data.education:
        pdf.section_heading("Education")
        for edu in data.education:
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(51, 51, 51)
            line = edu.get("degree", "")
            pdf.cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 10)
            school_line = edu.get("school", "")
            if edu.get("dates"):
                school_line += f"  |  {edu['dates']}"
            pdf.cell(0, 5, school_line, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(3)

    # Certifications
    if data.certifications:
        pdf.section_heading("Certifications")
        for cert in data.certifications:
            pdf.bullet_point(cert)

    buf = io.BytesIO()
    pdf.output(buf)
    buf.seek(0)
    return buf
