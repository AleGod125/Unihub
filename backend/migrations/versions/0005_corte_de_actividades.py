"""Corte (1, 2 o 3) de cada actividad; sin corte = espacio General del curso

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-31 12:00:00

"""
from alembic import op
import sqlalchemy as sa


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('activities', schema=None) as batch_op:
        batch_op.add_column(sa.Column('cut', sa.SmallInteger(), nullable=True))
        batch_op.create_check_constraint(batch_op.f('ck_activities_cut_range'), 'cut IS NULL OR cut BETWEEN 1 AND 3')
    # Existing tasks and projects fall in the third of the period their due date lands in; materials stay in General.
    op.execute(
        """
        UPDATE activities a
        SET cut = LEAST(3, GREATEST(1, 1 + (3 * (a.due_at::date - p.starts_on)) / NULLIF(p.ends_on - p.starts_on, 0)))
        FROM course_sections s JOIN academic_periods p ON p.id = s.period_id
        WHERE s.id = a.section_id AND a.due_at IS NOT NULL AND a.kind <> 'material'
        """
    )


def downgrade():
    with op.batch_alter_table('activities', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('ck_activities_cut_range'), type_='check')
        batch_op.drop_column('cut')
