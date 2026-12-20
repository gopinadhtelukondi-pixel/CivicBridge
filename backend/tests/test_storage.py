import asyncio
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import HTTPException, UploadFile
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.datastructures import Headers

from app.core import storage
from app.database import Base
from app.models import ChatMessage, Conversation, Department, Document, User
from app.routes import departments, documents
from app.services import document_service


class StorageErrorWithStatus(Exception):
    def __init__(self, status_code):
        self.status_code = status_code
        super().__init__("storage request failed")


class FakeBucket:
    def __init__(self, contents=None):
        self.contents = contents or {}
        self.upload_calls = []
        self.remove_calls = []
        self.upload_error = None
        self.download_error = None
        self.remove_error = None

    def upload(self, path, content, file_options=None):
        self.upload_calls.append((path, content, file_options))
        if self.upload_error:
            raise self.upload_error
        self.contents[path] = content
        return {"path": path}

    def download(self, path):
        if self.download_error:
            raise self.download_error
        if path not in self.contents:
            raise StorageErrorWithStatus(404)
        return self.contents[path]

    def remove(self, paths):
        self.remove_calls.append(paths)
        if self.remove_error:
            raise self.remove_error
        for path in paths:
            self.contents.pop(path, None)
        return []


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)()
        self.department = Department(name="Health")
        self.admin = User(id="admin-1", full_name="Admin", email="admin@example.org",
                          hashed_password="hash", role="admin", is_active=True)
        self.officer = User(id="officer-1", full_name="Officer", email="officer@example.org",
                            hashed_password="hash", role="officer", is_active=True)
        self.session.add_all([self.department, self.admin])
        self.session.flush()
        self.officer.department_id = self.department.id
        self.session.add(self.officer)
        self.session.commit()

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def fake_client(self, bucket):
        client = Mock()
        client.storage.from_.return_value = bucket
        return client

    def remote_storage(self, bucket):
        return patch.multiple(
            storage,
            SUPABASE_URL="https://project.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="test-only-secret",
            SUPABASE_STORAGE_BUCKET="civicbridge-documents",
        ), patch.object(storage, "_get_supabase_client", return_value=self.fake_client(bucket))

    def test_upload_uses_private_bucket_and_document_version_path(self):
        bucket = FakeBucket()
        config_patch, client_patch = self.remote_storage(bucket)
        with config_patch, client_patch:
            first_path = storage.store_document_file(17, 1, "../policy.txt", b"policy", "text/plain")
            second_path = storage.store_document_file(17, 2, "policy.txt", b"updated", "text/plain")

        self.assertTrue(first_path.startswith("documents/17/1/"))
        self.assertTrue(second_path.startswith("documents/17/2/"))
        self.assertNotEqual(first_path, second_path)
        self.assertEqual(bucket.upload_calls[0][2]["upsert"], "false")
        self.assertEqual(bucket.upload_calls[0][2]["content-type"], "text/plain")

    def test_upload_failure_raises_storage_error_and_attempts_partial_cleanup(self):
        bucket = FakeBucket()
        bucket.upload_error = RuntimeError("remote unavailable")
        config_patch, client_patch = self.remote_storage(bucket)
        with config_patch, client_patch:
            with self.assertRaises(storage.StorageError):
                storage.store_document_file(17, 1, "policy.txt", b"policy", "text/plain")
        self.assertEqual(len(bucket.remove_calls), 1)
        self.assertTrue(bucket.remove_calls[0][0].startswith("documents/17/1/"))

    def test_download_materializes_remote_file_temporarily_and_cleans_it(self):
        path = "documents/17/1/policy.txt"
        bucket = FakeBucket({path: b"remote policy text"})
        config_patch, client_patch = self.remote_storage(bucket)
        with config_patch, client_patch:
            with storage.materialize_stored_file(path) as temporary_path:
                self.assertTrue(temporary_path.is_file())
                self.assertEqual(temporary_path.read_bytes(), b"remote policy text")
            self.assertFalse(temporary_path.exists())

    def test_missing_remote_object_has_a_specific_error(self):
        bucket = FakeBucket()
        config_patch, client_patch = self.remote_storage(bucket)
        with config_patch, client_patch:
            with self.assertRaises(storage.StoredObjectNotFound):
                storage.download_stored_file("documents/17/1/missing.txt")

    def test_partial_supabase_configuration_fails_instead_of_falling_back_to_disk(self):
        with patch.object(storage, "SUPABASE_URL", "https://project.supabase.co"), \
             patch.object(storage, "SUPABASE_SERVICE_ROLE_KEY", ""):
            with self.assertRaises(storage.StorageError):
                storage.store_document_file(17, 1, "policy.txt", b"policy", "text/plain")

    def test_missing_supabase_credentials_keep_local_filesystem_fallback(self):
        with tempfile.TemporaryDirectory() as temp_dir, \
             patch.object(storage, "UPLOAD_DIR", Path(temp_dir)), \
             patch.object(storage, "SUPABASE_URL", ""), \
             patch.object(storage, "SUPABASE_SERVICE_ROLE_KEY", ""):
            stored_path = storage.store_document_file(17, 1, "policy.txt", b"local policy", "text/plain")
            local_path = Path(stored_path)
            self.assertTrue(local_path.is_relative_to(Path(temp_dir)))
            self.assertEqual(local_path.read_bytes(), b"local policy")

    def test_admin_upload_saves_object_path_only_after_remote_upload(self):
        upload = UploadFile(
            filename="guide.txt",
            file=BytesIO(b"A valid plain text document."),
            headers=Headers({"content-type": "text/plain"}),
        )
        with patch.object(documents, "_validate_readable_file"), \
             patch.object(documents, "store_document_file", return_value="documents/1/1/abc.txt") as store_file:
            result = asyncio.run(documents.upload_document(
                category="Government Services", file=upload, title=None, description=None,
                department_id=None, valid_from=None, valid_until=None,
                db=self.session, admin=self.admin,
            ))
        stored = self.session.query(Document).filter(Document.id == result["id"]).one()
        self.assertEqual(stored.file_path, "documents/1/1/abc.txt")
        self.assertEqual(stored.status, "pending")
        store_file.assert_called_once()

    def test_admin_upload_storage_failure_rolls_back_document_row(self):
        upload = UploadFile(
            filename="guide.txt",
            file=BytesIO(b"A valid plain text document."),
            headers=Headers({"content-type": "text/plain"}),
        )
        with patch.object(documents, "_validate_readable_file"), \
             patch.object(documents, "store_document_file", side_effect=storage.StorageError("offline")):
            with self.assertRaises(HTTPException) as error:
                asyncio.run(documents.upload_document(
                    category="Government Services", file=upload, title=None, description=None,
                    department_id=None, valid_from=None, valid_until=None,
                    db=self.session, admin=self.admin,
                ))
        self.assertEqual(error.exception.status_code, 503)
        self.assertEqual(self.session.query(Document).count(), 0)

    def test_remote_processing_downloads_temp_file_and_indexes_chunks(self):
        path = "documents/1/1/guide.txt"
        bucket = FakeBucket({path: b"Information about public health services."})
        config_patch, client_patch = self.remote_storage(bucket)
        document = Document(
            filename="guide.txt", category="Healthcare", file_path=path,
            status="approved", processing_status="pending", version=1,
            department_id=self.department.id, uploaded_by=self.admin.id,
        )
        self.session.add(document)
        self.session.commit()
        with config_patch, client_patch, \
             patch.object(document_service, "store_documents", return_value=["chunk-1"]):
            count = document_service.index_approved_document(self.session, document)
        self.assertEqual(count, 1)
        self.assertEqual(document.processing_status, "processed")
        self.assertEqual(bucket.download(path), b"Information about public health services.")

    def test_reprocessing_replaces_vector_version_and_keeps_original_storage_object(self):
        path = "documents/1/1/guide.txt"
        bucket = FakeBucket({path: b"Updated public health service information."})
        config_patch, client_patch = self.remote_storage(bucket)
        document = Document(
            filename="guide.txt", category="Healthcare", file_path=path,
            status="approved", processing_status="processed", version=2,
            vector_ids='["old-chunk"]', department_id=self.department.id, uploaded_by=self.admin.id,
        )
        self.session.add(document)
        self.session.commit()
        with config_patch, client_patch, \
             patch.object(document_service, "store_documents", return_value=["new-chunk"]), \
             patch.object(document_service, "delete_documents") as delete_old:
            document_service.index_approved_document(self.session, document)
        self.assertEqual(document.version, 3)
        self.assertEqual(document.file_path, path)
        self.assertEqual(document.vector_ids, '["new-chunk"]')
        delete_old.assert_called_once_with(["old-chunk"])
        self.assertIn(path, bucket.contents)

    def test_officer_cannot_download_another_departments_document(self):
        other_department = Department(name="Legal")
        self.session.add(other_department)
        self.session.flush()
        document = Document(
            filename="restricted.txt", category="Legal Assistance", file_path="documents/9/1/a.txt",
            status="approved", processing_status="processed", vector_ids="[]",
            department_id=other_department.id,
        )
        self.session.add(document)
        self.session.commit()
        with patch.object(departments, "download_stored_file") as download:
            with self.assertRaises(HTTPException) as error:
                departments.download_officer_document(document.id, self.session, self.officer)
        self.assertEqual(error.exception.status_code, 404)
        download.assert_not_called()

    def test_authorized_officer_downloads_private_object_through_backend(self):
        path = "documents/1/1/guide.txt"
        document = Document(
            filename="guide.txt", category="Healthcare", file_path=path,
            status="approved", processing_status="processed", vector_ids="[]",
            department_id=self.department.id,
        )
        self.session.add(document)
        self.session.commit()
        with patch.object(departments, "download_stored_file", return_value=b"private content") as download:
            response = departments.download_officer_document(document.id, self.session, self.officer)
        self.assertEqual(response.body, b"private content")
        self.assertIn("attachment", response.headers["content-disposition"])
        self.assertNotIn("supabase", str(response.headers).lower())
        download.assert_called_once_with(path)

    def test_document_deletion_removes_private_object_and_keeps_authored_path_private(self):
        document = Document(
            filename="guide.txt", category="Healthcare", file_path="documents/1/1/guide.txt",
            status="pending", processing_status="pending", department_id=self.department.id,
        )
        self.session.add(document)
        self.session.commit()
        with patch.object(documents, "download_stored_file", return_value=b"guide"), \
             patch.object(documents, "delete_stored_file") as remove:
            result = documents.delete_document(document.id, self.session, self.admin)
        self.assertEqual(result["status"], "success")
        remove.assert_called_once_with("documents/1/1/guide.txt")
        self.assertIsNone(self.session.query(Document).filter(Document.id == document.id).first())

    def test_document_deletion_keeps_database_record_when_storage_removal_fails(self):
        document = Document(
            filename="guide.txt", category="Healthcare", file_path="documents/1/1/guide.txt",
            status="pending", processing_status="pending", department_id=self.department.id,
        )
        self.session.add(document)
        self.session.commit()
        with patch.object(documents, "download_stored_file", return_value=b"guide"), \
             patch.object(documents, "delete_stored_file", side_effect=storage.StorageError("offline")), \
             patch.object(documents, "restore_stored_file") as restore:
            with self.assertRaises(HTTPException) as error:
                documents.delete_document(document.id, self.session, self.admin)
        self.assertEqual(error.exception.status_code, 503)
        restore.assert_called_once_with("documents/1/1/guide.txt", b"guide")
        self.assertIsNotNone(self.session.query(Document).filter(Document.id == document.id).first())


if __name__ == "__main__":
    unittest.main()
