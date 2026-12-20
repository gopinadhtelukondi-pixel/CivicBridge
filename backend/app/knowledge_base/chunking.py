'''
It is a LangChain text splitter that attempts to divide text using increasingly smaller separators.

Its usual separator order is:
1. Paragraph breaks (\n\n)
2. Line breaks (\n)
3. Spaces ( )
4. Individual characters (fallback)
It tries to preserve meaningful text boundaries.

IT Preserves the content 
'''



import logging
import os

from langchain_text_splitters import RecursiveCharacterTextSplitter

logger = logging.getLogger(__name__)

def split_documents(documents):
    try:
        # Initialize text splitter
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=int(os.getenv("CHUNK_SIZE", "1000")),
            chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "200")),
            length_function=len,
            separators=["\n\n", "\n", " ", ""]
        )
        # Split documents into chunks
        chunks = text_splitter.split_documents(documents)
        logger.info("Successfully created %d chunks",len(chunks))
        return chunks
    except Exception:
        logger.exception("Document chunking failed")
        return []
