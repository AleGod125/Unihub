"""Rol Admisiones y registro de admisiones

Revision ID: 0006
Revises: 0005
"""
from alembic import op
import sqlalchemy as sa

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None

OLD_ROLES = ('rector', 'decano', 'director', 'profesor', 'estudiante')
NEW_ROLES = OLD_ROLES + ('admisiones',)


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
    # The role column is VARCHAR + CHECK (non-native enum): swap both constraints.
    with op.batch_alter_table('role_assignments', schema=None) as batch_op:
        batch_op.drop_constraint(op.f('ck_role_assignments_scope_matches_role'), type_='check')
        batch_op.drop_constraint(op.f('ck_role_assignments_role'), type_='check')
        batch_op.create_check_constraint('role', _roles_check(NEW_ROLES))
        batch_op.create_check_constraint('scope_matches_role', _scope_check("'rector', 'admisiones'"))

    op.create_table('admission_applications',
    sa.Column('university_id', sa.Uuid(), nullable=False),
    sa.Column('program_id', sa.Uuid(), nullable=False),
    sa.Column('period_id', sa.Uuid(), nullable=False),
    sa.Column('status', sa.Enum('admitido', name='admission_status', native_enum=False, create_constraint=True, length=32), nullable=False),
    sa.Column('given_names', sa.String(length=120), nullable=False),
    sa.Column('first_surname', sa.String(length=80), nullable=False),
    sa.Column('second_surname', sa.String(length=80), nullable=True),
    sa.Column('document_type', sa.String(length=2), nullable=False),
    sa.Column('document_number', sa.String(length=20), nullable=False),
    sa.Column('phone', sa.String(length=20), nullable=False),
    sa.Column('contact_email', sa.String(length=254), nullable=False),
    sa.Column('document_front_file_id', sa.Uuid(), nullable=False),
    sa.Column('document_back_file_id', sa.Uuid(), nullable=False),
    sa.Column('face_file_id', sa.Uuid(), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('profile_id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('student_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['university_id'], ['universities.id'], name=op.f('fk_admission_applications_university_id_universities'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['program_id'], ['programs.id'], name=op.f('fk_admission_applications_program_id_programs'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['period_id'], ['academic_periods.id'], name=op.f('fk_admission_applications_period_id_academic_periods'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['document_front_file_id'], ['stored_files.id'], name=op.f('fk_admission_applications_document_front_file_id_stored_files'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['document_back_file_id'], ['stored_files.id'], name=op.f('fk_admission_applications_document_back_file_id_stored_files'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['face_file_id'], ['stored_files.id'], name=op.f('fk_admission_applications_face_file_id_stored_files'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_admission_applications_created_by_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['profile_id'], ['profiles.id'], name=op.f('fk_admission_applications_profile_id_profiles'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_admission_applications_user_id_users'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['student_id'], ['students.id'], name=op.f('fk_admission_applications_student_id_students'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_admission_applications')),
    sa.UniqueConstraint('university_id', 'document_number', name=op.f('uq_admission_applications_university_id_document_number')),
    )
    with op.batch_alter_table('admission_applications', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_admission_applications_university_id'), ['university_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_admission_applications_program_id'), ['program_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_admission_applications_period_id'), ['period_id'], unique=False)


def downgrade():
    op.drop_table('admission_applications')
    with op.batch_alter_table('role_assignments', schema=None) as batch_op:
        batch_op.drop_constraint(op.f('ck_role_assignments_scope_matches_role'), type_='check')
        batch_op.drop_constraint(op.f('ck_role_assignments_role'), type_='check')
        batch_op.create_check_constraint('role', _roles_check(OLD_ROLES))
        batch_op.create_check_constraint('scope_matches_role', _scope_check("'rector'"))
