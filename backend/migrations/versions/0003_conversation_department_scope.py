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
    columns = {item["name"] for item in inspect(op.get_bind()).get_columns("conversations")}
    if "department_id" not in columns:
        with op.batch_alter_table("conversations", recreate="always") as batch:
            batch.add_column(sa.Column(
                "department_id",
                sa.Integer(),
                sa.ForeignKey("departments.id", name="fk_conversations_department_id_departments"),
                nullable=True
            ))
    indexes = {item["name"] for item in inspect(op.get_bind()).get_indexes("conversations")}
    if "ix_conversations_department_id" not in indexes:
        op.create_index("ix_conversations_department_id", "conversations", ["department_id"])


def downgrade():
    # Keep the nullable scope column on downgrade to avoid discarding scope data.
    pass
