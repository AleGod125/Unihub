"""Sign-in: identify → (activate | password) → session cookie."""
from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, make_response
from sqlalchemy import select

from ..auth.principal import Principal
from ..auth.sessions import current_principal, end_session, start_session
from ..core.errors import Forbidden, NotFound
from ..extensions import db
from ..models import (
    AcademicPeriod,
    CourseSection,
    Faculty,
    Professor,
    Program,
    RoleAssignment,
    Student,
    University,
    User,
    UserSession,
)
from ..schemas.requests import ActivateRequest, IdentifyRequest, LoginRequest
from ..services import auth_service
from ._helpers import json_body

bp = Blueprint("auth", __name__)


def me_payload(principal: Principal, impersonator: User | None = None) -> dict:
    user = principal.user
    university = db.session.get(University, user.university_id)
    roles = []
    for r in principal.roles:
        entry = {"role": r.role}
        if r.faculty_id:
            entry["faculty"] = {"id": str(r.faculty_id), "name": db.session.get(Faculty, r.faculty_id).name}
        if r.program_id:
            entry["program"] = {"id": str(r.program_id), "name": db.session.get(Program, r.program_id).name}
        roles.append(entry)
    payload = {
        "user": {"id": str(user.id), "email": user.email, "name": user.profile.full_name},
        "university": {"name": university.name, "shortName": university.short_name, "domain": university.email_domain},
        "roles": roles,
        "primaryRole": principal.role_names[0] if principal.role_names else None,
        "permissions": sorted(principal.permissions),
    }
    if impersonator:
        payload["impersonatedBy"] = {"email": impersonator.email, "name": impersonator.profile.full_name}
    return payload


def _signed_in(user: User, impersonator: User | None = None) -> object:
    db.session.flush()
    response = make_response(jsonify(me_payload(Principal.for_user(user), impersonator)))
    start_session(user, response, impersonator_user_id=impersonator.id if impersonator else None)
    db.session.commit()
    return response


def _admin_identity() -> User | None:
    """The admin behind this session: itself, or whoever it is impersonating from.

    Re-checks the stored admin's own permission live (not just that the column is
    set), so a revoked admin loses the ability to switch again as soon as this runs,
    without waiting for every open impersonated session to expire.
    """
    principal = current_principal()
    if principal.can("accounts.impersonate"):
        return principal.user
    session: UserSession | None = g.get("user_session")
    if not session or not session.impersonator_user_id:
        return None
    admin_user = db.session.get(User, session.impersonator_user_id)
    if not admin_user or admin_user.status != "active":
        return None
    return admin_user if Principal.for_user(admin_user).can("accounts.impersonate") else None


@bp.post("/identify")
def identify():
    body = IdentifyRequest.model_validate(json_body())
    return jsonify(auth_service.identify(body.email))


@bp.post("/activate")
def activate():
    body = ActivateRequest.model_validate(json_body())
    user = auth_service.activate(body.email, body.password, body.activation_code)
    return _signed_in(user)


@bp.post("/login")
def login():
    body = LoginRequest.model_validate(json_body())
    user = auth_service.login(body.email, body.password)
    return _signed_in(user)


@bp.post("/logout")
def logout():
    response = make_response(jsonify({"status": "signed_out"}))
    end_session(response)
    db.session.commit()
    return response


@bp.get("/me")
def me():
    session: UserSession | None = g.get("user_session")
    impersonator = db.session.get(User, session.impersonator_user_id) if session and session.impersonator_user_id else None
    return jsonify(me_payload(current_principal(), impersonator))


@bp.get("/impersonation-targets")
def impersonation_targets():
    """Every active account per role (menos admin), for the admin to enter and look around as.

    Every match is listed, not just one per role: a university has several deans, directors,
    professors and students, each over a different faculty/program, so the admin needs to pick
    the one relevant to what they are testing, not whichever happened to come back first.
    """
    if not _admin_identity():
        raise Forbidden()
    rows = db.session.execute(
        select(User, RoleAssignment, Faculty, Program, Student)
        .join(RoleAssignment, RoleAssignment.user_id == User.id)
        .outerjoin(Faculty, Faculty.id == RoleAssignment.faculty_id)
        .outerjoin(Program, Program.id == RoleAssignment.program_id)
        .outerjoin(Professor, Professor.profile_id == User.profile_id)
        .outerjoin(Student, Student.profile_id == User.profile_id)
        .where(RoleAssignment.ends_on.is_(None), RoleAssignment.role != "admin", User.status == "active")
        .order_by(RoleAssignment.role, User.email)
    ).all()
    out = []
    for user, role_assignment, faculty, program, student in rows:
        scope = None
        if role_assignment.role == "decano" and faculty:
            scope = faculty.name
        elif role_assignment.role == "director" and program:
            scope = program.name
        elif role_assignment.role == "estudiante" and student:
            scope = db.session.get(Program, student.program_id).name
        entry = {"email": user.email, "name": user.profile.full_name, "role": role_assignment.role}
        if scope:
            entry["scope"] = scope
        out.append(entry)
    # A professor's scope (which programs they currently teach) comes from their sections, not the
    # role assignment: add it in a second, cheap pass instead of an outer join that would multiply rows.
    prof_rows = {e["email"]: e for e in out if e["role"] == "profesor"}
    if prof_rows:
        programs_by_email = db.session.execute(
            select(User.email, Program.name)
            .join(Professor, Professor.profile_id == User.profile_id)
            .join(CourseSection, CourseSection.professor_id == Professor.id)
            .join(Program, Program.id == CourseSection.program_id)
            .join(AcademicPeriod, AcademicPeriod.id == CourseSection.period_id)
            .where(User.email.in_(prof_rows), AcademicPeriod.is_current.is_(True))
            .distinct()
        ).all()
        by_email: dict[str, list[str]] = {}
        for email, name in programs_by_email:
            by_email.setdefault(email, []).append(name)
        for email, names in by_email.items():
            prof_rows[email]["scope"] = ", ".join(sorted(set(names)))
    return jsonify(out)


@bp.post("/impersonate")
def impersonate():
    """El admin entra a la cuenta dada sin contraseña, para ver la plataforma como ese rol."""
    admin_user = _admin_identity()
    if not admin_user:
        raise Forbidden()
    email = str(json_body().get("email", "")).strip().lower()
    target = db.session.scalar(select(User).where(User.email == email, User.status == "active"))
    if not target:
        raise NotFound("Esa cuenta no existe.")
    return _signed_in(target, impersonator=admin_user)


@bp.post("/stop-impersonating")
def stop_impersonating():
    """Vuelve a la cuenta admin desde la que se entró a mirar otro rol."""
    admin_user = _admin_identity()
    if not admin_user:
        raise Forbidden()
    return _signed_in(admin_user)


@bp.get("/dev-accounts")
def dev_accounts():
    """Un ejemplo de cuenta activa por rol, solo en desarrollo: para saltar entre roles sin password."""
    if not (current_app.debug and current_app.config.get("DEV_ACCOUNT_SWITCH")):
        raise NotFound()
    rows = db.session.execute(
        select(User, RoleAssignment.role)
        .join(RoleAssignment, RoleAssignment.user_id == User.id)
        .where(RoleAssignment.ends_on.is_(None), User.status == "active")
        .order_by(RoleAssignment.role)
    ).all()
    by_role: dict[str, dict] = {}
    for user, role in rows:
        by_role.setdefault(role, {"email": user.email, "name": user.profile.full_name, "role": role})
    return jsonify(list(by_role.values()))


@bp.post("/dev-switch")
def dev_switch():
    """Entra a la cuenta dada sin password, solo en desarrollo."""
    if not (current_app.debug and current_app.config.get("DEV_ACCOUNT_SWITCH")):
        raise NotFound()
    email = str(json_body().get("email", "")).strip().lower()
    user = db.session.scalar(select(User).where(User.email == email))
    if not user:
        raise NotFound("Esa cuenta no existe.")
    return _signed_in(user)
