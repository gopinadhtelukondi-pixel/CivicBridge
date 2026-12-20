"""Extract text from the supported CivicBridge document formats."""
import csv
import logging
import os
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pytesseract
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document

logger = logging.getLogger(__name__)

if os.getenv("TESSERACT_CMD"):
    pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]


def extract_text(file_path):
    path = Path(file_path)
    extension = path.suffix.lower()
    metadata = {"file_name": path.name, "file_path": str(path)}

    if extension == ".pdf":
        pages = PyPDFLoader(str(path)).load()
        if any(page.page_content.strip() for page in pages):
            return [
                Document(page_content=page.page_content, metadata={**metadata, **page.metadata})
                for page in pages
                if page.page_content.strip()
            ]

        # Use OCR only for scanned PDFs. Tesseract and Poppler must be installed.
        from pdf2image import convert_from_path

        images = convert_from_path(str(path))
        pages = []
        for index, image in enumerate(images):
            text = pytesseract.image_to_string(image)
            if text.strip():
                pages.append(Document(
                    page_content=text,
                    metadata={**metadata, "page": index}
                ))
        return pages

    if extension == ".docx":
        with zipfile.ZipFile(path) as archive:
            xml_content = archive.read("word/document.xml")
        root = ElementTree.fromstring(xml_content)
        word_namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paragraphs = []
        for paragraph in root.findall(".//w:p", word_namespace):
            paragraph_text = "".join(
                item.text or ""
                for item in paragraph.findall(".//w:t", word_namespace)
            ).strip()
            if paragraph_text:
                paragraphs.append(paragraph_text)
        text = "\n".join(paragraphs)
    elif extension == ".txt":
        text = path.read_text(encoding="utf-8-sig", errors="strict")
    elif extension == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            text = "\n".join(
                ", ".join(cell.strip() for cell in row)
                for row in csv.reader(csv_file)
            )
    else:
        raise ValueError("Unsupported document type")

    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if not text:
        return []
    return [Document(page_content=text, metadata=metadata)]
