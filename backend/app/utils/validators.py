from pathlib import Path
from typing import Iterable

ALLOWED_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".pdf", ".docx", ".xlsx"}


def validate_upload_file(filename: str, size_bytes: int, max_size_bytes: int) -> str:
    if not filename or not filename.strip():
        raise ValueError("Uploaded file must have a valid filename.")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise ValueError(f"Unsupported file type '{ext or 'unknown'}'. Allowed types: {allowed}.")

    if size_bytes <= 0:
        raise ValueError("Uploaded file is empty.")
    if size_bytes > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise ValueError(f"File exceeds the {max_mb:.1f} MB size limit.")

    return ext


def sanitize_filename(filename: str) -> str:
    name = Path(filename).name
    safe = "".join(ch if ch.isalnum() or ch in {".", "-", "_"} else "_" for ch in name)
    return safe[:180] or "upload.txt"


def unique_nonempty(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = item.strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            result.append(cleaned)
    return result
