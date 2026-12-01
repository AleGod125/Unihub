"""Fotos de admisión opcionales (solo cuando la demo lo permite)

Revision ID: 0007
Revises: 0006
"""
from alembic import op

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None

COLUMNS = ('document_front_file_id', 'document_back_file_id', 'face_file_id')


def upgrade():
    with op.batch_alter_table('admission_applications', schema=None) as batch_op:
        for column in COLUMNS:
            batch_op.alter_column(column, nullable=True)


def downgrade():
    with op.batch_alter_table('admission_applications', schema=None) as batch_op:
        for column in COLUMNS:
            batch_op.alter_column(column, nullable=False)
