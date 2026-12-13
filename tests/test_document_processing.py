
from pathlib import Path
from unittest.mock import patch, MagicMock

from docx import Document as DocxDocument

from app.document_processing import (
    extract_document_text,
    extract_pdf,
    extract_docx,
)


def test_extract_docx_success(tmp_path):
    """Test successful text extraction from a DOCX file."""
    file_path = tmp_path / "test_document.docx"

    document = DocxDocument()
    document.add_heading("SmartCampus AI", level=1)
    document.add_paragraph("This is a test document.")
    document.add_paragraph("Document processing test.")
    document.save(file_path)

    result = extract_docx(file_path)

    assert result.success is True
    assert "SmartCampus AI" in result.text
    assert "This is a test document." in result.text
    assert result.warnings == []


def test_extract_docx_with_table(tmp_path):
    """Test extraction of table content from a DOCX file."""
    file_path = tmp_path / "table_document.docx"

    document = DocxDocument()
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Name"
    table.cell(0, 1).text = "Student"
    document.save(file_path)

    result = extract_docx(file_path)

    assert result.success is True
    assert "Name" in result.text
    assert "Student" in result.text


def test_extract_docx_invalid_file(tmp_path):
    """Test extraction from an invalid DOCX file."""
    file_path = tmp_path / "invalid.docx"
    file_path.write_text("This is not a valid DOCX file.")

    result = extract_docx(file_path)

    assert result.success is False
    assert len(result.warnings) > 0


def test_extract_pdf_success():
    """Test PDF extraction using a mocked PDF reader."""
    mock_page = MagicMock()
    mock_page.extract_text.return_value = "SmartCampus AI PDF content"

    mock_reader = MagicMock()
    mock_reader.is_encrypted = False
    mock_reader.pages = [mock_page]

    with patch("app.document_processing.PdfReader", return_value=mock_reader):
        result = extract_pdf("test.pdf")

    assert result.success is True
    assert "SmartCampus AI PDF content" in result.text
    assert result.page_count == 1
    assert result.warnings == []


def test_extract_pdf_empty():
    """Test PDF extraction when no text is available."""
    mock_page = MagicMock()
    mock_page.extract_text.return_value = ""

    mock_reader = MagicMock()
    mock_reader.is_encrypted = False
    mock_reader.pages = [mock_page]

    with patch("app.document_processing.PdfReader", return_value=mock_reader):
        result = extract_pdf("empty.pdf")

    assert result.success is False
    assert result.page_count == 1
    assert len(result.warnings) > 0


def test_extract_unsupported_format():
    """Test handling of unsupported file formats."""
    result = extract_document_text("document.txt")

    assert result.success is False
    assert "Unsupported file format" in result.warnings[0]


def test_extract_document_text_docx(tmp_path):
    """Test automatic format detection for DOCX files."""
    file_path = tmp_path / "automatic_test.docx"

    document = DocxDocument()
    document.add_paragraph("Automatic extraction test.")
    document.save(file_path)

    result = extract_document_text(file_path)

    assert result.success is True
    assert "Automatic extraction test." in result.text


def test_extract_document_text_pdf():
    """Test automatic format detection for PDF files."""
    mock_page = MagicMock()
    mock_page.extract_text.return_value = "Automatic PDF extraction"

    mock_reader = MagicMock()
    mock_reader.is_encrypted = False
    mock_reader.pages = [mock_page]

    with patch("app.document_processing.PdfReader", return_value=mock_reader):
        result = extract_document_text("automatic_test.pdf")

    assert result.success is True
    assert "Automatic PDF extraction" in result.text
