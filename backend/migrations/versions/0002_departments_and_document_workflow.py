"""Add departments and review/indexing metadata without removing legacy rows.

Revision ID: 0002_departments
Revises: 0001_existing_schema
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0002_departments"
down_revision = "0001_existing_schema"
branch_labels = None
depends_on = None


def _add_column(table, column):
    existing = {item["name"] for item in inspect(op.get_bind()).get_columns(table)}
    if column.name not in existing:
        if column.foreign_keys:
            # SQLite cannot ALTER ADD CONSTRAINT; Alembic batch mode copies
            # the existing rows into a rebuilt table with the new nullable FK.
            with op.batch_alter_table(table, recreate="always") as batch:
                batch.add_column(column)
        else:
            op.add_column(table, column)


def upgrade():
    tables = set(inspect(op.get_bind()).get_table_names())
    if "departments" not in tables:
        op.create_table(
            "departments",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(120), nullable=False, unique=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
        )
        op.create_index("ix_departments_name", "departments", ["name"], unique=True)

    _add_column("users", sa.Column("department_id", sa.Integer(), sa.ForeignKey("departments.id", name="fk_users_department_id_departments"), nullable=True))
    _add_column("conversations", sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", name="fk_conversations_user_id_users"), nullable=True))
    _add_column("documents", sa.Column("title", sa.String(255), nullable=True))
    _add_column("documents", sa.Column("description", sa.Text(), nullable=True))
    _add_column("documents", sa.Column("department_id", sa.Integer(), sa.ForeignKey("departments.id", name="fk_documents_department_id_departments"), nullable=True))
    _add_column("documents", sa.Column("uploaded_by", sa.String(36), sa.ForeignKey("users.id", name="fk_documents_uploaded_by_users"), nullable=True))
    _add_column("documents", sa.Column("rejection_reason", sa.Text(), nullable=True))
    _add_column("documents", sa.Column("processing_status", sa.String(20), nullable=False, server_default="pending"))
    _add_column("documents", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    _add_column("documents", sa.Column("vector_ids", sa.Text(), nullable=True))

    indexes = {item["name"] for item in inspect(op.get_bind()).get_indexes("users")}
    if "ix_users_department_id" not in indexes:
        op.create_index("ix_users_department_id", "users", ["department_id"])
    indexes = {item["name"] for item in inspect(op.get_bind()).get_indexes("conversations")}
    if "ix_conversations_user_id" not in indexes:
        op.create_index("ix_conversations_user_id", "conversations", ["user_id"])
    indexes = {item["name"] for item in inspect(op.get_bind()).get_indexes("documents")}
    if "ix_documents_department_id" not in indexes:
        op.create_index("ix_documents_department_id", "documents", ["department_id"])
    if "ix_documents_uploaded_by" not in indexes:
        op.create_index("ix_documents_uploaded_by", "documents", ["uploaded_by"])


def downgrade():
    op.drop_index("ix_documents_uploaded_by", table_name="documents")
    op.drop_index("ix_documents_department_id", table_name="documents")
    op.drop_index("ix_users_department_id", table_name="users")
    with op.batch_alter_table("documents") as batch:
        for name in ("vector_ids", "version", "processing_status", "rejection_reason", "uploaded_by", "department_id", "description", "title"):
            batch.drop_column(name)
    with op.batch_alter_table("users") as batch:
        batch.drop_column("department_id")
    # Keep a user_id column if it was added to a pre-auth database so existing
    # conversation ownership and legacy rows remain intact on downgrade.
    op.drop_index("ix_departments_name", table_name="departments")
    op.drop_table("departments")
