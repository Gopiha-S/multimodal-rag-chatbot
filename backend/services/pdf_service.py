"""
PDF text extraction via local pypdf parser.
Extracted text is then chunked and embedded with the text embedder
for retrieval.
"""
from pypdf import PdfReader


def extract_pdf_text(pdf_path: str) -> str:
    """
    Extracts all text content locally from a PDF using pypdf.
    """
    reader = PdfReader(pdf_path)
    text = ""
    for page in reader.pages:
        extracted = page.extract_text()
        if extracted:
            text += extracted + "\n"
    return text