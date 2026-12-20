"""Scope officer conversations to the active department when created.

Revision ID: 0003_conversation_department_scope
Revises: 0002_departments
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0003_conversation_department_scope"
down_revision = "0002_departments"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = inspect(bind)
    columns = {item["name"] for item in inspector.get_columns("conversations")}
    if bind.dialect.name == "postgresql":
        # Alembic creates version_num as VARCHAR(32). This revision ID is
        # longer, so expand the column before Alembic records this revision.
        op.execute(
            "ALTER TABLE alembic_version "
            "ALTER COLUMN version_num TYPE VARCHAR(64)"
        )
    if "department_id" not in columns:
        column = sa.Column(
            "department_id",
            sa.Integer(),
            sa.ForeignKey("departments.id", name="fk_conversations_department_id_departments"),
            nullable=True,
        )
        if bind.dialect.name == "postgresql":
            op.add_column("conversations", sa.Column("department_id", sa.Integer(), nullable=True))
            foreign_keys = {item.get("name") for item in inspector.get_foreign_keys("conversations")}
            if "fk_conversations_department_id_departments" not in foreign_keys:
                op.create_foreign_key(
                    "fk_conversations_department_id_departments",
                    "conversations",
                    "departments",
                    ["department_id"],
                    ["id"],
                )
        else:
            # SQLite needs batch mode to add the foreign-key constraint.
            with op.batch_alter_table("conversations", recreate="always") as batch:
                batch.add_column(column)
    indexes = {item["name"] for item in inspect(op.get_bind()).get_indexes("conversations")}
    if "ix_conversations_department_id" not in indexes:
        op.create_index("ix_conversations_department_id", "conversations", ["department_id"])


def downgrade():
    # Keep the nullable scope column on downgrade to avoid discarding scope data.
    pass
