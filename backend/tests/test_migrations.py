import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

import sqlalchemy as sa
from sqlalchemy import create_engine, inspect, text


BACKEND_DIR = Path(__file__).resolve().parents[1]
MIGRATION_DIR = BACKEND_DIR / "migrations" / "versions"


def load_migration(filename):
    path = MIGRATION_DIR / filename
    spec = importlib.util.spec_from_file_location(filename.removesuffix(".py"), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MigrationDialectTests(unittest.TestCase):
    def test_postgresql_adds_fk_column_without_batch_table_recreation(self):
        migration = load_migration("0002_departments_and_document_workflow.py")
        bind = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))
        inspector = Mock()
        inspector.get_columns.return_value = []
        operations = Mock()
        operations.get_bind.return_value = bind

        with patch.object(migration, "inspect", return_value=inspector), patch.object(migration, "op", operations):
            migration._add_column(
                "users",
                sa.Column("department_id", sa.Integer(), sa.ForeignKey(
                    "departments.id", name="fk_users_department_id_departments"), nullable=True),
            )

        operations.add_column.assert_called_once()
        added_column = operations.add_column.call_args.args[1]
        self.assertEqual(added_column.name, "department_id")
        self.assertEqual(list(added_column.foreign_keys), [])
        operations.create_foreign_key.assert_called_once_with(
            "fk_users_department_id_departments", "users", "departments", ["department_id"], ["id"]
        )
        operations.batch_alter_table.assert_not_called()

    def test_sqlite_adds_fk_column_using_batch_mode(self):
        migration = load_migration("0002_departments_and_document_workflow.py")
        bind = SimpleNamespace(dialect=SimpleNamespace(name="sqlite"))
        inspector = Mock()
        inspector.get_columns.return_value = []
        operations = Mock()
        operations.get_bind.return_value = bind
        batch_context = MagicMock()
        batch_operations = Mock()
        batch_context.__enter__.return_value = batch_operations
        operations.batch_alter_table.return_value = batch_context
        column = sa.Column("department_id", sa.Integer(), sa.ForeignKey(
            "departments.id", name="fk_users_department_id_departments"), nullable=True)

        with patch.object(migration, "inspect", return_value=inspector), patch.object(migration, "op", operations):
            migration._add_column("users", column)

        operations.batch_alter_table.assert_called_once_with("users", recreate="always")
        batch_operations.add_column.assert_called_once_with(column)
        operations.add_column.assert_not_called()
        operations.create_foreign_key.assert_not_called()

    def test_postgresql_conversation_scope_uses_additive_operations(self):
        migration = load_migration("0003_conversation_department_scope.py")
        bind = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))
        inspector = Mock()
        inspector.get_columns.return_value = []
        inspector.get_foreign_keys.return_value = []
        inspector.get_indexes.return_value = []
        operations = Mock()
        operations.get_bind.return_value = bind

        with patch.object(migration, "inspect", return_value=inspector), patch.object(migration, "op", operations):
            migration.upgrade()

        operations.execute.assert_called_once_with(
            "ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(64)"
        )
        operations.add_column.assert_called_once()
        operations.create_foreign_key.assert_called_once_with(
            "fk_conversations_department_id_departments",
            "conversations",
            "departments",
            ["department_id"],
            ["id"],
        )
        operations.create_index.assert_called_once_with(
            "ix_conversations_department_id", "conversations", ["department_id"]
        )
        operations.batch_alter_table.assert_not_called()

    def test_sqlite_upgrade_chain_preserves_existing_rows_keys_and_indexes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "migration-test.sqlite"
            database_url = "sqlite:///" + database_path.as_posix()
            environment = os.environ.copy()
            environment["DATABASE_URL"] = database_url

            def run_alembic(revision):
                result = subprocess.run(
                    [sys.executable, "-m", "alembic", "upgrade", revision],
                    cwd=BACKEND_DIR,
                    env=environment,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return result

            run_alembic("0001_existing_schema")
            engine = create_engine(database_url)
            with engine.begin() as connection:
                connection.execute(text("""INSERT INTO users
                    (id, full_name, email, hashed_password, role, is_active)
                    VALUES ('user-1', 'Test User', 'test@example.org', 'hash', 'citizen', 1)"""))
                connection.execute(text("""INSERT INTO conversations
                    (id, user_id, category) VALUES ('conversation-1', 'user-1', 'Benefits')"""))
                connection.execute(text("""INSERT INTO documents
                    (filename, category, file_path, status)
                    VALUES ('guide.pdf', 'Benefits', '/tmp/guide.pdf', 'approved')"""))
            engine.dispose()

            run_alembic("head")

            engine = create_engine(database_url)
            inspector = inspect(engine)
            with engine.connect() as connection:
                self.assertEqual(connection.execute(text("SELECT id FROM users")).scalar_one(), "user-1")
                self.assertEqual(connection.execute(text("SELECT id FROM conversations")).scalar_one(), "conversation-1")
                self.assertEqual(connection.execute(text("SELECT filename FROM documents")).scalar_one(), "guide.pdf")
                self.assertEqual(connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one(),
                                 "0005_pgvector_document_chunks")

            for table in ("users", "conversations", "documents"):
                self.assertTrue(inspector.get_pk_constraint(table)["constrained_columns"])
            self.assertIn("fk_users_department_id_departments", {
                item["name"] for item in inspector.get_foreign_keys("users")
            })
            conversation_fks = inspector.get_foreign_keys("conversations")
            self.assertTrue(any(item["referred_table"] == "users" for item in conversation_fks))
            self.assertTrue(any(item["referred_table"] == "departments" for item in conversation_fks))
            self.assertIn("ix_users_id", {item["name"] for item in inspector.get_indexes("users")})
            self.assertIn("ix_conversations_user_id", {item["name"] for item in inspector.get_indexes("conversations")})
            self.assertIn("ix_documents_id", {item["name"] for item in inspector.get_indexes("documents")})
            self.assertIn("document_chunks", inspector.get_table_names())
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
