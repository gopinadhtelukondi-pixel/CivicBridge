"""Add optional validity period to approved knowledge documents.

Revision ID: 0004_document_validity
Revises: 0003_conversation_department_scope
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0004_document_validity"
down_revision = "0003_conversation_department_scope"
branch_labels = None
depends_on = None


def upgrade():
    columns = {item["name"] for item in inspect(op.get_bind()).get_columns("documents")}
    if "valid_from" not in columns:
        op.add_column("documents", sa.Column("valid_from", sa.Date(), nullable=True))
    if "valid_until" not in columns:
        op.add_column("documents", sa.Column("valid_until", sa.Date(), nullable=True))


def downgrade():
    columns = {item["name"] for item in inspect(op.get_bind()).get_columns("documents")}
    if "valid_until" in columns: op.drop_column("documents", "valid_until")
    if "valid_from" in columns: op.drop_column("documents", "valid_from")
