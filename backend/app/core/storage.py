"""Local development file storage with path traversal protection."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
UPLOAD_DIRECTORY = Path(os.getenv("UPLOAD_DIRECTORY", "uploads"))
UPLOAD_DIR = (
    (BACKEND_DIR / UPLOAD_DIRECTORY).resolve()
    if not UPLOAD_DIRECTORY.is_absolute()
    else UPLOAD_DIRECTORY.resolve()
)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def resolve_stored_file(file_path: str) -> Path:
    path = Path(file_path).resolve()
    if not path.is_relative_to(UPLOAD_DIR):
        raise ValueError("Stored document path is outside the configured upload directory.")
    return path
