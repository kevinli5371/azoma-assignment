from __future__ import annotations

import hashlib
from fastapi import Header, HTTPException

from .models import User
from .supabase_client import get_supabase


TOKEN_PREFIX = "mock-"


def _stable_user_id(email: str) -> str:
    # stable, deterministic ID for MVP/demo purposes
    h = hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()
    return h[:16]


def issue_mock_token(user_id: str) -> str:
    return f"{TOKEN_PREFIX}{user_id}"


def parse_mock_token(auth_header: str | None) -> str | None:
    if not auth_header:
        return None
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header.removeprefix("Bearer ").strip()
    if not token.startswith(TOKEN_PREFIX):
        return None
    return token.removeprefix(TOKEN_PREFIX)


def get_current_user(
    authorization: str | None = Header(default=None),
) -> User:
    user_id = parse_mock_token(authorization)
    if not user_id:
        raise HTTPException(status_code=401, detail={"error": {"message": "Missing or invalid token"}})
    sb = get_supabase()
    res = sb.table("users").select("id,email").eq("id", user_id).limit(1).execute()
    data = getattr(res, "data", None) or []
    if not data:
        raise HTTPException(status_code=401, detail={"error": {"message": "Unknown user"}})
    return User(**data[0])


def get_or_create_user(email: str) -> User:
    email = email.strip().lower()
    sb = get_supabase()

    existing = sb.table("users").select("id,email").eq("email", email).limit(1).execute()
    existing_data = getattr(existing, "data", None) or []
    if existing_data:
        return User(**existing_data[0])

    user = User(id=_stable_user_id(email), email=email)
    inserted = sb.table("users").insert({"id": user.id, "email": user.email}).execute()
    ins_data = getattr(inserted, "data", None) or []
    if not ins_data:
        # if unique constraint raced, re-fetch
        again = sb.table("users").select("id,email").eq("email", email).limit(1).execute()
        again_data = getattr(again, "data", None) or []
        if again_data:
            return User(**again_data[0])
        raise HTTPException(status_code=500, detail={"error": {"message": "Failed to create user"}})
    return User(**ins_data[0])

