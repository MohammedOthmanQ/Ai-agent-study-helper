"""
ai/file_parser.py — Extract plain text from uploaded study files.
Supports: PDF, DOCX, PPTX, TXT
"""

import os


def extract_text(filepath: str, file_type: str) -> str:
    """
    Extract text content from a file.

    Args:
        filepath:  absolute path to the saved file
        file_type: 'pdf' | 'docx' | 'pptx' | 'txt'

    Returns:
        Extracted text string (empty string on failure).
    """
    try:
        if file_type == "pdf":
            return _extract_pdf(filepath)
        elif file_type == "docx":
            return _extract_docx(filepath)
        elif file_type == "pptx":
            return _extract_pptx(filepath)
        elif file_type == "txt":
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        else:
            return ""
    except Exception as e:
        print(f"[FileParser] Error extracting {filepath}: {e}")
        return ""


def _extract_pdf(filepath: str) -> str:
    import pdfplumber
    text_parts = []
    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                text_parts.append(t)
    return "\n\n".join(text_parts)


def _extract_docx(filepath: str) -> str:
    from docx import Document
    doc = Document(filepath)
    parts = []
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text)
    # Also grab table content
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                parts.append(row_text)
    return "\n".join(parts)


def _extract_pptx(filepath: str) -> str:
    from pptx import Presentation
    prs = Presentation(filepath)
    parts = []
    for slide_num, slide in enumerate(prs.slides, 1):
        slide_texts = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                slide_texts.append(shape.text.strip())
        if slide_texts:
            parts.append(f"[Slide {slide_num}]\n" + "\n".join(slide_texts))
    return "\n\n".join(parts)


def get_file_type(filename: str) -> str | None:
    """Return lowercase extension without dot, or None if unsupported."""
    ext = os.path.splitext(filename)[1].lower().lstrip(".")
    return ext if ext in {"pdf", "docx", "pptx", "txt"} else None
