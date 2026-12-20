"""Private Supabase Storage integration with a local development fallback."""
import logging
import mimetypes
import os
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from dotenv import load_dotenv

logger = logging.getLogger(__name__)
BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(dotenv_path=BACKEND_DIR / ".env", override=False)

UPLOAD_DIRECTORY = Path(os.getenv("UPLOAD_DIRECTORY", "uploads"))
UPLOAD_DIR = (
    (BACKEND_DIR / UPLOAD_DIRECTORY).resolve()
    if not UPLOAD_DIRECTORY.is_absolute()
    else UPLOAD_DIRECTORY.resolve()
)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
SUPABASE_STORAGE_BUCKET = os.getenv("SUPABASE_STORAGE_BUCKET", "civicbridge-documents").strip()


class StorageError(Exception):
    """Storage is unavailable or an object operation failed."""


class StoredObjectNotFound(StorageError):
    """The requested document is missing from its configured storage backend."""


def _remote_storage_enabled():
    if bool(SUPABASE_URL) != bool(SUPABASE_SERVICE_ROLE_KEY):
        raise StorageError("Supabase Storage requires both SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
    return bool(SUPABASE_URL)


def _get_supabase_client():
    if not _remote_storage_enabled():
        raise StorageError("Supabase Storage is not configured.")
    if not SUPABASE_STORAGE_BUCKET:
        raise StorageError("SUPABASE_STORAGE_BUCKET is not configured.")
    try:
        from supabase import create_client
        return create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
    except Exception as exc:
        logger.exception("Could not initialize the Supabase Storage client")
        raise StorageError("Supabase Storage could not be initialized.") from exc


def _safe_object_path(path: str) -> str:
    if not isinstance(path, str) or "\\" in path:
        raise ValueError("Invalid storage object path.")
    object_path = PurePosixPath(path)
    if object_path.is_absolute() or any(part in {"", ".", ".."} for part in object_path.parts):
        raise ValueError("Invalid storage object path.")
    parts = object_path.parts
    if len(parts) != 4 or parts[0] != "documents" or not parts[1].isdigit() or not parts[2].isdigit():
        raise ValueError("Invalid storage object path.")
    if not parts[3]:
        raise ValueError("Invalid storage object path.")
    return object_path.as_posix()


def is_remote_object_path(file_path: str) -> bool:
    return isinstance(file_path, str) and file_path.startswith("documents/")


def _storage_exception(exc: Exception, operation: str) -> StorageError:
    status_code = getattr(exc, "status_code", None)
    message = str(exc).lower()
    if str(status_code) == "404" or "not found" in message or "not_found" in message:
        return StoredObjectNotFound("The document is missing from Supabase Storage.")
    return StorageError(f"Supabase Storage {operation} failed.")


def store_document_file(document_id: int, version: int, filename: str, content: bytes, content_type: str | None = None) -> str:
    """Save an upload and return its backend-controlled storage path."""
    suffix = Path(filename).suffix.lower()
    object_path = f"documents/{int(document_id)}/{int(version)}/{uuid.uuid4().hex}{suffix}"
    if _remote_storage_enabled():
        client = _get_supabase_client()
        bucket = client.storage.from_(SUPABASE_STORAGE_BUCKET)
        try:
            bucket.upload(
                object_path,
                content,
                file_options={
                    "content-type": content_type or "application/octet-stream",
                    "upsert": "false",
                },
            )
            return object_path
        except Exception as exc:
            try:
                bucket.remove([object_path])
            except Exception:
                logger.warning("Could not clean up a possibly partial Supabase upload", exc_info=True)
            raise _storage_exception(exc, "upload") from exc

    local_path = (UPLOAD_DIR / str(document_id) / str(version) / f"{uuid.uuid4().hex}{suffix}").resolve()
    if not local_path.is_relative_to(UPLOAD_DIR):
        raise ValueError("Stored document path is outside the configured upload directory.")
    local_path.parent.mkdir(parents=True, exist_ok=True)
    local_path.write_bytes(content)
    return str(local_path)


def download_stored_file(file_path: str) -> bytes:
    if is_remote_object_path(file_path):
        path = _safe_object_path(file_path)
        try:
            return _get_supabase_client().storage.from_(SUPABASE_STORAGE_BUCKET).download(path)
        except Exception as exc:
            raise _storage_exception(exc, "download") from exc
    local_path = resolve_stored_file(file_path)
    try:
        return local_path.read_bytes()
    except FileNotFoundError as exc:
        raise StoredObjectNotFound("The stored document file is unavailable.") from exc
    except OSError as exc:
        raise StorageError("The stored document file could not be read.") from exc


def delete_stored_file(file_path: str) -> None:
    if is_remote_object_path(file_path):
        path = _safe_object_path(file_path)
        try:
            _get_supabase_client().storage.from_(SUPABASE_STORAGE_BUCKET).remove([path])
        except Exception as exc:
            # Deleting a missing object is idempotent for document cleanup.
            if isinstance(_storage_exception(exc, "delete"), StoredObjectNotFound):
                return
            raise _storage_exception(exc, "delete") from exc
        return
    local_path = resolve_stored_file(file_path)
    local_path.unlink(missing_ok=True)


def restore_stored_file(file_path: str, content: bytes) -> None:
    """Restore an object after a later database or vector operation fails."""
    if is_remote_object_path(file_path):
        path = _safe_object_path(file_path)
        try:
            _get_supabase_client().storage.from_(SUPABASE_STORAGE_BUCKET).upload(
                path,
                content,
                file_options={
                    "content-type": mimetypes.guess_type(path)[0] or "application/octet-stream",
                    "upsert": "true",
                },
            )
        except Exception as exc:
            raise _storage_exception(exc, "restore") from exc
        return
    local_path = resolve_stored_file(file_path)
    local_path.parent.mkdir(parents=True, exist_ok=True)
    local_path.write_bytes(content)


@contextmanager
def materialize_stored_file(file_path: str):
    """Yield a local path and remove remote-download temporary files afterward."""
    if not is_remote_object_path(file_path):
        local_path = resolve_stored_file(file_path)
        if not local_path.is_file():
            raise StoredObjectNotFound("The stored document file is unavailable.")
        yield local_path
        return

    object_path = _safe_object_path(file_path)
    content = download_stored_file(object_path)
    suffix = Path(object_path).suffix
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="civicbridge-", suffix=suffix, delete=False) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(content)
        yield temporary_path
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def resolve_stored_file(file_path: str) -> Path:
    path = Path(file_path).resolve()
    if not path.is_relative_to(UPLOAD_DIR):
        raise ValueError("Stored document path is outside the configured upload directory.")
    return path
