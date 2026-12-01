"""Enlace de invitación a las salas de video

Revision ID: 0009
Revises: 0008
"""
from alembic import op
import sqlalchemy as sa

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('meetings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('guest_token', sa.String(length=64), nullable=True))
        batch_op.create_index(batch_op.f('ix_meetings_guest_token'), ['guest_token'], unique=True)


def downgrade():
    with op.batch_alter_table('meetings', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_meetings_guest_token'))
        batch_op.drop_column('guest_token')
