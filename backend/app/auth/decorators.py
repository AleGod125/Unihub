"""Route guards. Use on every endpoint that returns institutional data."""
from __future__ import annotations

from functools import wraps
from typing import Callable

from ..core.errors import Forbidden
from .sessions import current_principal


def require_permission(*permissions: str) -> Callable:
    """Signed-in user holding every listed permission (401 if signed out, 403 if not allowed)."""

    def decorator(view: Callable) -> Callable:
        @wraps(view)
        def wrapper(*args, **kwargs):
            principal = current_principal()
            if not all(principal.can(p) for p in permissions):
                raise Forbidden()
            return view(*args, **kwargs)

        return wrapper

    return decorator


def login_required(view: Callable) -> Callable:
    @wraps(view)
    def wrapper(*args, **kwargs):
        current_principal()
        return view(*args, **kwargs)

    return wrapper
