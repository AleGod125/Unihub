"""Small JSON shapes shared by several endpoints."""
from __future__ import annotations

from ..models import Profile, User


def person(profile: Profile | None, user: User | None = None) -> dict | None:
    if not profile:
        return None
    resolved_user = user or profile.user
    return {
        "profileId": str(profile.id),
        "name": profile.full_name,
        "email": resolved_user.email if resolved_user else None,
        # Lets the caller open a conversation with this person (POST /conversations takes a user id, not a profile id).
        "userId": str(resolved_user.id) if resolved_user else None,
    }
