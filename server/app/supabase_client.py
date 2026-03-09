from __future__ import annotations

import os
from functools import lru_cache

from supabase import Client, create_client


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


@lru_cache
def get_supabase() -> Client:
    url = _required_env("SUPABASE_URL")
    key = _required_env("SUPABASE_SERVICE_ROLE_KEY")
    return create_client(url, key)


def get_bucket() -> str:
    return os.getenv("SUPABASE_STORAGE_BUCKET", "uploads")

