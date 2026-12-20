'''
For CivicBridge, logging will be useful when:
- PDF extraction fails.
- Embeddings generation fails.
- ChromaDB insertion fails.
- API requests fail.
- RAG retrieval returns unexpected results.


One important distinction: Logging is not the same as error handling.
- try-except handles errors.
- logger records information about errors.

'''
from pathlib import Path
import logging

from langchain_community.document_loaders import PyPDFLoader

# Logger
logger = logging.getLogger(__name__)

# Backend directory
BASE_DIR = Path(__file__).resolve().parents[2]

# Knowledge base directory
DOCUMENTS_DIR = BASE_DIR / "knowledge_documents"


def load_documents(category=None):
    documents = []
    # Select directory
    if category:
        search_dir = (DOCUMENTS_DIR / category).resolve()

        # Prevent accessing folders outside knowledge_documents
        if not search_dir.is_relative_to(DOCUMENTS_DIR.resolve()):
            raise ValueError("Invalid document category")
    else:
        search_dir = DOCUMENTS_DIR

    if not search_dir.exists():
        logger.warning("Knowledge base directory not found: %s", search_dir)
        return documents

    # Find PDF files
    pdf_files = list(search_dir.rglob("*.pdf"))

    for file_path in pdf_files:
        try:
            # Load PDF using LangChain
            loader = PyPDFLoader(str(file_path))
            # Extract page-wise documents
            pages = loader.load()
            for page in pages:
                # Add CivicBridge metadata
                page.metadata.update({
                    "file_name": file_path.name,
                    "file_path": str(file_path),
                    "category": file_path.parent.name,
                    "file_type": "pdf",
                    "approval_status": "approved"
                })
                documents.append(page)
        except Exception:
            logger.exception("Failed to load PDF: %s", file_path)

    return documents
