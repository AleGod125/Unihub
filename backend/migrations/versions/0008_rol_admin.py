"""Rol admin y suplantación de cuentas

Revision ID: 0008
Revises: 0007
"""
from alembic import op
import sqlalchemy as sa

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None

OLD_ROLES = ('rector', 'decano', 'director', 'profesor', 'estudiante', 'admisiones')
NEW_ROLES = OLD_ROLES + ('admin',)


def _scope_check(rector_roles: str) -> str:
    return (
        f"(role IN ({rector_roles}) AND faculty_id IS NULL AND program_id IS NULL)"
        " OR (role = 'decano' AND faculty_id IS NOT NULL AND program_id IS NULL)"
        " OR (role = 'director' AND program_id IS NOT NULL)"
        " OR (role IN ('profesor', 'estudiante'))"
    )


def _roles_check(roles: tuple[str, ...]) -> str:
    return "role IN (" + ", ".join(f"'{r}'" for r in roles) + ")"


def upgrade():
    with op.batch_alter_table('role_assignments', schema=None) as batch_op:
        batch_op.drop_constraint(op.f('ck_role_assignments_scope_matches_role'), type_='check')
        batch_op.drop_constraint(op.f('ck_role_assignments_role'), type_='check')
        batch_op.create_check_constraint('role', _roles_check(NEW_ROLES))
        batch_op.create_check_constraint('scope_matches_role', _scope_check("'rector', 'admisiones', 'admin'"))

    with op.batch_alter_table('user_sessions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('impersonator_user_id', sa.Uuid(), nullable=True))
        batch_op.create_foreign_key(
            batch_op.f('fk_user_sessions_impersonator_user_id_users'),
            'users', ['impersonator_user_id'], ['id'], ondelete='SET NULL',
        )
        batch_op.create_index(batch_op.f('ix_user_sessions_impersonator_user_id'), ['impersonator_user_id'], unique=False)


def downgrade():
    with op.batch_alter_table('user_sessions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_sessions_impersonator_user_id'))
        batch_op.drop_constraint(batch_op.f('fk_user_sessions_impersonator_user_id_users'), type_='foreignkey')
        batch_op.drop_column('impersonator_user_id')

    with op.batch_alter_table('role_assignments', schema=None) as batch_op:
        batch_op.drop_constraint(op.f('ck_role_assignments_scope_matches_role'), type_='check')
        batch_op.drop_constraint(op.f('ck_role_assignments_role'), type_='check')
        batch_op.create_check_constraint('role', _roles_check(OLD_ROLES))
        batch_op.create_check_constraint('scope_matches_role', _scope_check("'rector', 'admisiones'"))
