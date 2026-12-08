from io import BytesIO
from pathlib import Path
import re

from docx import Document as DocxDocument
from pypdf import PdfReader

MAX_PDF_PAGES = 100


def extract_text_from_bytes(content: bytes, extension: str) -> str:
    ext = extension.lower()
    if ext in {".txt", ".md", ".csv", ".json"}:
        for encoding in ("utf-8", "utf-16", "latin-1"):
            try:
                text = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ValueError("Unable to decode text file encoding.")
        return normalize_whitespace(text)

    if ext == ".pdf":
        try:
            reader = PdfReader(BytesIO(content))
            if len(reader.pages) > MAX_PDF_PAGES:
                raise ValueError(f"PDF exceeds the {MAX_PDF_PAGES}-page limit.")
            pages = [page.extract_text() or "" for page in reader.pages]
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("Unable to read PDF file. The file may be corrupted or encrypted.") from exc
        text = normalize_whitespace("\n\n".join(pages))
        if not text:
            raise ValueError("No readable text could be extracted from the PDF.")
        return text

    if ext == ".docx":
        try:
            doc = DocxDocument(BytesIO(content))
            paragraphs = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
        except Exception as exc:
            raise ValueError("Unable to read DOCX file. The file appears to be corrupted.") from exc
        text = normalize_whitespace("\n".join(paragraphs))
        if not text:
            raise ValueError("No readable text could be extracted from the DOCX document.")
        return text

    raise ValueError(f"Unsupported extension: {extension}")


def normalize_whitespace(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    collapsed = "\n".join(line for line in lines if line)
    return collapsed.strip()


def save_safe_upload(upload_dir: Path, safe_name: str, content: bytes) -> Path:
    upload_dir.mkdir(parents=True, exist_ok=True)
    target = upload_dir / safe_name
    target.write_bytes(content)
    return target
