'''
Which embedding model should we use?
I recommend:
sentence-transformers/all-MiniLM-L6-v2

Recommended starting model
384-dimensional embeddings · Lightweight · Runs locally

Why this model?
- Free to use.
- No API key required.
- Lightweight compared with larger embedding models.
- Works well for initial semantic-search experiments.
'''


import logging
import os
from functools import lru_cache

# Embeddings run locally after the model is cached. Avoid Hub metadata checks on
# every startup/query so CivicBridge works in offline or firewalled environments.
# Set HF_HUB_OFFLINE=0 once when a fresh environment needs to download the model.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from langchain_huggingface import HuggingFaceEmbeddings
logger = logging.getLogger(__name__)
# Embedding model name
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
@lru_cache(maxsize=1)
def get_embedding_model():
    try:
        # Initialize Hugging Face embedding model
        embedding_model = HuggingFaceEmbeddings(
            model_name=MODEL_NAME,
            model_kwargs={
                "device": "cpu"  #	Runs the model using CPU
            },
            encode_kwargs={
                "normalize_embeddings": True #	Normalizes generated vectors
            }
        )
        logger.info("Embedding model initialized successfully")
        return embedding_model
    except Exception:
        logger.exception("Failed to initialize embedding model")
        raise
