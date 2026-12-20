"""Manually verify Supabase Storage upload, download, and cleanup.

Run from the backend directory with the backend virtual environment active:
    python test_supabase_storage.py

This probe writes one uniquely named object to the configured private bucket.
It does not create or modify a PostgreSQL document record.
"""
import sys
import uuid

from app.core import storage


def main() -> int:
    if not storage.SUPABASE_URL or not storage.SUPABASE_SERVICE_ROLE_KEY:
        print("Supabase Storage credentials are not configured in backend/.env or the process environment.")
        return 1

    test_document_id = 1_000_000_000 + (uuid.uuid4().int % 1_000_000_000)
    test_version = 1
    original_content = f"CivicBridge temporary Storage check {uuid.uuid4()}\n".encode("utf-8")
    object_path = None

    try:
        object_path = storage.store_document_file(
            test_document_id,
            test_version,
            "storage-integration-check.txt",
            original_content,
            "text/plain",
        )

        if not storage.is_remote_object_path(object_path):
            raise AssertionError("Storage returned a local path. Check the Supabase Storage configuration.")
        print("Upload succeeded and returned a remote Storage object path.")

        downloaded_content = storage.download_stored_file(object_path)
        if downloaded_content != original_content:
            raise AssertionError("Downloaded bytes did not match the uploaded content.")
        print("Download succeeded and the bytes match.")

        storage.delete_stored_file(object_path)
        try:
            storage.download_stored_file(object_path)
        except storage.StoredObjectNotFound:
            print("Delete succeeded and the object is no longer present.")
        else:
            raise AssertionError("The object still exists after deletion.")

        print("Supabase Storage integration check passed.")
        return 0
    finally:
        if object_path is not None:
            test_failed = sys.exc_info()[0] is not None
            try:
                storage.delete_stored_file(object_path)
            except Exception:
                # Do not print exception details because SDK errors can contain
                # request information. The object path is safe to inspect in
                # the private bucket if cleanup itself is unavailable.
                print("Cleanup could not be confirmed. Check the temporary test object in the private bucket.")
                if not test_failed:
                    raise RuntimeError("Supabase Storage cleanup failed.")


if __name__ == "__main__":
    sys.exit(main())
