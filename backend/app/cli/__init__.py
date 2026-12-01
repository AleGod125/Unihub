"""Administrative commands: `flask unihub <command>`."""
from __future__ import annotations

import secrets
from datetime import date

import click
from flask import Flask
from flask.cli import AppGroup
from sqlalchemy import func, select

from ..core.errors import ApiError
from ..extensions import db
from ..models import AcademicPeriod, Faculty, Profile, RoleAssignment, University, User, UserSession
from ..seed.generator import SyntheticUniversity, purge_institution_data
from ..services.auth_service import issue_activation_code
from ..services.institutional_email import normalize_email
from ..services.periods import TERM_DATES as _TERM_DATES
from ..services.periods import make_period as _make_period

unihub = AppGroup("unihub", help="Administración de UniHub.")

def _period_for(reference: date) -> tuple[int, int]:
    """The academic year and term a date falls in (July onwards belongs to the second)."""
    return reference.year, 1 if reference.month < 7 else 2


def _university(domain: str) -> University:
    university = db.session.scalar(select(University).where(University.email_domain == domain.lower()))
    if not university:
        raise click.ClickException(f"No existe una universidad con dominio {domain}. Usa setup-university primero.")
    return university


@unihub.command("setup-university")
@click.option("--name", required=True, help="Nombre completo de la institución.")
@click.option("--short-name", required=True, help="Sigla, por ejemplo CUL.")
@click.option("--domain", required=True, help="Dominio institucional, por ejemplo cul.edu.co.")
@click.option("--city", default=None)
@click.option("--rector-given-names", required=True)
@click.option("--rector-first-surname", required=True)
@click.option("--rector-second-surname", default=None)
@click.option("--rector-document", required=True, help="Número de documento del rector.")
def setup_university(name, short_name, domain, city, rector_given_names, rector_first_surname,
                     rector_second_surname, rector_document):
    """Crea la institución y la cuenta del rector (rector@dominio), con su código de activación."""
    domain = domain.strip().lower()
    if db.session.scalar(select(University).where(University.email_domain == domain)):
        raise click.ClickException(f"Ya existe una universidad con el dominio {domain}.")
    university = University(name=name, short_name=short_name, email_domain=domain, city=city)
    db.session.add(university)
    db.session.flush()
    # Every view is filtered by a period, so the institution starts with the running one.
    year, term = _period_for(date.today())
    db.session.add(_make_period(university.id, year, term, is_current=True))
    profile = Profile(
        university_id=university.id,
        given_names=rector_given_names,
        first_surname=rector_first_surname,
        second_surname=rector_second_surname,
        document_number=rector_document,
    )
    db.session.add(profile)
    db.session.flush()
    rector = User(university_id=university.id, profile_id=profile.id, email=f"rector@{domain}", status="pending")
    db.session.add(rector)
    db.session.flush()
    db.session.add(RoleAssignment(user_id=rector.id, role="rector", university_id=university.id, starts_on=date.today()))
    code = issue_activation_code(rector)
    db.session.commit()
    click.echo(f"Universidad creada: {name} ({domain})")
    click.echo(f"Período vigente: {year}-{term}")
    click.echo(f"Cuenta del rector: rector@{domain}")
    click.echo(f"Código de activación (se muestra una sola vez): {code}")


@unihub.command("add-period")
@click.option("--domain", required=True, help="Dominio de la universidad.")
@click.option("--code", default=None, help="Código AAAA-T; por defecto, el período que corre hoy.")
@click.option("--current/--not-current", default=True, show_default=True, help="Marcarlo como el período vigente.")
def add_period(domain, code, current):
    """Abre un período académico (un semestre) y, por defecto, lo deja como el vigente."""
    university = _university(domain)
    if code:
        try:
            year, term = (int(part) for part in code.split("-", 1))
        except ValueError as err:
            raise click.ClickException("El código debe tener la forma AAAA-T, por ejemplo 2026-2.") from err
    else:
        year, term = _period_for(date.today())
    if term not in _TERM_DATES:
        raise click.ClickException("El semestre debe ser 1 o 2.")
    if db.session.scalar(
        select(AcademicPeriod).where(AcademicPeriod.university_id == university.id, AcademicPeriod.code == f"{year}-{term}")
    ):
        raise click.ClickException(f"La universidad ya tiene el período {year}-{term}.")
    if current:
        # Only one period may be current at a time (enforced by a partial unique index).
        for period in db.session.scalars(
            select(AcademicPeriod).where(AcademicPeriod.university_id == university.id, AcademicPeriod.is_current.is_(True))
        ):
            period.is_current = False
        db.session.flush()
    db.session.add(_make_period(university.id, year, term, is_current=current))
    db.session.commit()
    click.echo(f"Período {year}-{term} creado{' y marcado como vigente' if current else ''}.")


@unihub.command("seed-demo")
@click.option("--domain", required=True, help="Dominio de la universidad a poblar.")
@click.option("--students", default=500, show_default=True, type=click.IntRange(10, 20000))
@click.option("--seed", default=2026, show_default=True, help="Semilla: el mismo valor produce los mismos datos.")
@click.option("--as-of", default=None, help="Fecha de referencia AAAA-MM-DD (por defecto, hoy).")
@click.option("--reset", is_flag=True, help="Borra primero los datos de la universidad (conserva la institución y el rector).")
def seed_demo(domain, students, seed, as_of, reset):
    """Genera datos sintéticos coherentes: estructura, personas, historial académico y finanzas."""
    university = _university(domain)
    has_data = db.session.scalar(select(func.count()).select_from(Faculty).where(Faculty.university_id == university.id))
    if has_data and not reset:
        raise click.ClickException("La universidad ya tiene datos. Usa --reset para regenerarlos.")
    if reset:
        real_people = db.session.scalar(
            select(func.count())
            .select_from(Profile)
            .join(User, User.profile_id == Profile.id)
            .where(
                Profile.university_id == university.id,
                Profile.is_synthetic.is_(False),
                User.id.not_in(
                    select(RoleAssignment.user_id).where(
                        RoleAssignment.university_id == university.id, RoleAssignment.role == "rector"
                    )
                ),
            )
        )
        if real_people:
            raise click.ClickException(
                f"Hay {real_people} personas no sintéticas en esta universidad; --reset las borraría. Operación cancelada."
            )
        purge_institution_data(university)
        db.session.flush()
    reference = date.fromisoformat(as_of) if as_of else None
    summary = SyntheticUniversity(university, students=students, seed=seed, as_of=reference).run()
    db.session.commit()
    click.echo("Datos sintéticos creados:")
    for key, value in vars(summary).items():
        click.echo(f"  {key:>16}: {value}")


@unihub.command("issue-activation-code")
@click.argument("email")
def issue_code(email):
    """Genera un nuevo código de activación para una cuenta pendiente."""
    user = db.session.scalar(select(User).where(User.email == normalize_email(email)))
    if not user:
        raise click.ClickException("No existe una cuenta con ese correo.")
    try:
        code = issue_activation_code(user)
    except ApiError as err:
        raise click.ClickException(err.message) from err
    db.session.commit()
    click.echo(f"Código de activación para {user.email} (se muestra una sola vez): {code}")


@unihub.command("reset-access")
@click.argument("email")
@click.confirmation_option(prompt="La cuenta quedará pendiente y su contraseña dejará de funcionar. ¿Continuar?")
def reset_access(email):
    """Deja una cuenta pendiente (sin contraseña ni sesiones) y emite un código de activación nuevo."""
    user = db.session.scalar(select(User).where(User.email == normalize_email(email)))
    if not user:
        raise click.ClickException("No existe una cuenta con ese correo.")
    if user.status == "disabled":
        raise click.ClickException("La cuenta está deshabilitada; no se restablece su acceso.")
    user.status = "pending"
    user.password_hash = None
    db.session.execute(
        UserSession.__table__.update()
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )
    code = issue_activation_code(user)
    db.session.commit()
    click.echo(f"Acceso restablecido para {user.email}. Código de activación (se muestra una sola vez): {code}")


@unihub.command("create-admissions-user")
@click.option("--domain", required=True)
@click.option("--given-names", required=True)
@click.option("--first-surname", required=True)
@click.option("--second-surname", default=None)
@click.option("--document", required=True, help="Número de documento.")
@click.option("--password", default=None, help="Si se omite, la cuenta queda pendiente con un código de activación.")
def create_admissions_user(domain, given_names, first_surname, second_surname, document, password):
    """Crea una cuenta con el rol Admisiones (la persona que registra a los estudiantes nuevos)."""
    from ..auth.passwords import hash_secret
    from ..services.institutional_email import create_user_with_institutional_email

    university = _university(domain)
    profile = Profile(university_id=university.id, given_names=given_names, first_surname=first_surname,
                      second_surname=second_surname, document_number=document)
    db.session.add(profile)
    db.session.flush()
    user = create_user_with_institutional_email(university, profile.id, given_names, first_surname, second_surname)
    db.session.add(RoleAssignment(user_id=user.id, role="admisiones", university_id=university.id, starts_on=date.today()))
    db.session.flush()
    if password:
        user.status = "active"
        user.password_hash = hash_secret(password)
    else:
        click.echo(f"Código de activación: {issue_activation_code(user)}")
    db.session.commit()
    click.echo(f"Cuenta de Admisiones creada: {user.email}")


@unihub.command("grant-admin")
@click.argument("email")
def grant_admin(email):
    """Da el rol admin (entra como cualquier otro rol, sin contraseña) a una cuenta existente.

    Solo se otorga desde la línea de comandos: no hay forma de dárselo uno mismo desde la API.
    """
    user = db.session.scalar(select(User).where(User.email == normalize_email(email)))
    if not user:
        raise click.ClickException("No existe una cuenta con ese correo.")
    existing = db.session.scalar(
        select(RoleAssignment).where(
            RoleAssignment.user_id == user.id, RoleAssignment.role == "admin", RoleAssignment.ends_on.is_(None)
        )
    )
    if existing:
        raise click.ClickException(f"{user.email} ya tiene el rol admin.")
    db.session.add(RoleAssignment(user_id=user.id, role="admin", university_id=user.university_id, starts_on=date.today()))
    db.session.commit()
    click.echo(f"Rol admin otorgado a {user.email}.")


@unihub.command("revoke-admin")
@click.argument("email")
def revoke_admin(email):
    """Quita el rol admin de una cuenta (no toca sus otros roles, si tiene)."""
    user = db.session.scalar(select(User).where(User.email == normalize_email(email)))
    if not user:
        raise click.ClickException("No existe una cuenta con ese correo.")
    assignment = db.session.scalar(
        select(RoleAssignment).where(
            RoleAssignment.user_id == user.id, RoleAssignment.role == "admin", RoleAssignment.ends_on.is_(None)
        )
    )
    if not assignment:
        raise click.ClickException(f"{user.email} no tiene el rol admin.")
    assignment.ends_on = date.today()
    db.session.commit()
    click.echo(f"Rol admin retirado de {user.email}.")


@unihub.command("activate-demo-accounts")
@click.option("--domain", required=True, help="Dominio de la universidad.")
def activate_demo_accounts(domain):
    """Activa una cuenta sintética por rol (decano, director, profesor, estudiante) con una
    contraseña aleatoria que no se muestra ni se guarda: solo sirve para que el rol admin
    pueda entrar a mirar como ese rol (routes.auth.impersonate), no para iniciar sesión normal.
    No toca rector ni admisiones (se crean aparte, con setup-university / create-admissions-user).
    """
    from ..auth.passwords import hash_secret

    university = _university(domain)
    roles = ("decano", "director", "profesor", "estudiante")
    activated = []
    for role in roles:
        already = db.session.scalar(
            select(User)
            .join(RoleAssignment, RoleAssignment.user_id == User.id)
            .where(
                RoleAssignment.university_id == university.id,
                RoleAssignment.role == role,
                RoleAssignment.ends_on.is_(None),
                User.status == "active",
            )
        )
        if already:
            continue
        user = db.session.scalar(
            select(User)
            .join(RoleAssignment, RoleAssignment.user_id == User.id)
            .where(
                RoleAssignment.university_id == university.id,
                RoleAssignment.role == role,
                RoleAssignment.ends_on.is_(None),
                User.status == "pending",
            )
            .order_by(User.email)
            .limit(1)
        )
        if not user:
            click.echo(f"  {role}: no hay ninguna cuenta pendiente que activar, se omite.")
            continue
        user.status = "active"
        user.password_hash = hash_secret(secrets.token_urlsafe(32))
        user.activation_code_hash = None
        user.activation_expires_at = None
        activated.append((role, user.email))
    db.session.commit()
    if not activated:
        click.echo("Ya había una cuenta activa por cada rol; no se cambió nada.")
        return
    click.echo("Cuentas activadas (solo entrables vía admin, su contraseña no se guardó):")
    for role, email in activated:
        click.echo(f"  {role}: {email}")


@unihub.command("create-admin-user")
@click.option("--domain", required=True, help="Dominio de la universidad, por ejemplo cul.edu.co.")
@click.option("--email", required=True, help="Correo dentro de ese dominio, por ejemplo superadmin@cul.edu.co.")
@click.option("--given-names", default="Admin")
@click.option("--first-surname", default="Plataforma")
def create_admin_user(domain, email, given_names, first_surname):
    """Crea una cuenta nueva con el rol admin y un código de activación (la persona elige su contraseña)."""
    university = _university(domain)
    email = normalize_email(email)
    if not email.endswith(f"@{university.email_domain}"):
        raise click.ClickException(f"El correo debe terminar en @{university.email_domain}.")
    if db.session.scalar(select(User).where(User.email == email)):
        raise click.ClickException(f"Ya existe una cuenta con el correo {email}.")
    profile = Profile(
        university_id=university.id,
        given_names=given_names,
        first_surname=first_surname,
        document_number=f"ADMIN-{secrets.token_hex(4)}",
    )
    db.session.add(profile)
    db.session.flush()
    user = User(university_id=university.id, profile_id=profile.id, email=email, status="pending")
    db.session.add(user)
    db.session.flush()
    db.session.add(RoleAssignment(user_id=user.id, role="admin", university_id=university.id, starts_on=date.today()))
    code = issue_activation_code(user)
    db.session.commit()
    click.echo(f"Cuenta admin creada: {email}")
    click.echo(f"Código de activación (se muestra una sola vez): {code}")


def register_cli(app: Flask) -> None:
    app.cli.add_command(unihub)
