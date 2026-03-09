from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class User(BaseModel):
    id: str
    email: str


class Category(BaseModel):
    id: str
    name: str
    template_text: str


class Upload(BaseModel):
    id: str
    user_id: str
    file_path: str
    original_filename: str
    mime_type: str
    created_at: datetime


class SavedPrompt(BaseModel):
    id: str
    user_id: str
    category_id: str
    prompt_text: str
    updated_at: datetime


class MockLoginRequest(BaseModel):
    email: str


class MockLoginResponse(BaseModel):
    token: str
    user: User


class GeneratePromptRequest(BaseModel):
    category_id: str
    upload_ids: list[str]


class SavePromptRequest(BaseModel):
    category_id: str
    prompt: str


class ErrorBody(BaseModel):
    message: str
    code: Optional[str] = None


class ErrorResponse(BaseModel):
    error: ErrorBody

