"""What each role may do. Data visibility is narrowed separately by Scope.

Permissions answer "can this role use this feature at all?"; the scope answers
"over which faculties, programs, groups or records?". Every endpoint checks
both, so knowing a URL is never enough.
"""
from __future__ import annotations

# Shared by everyone with an account.
_EVERYONE = {"messages.use", "notifications.read"}

PERMISSIONS: dict[str, frozenset[str]] = {
    "rector": frozenset(
        _EVERYONE
        | {
            "metrics.university",
            "metrics.faculty",
            "metrics.program",
            "faculties.read",
            "faculties.manage",
            "deans.assign",
            "directors.assign",
            # Hiring, reassigning and firing decanos, directores and profesores.
            "people.manage",
            "programs.read",
            "curriculum.read",
            "curriculum.manage",
            "performance.read",
            "students.read",
            "professors.read",
            "programs.manage",
            # Billing is visible to rector (whole university), decano (faculty) and director (program);
            # Scope narrows the data. Editing tuition belongs to the rector only.
            "finance.read",
            "finance.manage",
            # Bulk-loading people from a spreadsheet instead of one form at a time.
            "people.import",
            # Opening and closing enrolment for a period.
            "periods.manage",
            "offer.read",
            "sections.read",
            "ratings.read",
            "alerts.read",
            # Admissions records (photos included) are readable by the rector; only Admisiones creates them.
            "admissions.read",
        }
    ),
    "decano": frozenset(
        _EVERYONE
        | {
            "metrics.faculty",
            "metrics.program",
            "faculties.read",
            "programs.read",
            "curriculum.read",
            "performance.read",
            "students.read",
            "finance.read",
            "professors.read",
            "offer.read",
            "sections.read",
            "ratings.read",
            "alerts.read",
        }
    ),
    "director": frozenset(
        _EVERYONE
        | {
            # Needed by the shared students directory filter; the scope still returns no faculty.
            "faculties.read",
            "metrics.program",
            "programs.read",
            "curriculum.read",
            "curriculum.manage",
            "performance.read",
            "students.read",
            "finance.read",
            "professors.read",
            # Groups, timetables, professor assignment and publication.
            "offer.read",
            "offer.manage",
            "sections.read",
            "ratings.read",
            "alerts.read",
        }
    ),
    "profesor": frozenset(
        _EVERYONE
        | {
            "students.read",
            "sections.read",
            # Assessments, grades, attendance, activities and meetings of their own groups.
            "teaching.manage",
            "alerts.read",
            "ratings.own",
        }
    ),
    "admisiones": frozenset(_EVERYONE | {"admissions.read", "admissions.manage"}),
    # Not a real academic role: only lets its holder enter any other account to look
    # around (see routes.auth.impersonate). Granted by `flask unihub grant-admin`, never
    # through the API, so only someone with shell access to the server can create one.
    "admin": frozenset(_EVERYONE | {"accounts.impersonate"}),
    "estudiante": frozenset(
        _EVERYONE
        | {
            "enrollment.self",
            "coursework.self",
            "ratings.submit",
        }
    ),
}


def permissions_for(roles: list[str]) -> frozenset[str]:
    granted: set[str] = set()
    for role in roles:
        granted |= PERMISSIONS.get(role, frozenset())
    return frozenset(granted)
