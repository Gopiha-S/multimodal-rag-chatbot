"""
PDF generation service. Generates a document from a text prompt.
ChatGPT (OpenAI) writes the content, and ReportLab renders the actual PDF file.
"""
import uuid
from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

from config import settings
from services.openai_service import get_client
from services.gemini_client import generate_content_with_retry


class PDFGenerationError(Exception):
    pass


def generate_pdf(prompt: str) -> str:
    """
    Generates a PDF document locally. Calls Gemini (or ChatGPT as fallback) to author content
    from the prompt, then compiles it to a PDF using ReportLab.
    """
    content = None
    errors = []

    # 1. Try Gemini first
    if settings.gemini_api_key:
        try:
            system_prompt = (
                "You are a professional content writer and RAG assistant. "
                "Write a detailed, informative report or study guide based on the user's prompt. "
                "Use clear structure, clean formatting (plain paragraphs and sections), and "
                "avoid markdown formatting symbols (like double asterisks or hash symbols). "
                "Format section titles as plain uppercase lines."
            )
            full_prompt = f"{system_prompt}\n\nWrite a detailed guide/document about: {prompt}"
            response = generate_content_with_retry(
                model=settings.gemini_pdf_model,
                contents=full_prompt
            )
            content = response.text
            if not content:
                raise ValueError("Gemini returned empty content.")
            print(f"[pdf_gen_service] Generated PDF content via Gemini ({settings.gemini_pdf_model})")
        except Exception as e:
            err_msg = f"Gemini failed: {e}"
            print(f"[pdf_gen_service] {err_msg}")
            errors.append(err_msg)

    # 2. Try OpenAI as fallback
    if not content:
        try:
            openai_client = get_client()
            response = openai_client.chat.completions.create(
                model=settings.openai_chat_model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a professional content writer and RAG assistant. "
                            "Write a detailed, informative report or study guide based on the user's prompt. "
                            "Use clear structure, clean formatting (plain paragraphs and sections), and "
                            "avoid markdown formatting symbols (like double asterisks or hash symbols). "
                            "Format section titles as plain uppercase lines."
                        ),
                    },
                    {"role": "user", "content": f"Write a detailed guide/document about: {prompt}"},
                ],
            )
            content = response.choices[0].message.content
            if not content:
                raise ValueError("ChatGPT returned empty content.")
            print("[pdf_gen_service] Generated PDF content via ChatGPT")
        except Exception as e:
            err_msg = f"ChatGPT failed: {e}"
            print(f"[pdf_gen_service] {err_msg}")
            errors.append(err_msg)

    if not content:
        raise PDFGenerationError(f"Failed to generate PDF content: {'; '.join(errors)}")

    # 2. Render content to PDF via ReportLab
    try:
        filename = f"{uuid.uuid4()}.pdf"
        dest_path = settings.generated_dir / filename

        doc = SimpleDocTemplate(str(dest_path), pagesize=letter)
        styles = getSampleStyleSheet()
        story = []

        lines = content.split("\n")
        for line in lines:
            line = line.strip()
            if not line:
                story.append(Spacer(1, 6))
                continue

            # Detect plain uppercase section titles
            if len(line) < 100 and line.isupper() and not line.endswith("."):
                story.append(Paragraph(line, styles["Heading2"]))
                story.append(Spacer(1, 8))
            else:
                story.append(Paragraph(line, styles["Normal"]))
                story.append(Spacer(1, 10))

        doc.build(story)
        return str(dest_path)
    except Exception as e:
        raise PDFGenerationError(f"Failed to build PDF document: {e}")