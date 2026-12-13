
from dataclasses import dataclass, field
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader


@dataclass
class ExtractionResult:
    text: str
    page_count: int = 0
    warnings: list[str] = field(default_factory=list)

    @property
    def success(self) -> bool:
        return bool(self.text.strip())


def extract_pdf(file_path: str | Path) -> ExtractionResult:
    """Extract text from a PDF file."""
    warnings = []
    extracted_pages = []

    try:
        reader = PdfReader(str(file_path))

        if reader.is_encrypted:
            try:
                if not reader.decrypt(""):
                    return ExtractionResult(
                        text="",
                        warnings=["PDF is encrypted and cannot be read."]
                    )
            except Exception:
                return ExtractionResult(
                    text="",
                    warnings=["PDF is encrypted and cannot be read."]
                )

        for page_number, page in enumerate(reader.pages, start=1):
            try:
                page_text = page.extract_text() or ""

                if page_text.strip():
                    extracted_pages.append(page_text.strip())
                else:
                    warnings.append(
                        f"Page {page_number}: no extractable text found. "
                        "The page may contain scanned images."
                    )

            except Exception as exc:
                warnings.append(
                    f"Page {page_number}: extraction failed ({exc})."
                )

        text = "\n\n".join(extracted_pages)

        if not text.strip():
            warnings.append(
                "No text could be extracted from this PDF."
            )

        return ExtractionResult(
            text=text,
            page_count=len(reader.pages),
            warnings=warnings
        )

    except Exception as exc:
        return ExtractionResult(
            text="",
            warnings=[f"Unable to read PDF: {exc}"]
        )


def extract_docx(file_path: str | Path) -> ExtractionResult:
    """Extract paragraphs and tables from a DOCX file."""
    warnings = []

    try:
        document = DocxDocument(str(file_path))
        sections = []

        for paragraph in document.paragraphs:
            content = paragraph.text.strip()

            if not content:
                continue

            style_name = paragraph.style.name if paragraph.style else ""

            if style_name.startswith("Heading"):
                sections.append(f"\n## {content}\n")
            else:
                sections.append(content)

        for table in document.tables:
            for row in table.rows:
                cells = [
                    cell.text.strip().replace("\n", " ")
                    for cell in row.cells
                ]
                sections.append(" | ".join(cells))

        text = "\n".join(sections).strip()

        if not text:
            warnings.append(
                "No text could be extracted from this DOCX file."
            )

        return ExtractionResult(
            text=text,
            warnings=warnings
        )

    except Exception as exc:
        return ExtractionResult(
            text="",
            warnings=[f"Unable to read DOCX: {exc}"]
        )


def extract_document_text(file_path: str | Path) -> ExtractionResult:
    """Choose the extraction method based on the file extension."""
    extension = Path(file_path).suffix.lower()

    if extension == ".pdf":
        return extract_pdf(file_path)

    if extension == ".docx":
        return extract_docx(file_path)

    return ExtractionResult(
        text="",
        warnings=[f"Unsupported file format: {extension or 'unknown'}"]
    )
