from io import BytesIO
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

from docx import Document as DocxDocument
from pypdf import PdfReader

MAX_PDF_PAGES = 100
_MAX_XLSX_XML_BYTES = 20 * 1024 * 1024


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

    if ext == ".xlsx":
        return _extract_xlsx_text(content)

    raise ValueError(f"Unsupported extension: {extension}")


def _extract_xlsx_text(content: bytes) -> str:
    """Extract cell text across worksheets from an XLSX archive without external dependencies."""
    try:
        with zipfile.ZipFile(BytesIO(content)) as zf:
            names = set(zf.namelist())
            sheet_names = sorted(
                (n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)),
                key=lambda n: int(re.search(r"(\d+)\.xml$", n).group(1)),  # type: ignore[union-attr]
            )
            if not sheet_names:
                raise ValueError("XLSX workbook contains no readable worksheets.")

            shared_strings: list[str] = []
            if "xl/sharedStrings.xml" in names:
                info = zf.getinfo("xl/sharedStrings.xml")
                if info.file_size > _MAX_XLSX_XML_BYTES:
                    raise ValueError("XLSX shared strings exceed safe extraction size limits.")
                ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                for si in ss_root.iter():
                    if si.tag.endswith("}si") or si.tag == "si":
                        chunks = [
                            t.text or ""
                            for t in si.iter()
                            if (t.tag.endswith("}t") or t.tag == "t") and t.text
                        ]
                        shared_strings.append("".join(chunks))

            total_xml_bytes = 0
            lines: list[str] = []
            for idx, sheet_path in enumerate(sheet_names, start=1):
                info = zf.getinfo(sheet_path)
                total_xml_bytes += info.file_size
                if total_xml_bytes > _MAX_XLSX_XML_BYTES:
                    raise ValueError("XLSX worksheet content exceeds safe extraction size limits.")
                root = ET.fromstring(zf.read(sheet_path))
                sheet_rows: list[str] = []
                for row_el in root.iter():
                    if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                        continue
                    row_vals: list[str] = []
                    for cell in row_el:
                        if not (cell.tag.endswith("}c") or cell.tag == "c"):
                            continue
                        cell_type = cell.attrib.get("t", "")
                        val_text = ""
                        if cell_type == "inlineStr":
                            val_text = "".join(
                                node.text or ""
                                for node in cell.iter()
                                if (node.tag.endswith("}t") or node.tag == "t") and node.text
                            )
                        else:
                            v_el = next(
                                (child for child in cell if child.tag.endswith("}v") or child.tag == "v"),
                                None,
                            )
                            if v_el is not None and v_el.text is not None:
                                raw_val = v_el.text.strip()
                                if cell_type == "s":
                                    try:
                                        val_text = shared_strings[int(raw_val)]
                                    except (ValueError, IndexError):
                                        val_text = raw_val
                                else:
                                    val_text = raw_val
                        cleaned = val_text.strip()
                        if cleaned:
                            row_vals.append(cleaned)
                    if row_vals:
                        sheet_rows.append(" | ".join(row_vals))
                if sheet_rows:
                    if len(sheet_names) > 1:
                        lines.append(f"Sheet {idx}:")
                    lines.extend(sheet_rows)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Unable to read XLSX spreadsheet. The file may be corrupted or encrypted.") from exc

    text = normalize_whitespace("\n".join(lines))
    if not text:
        raise ValueError("No readable text could be extracted from the XLSX spreadsheet.")
    return text


def normalize_whitespace(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    collapsed = "\n".join(line for line in lines if line)
    return collapsed.strip()


def save_safe_upload(upload_dir: Path, safe_name: str, content: bytes) -> Path:
    upload_dir.mkdir(parents=True, exist_ok=True)
    target = upload_dir / safe_name
    target.write_bytes(content)
    return target
