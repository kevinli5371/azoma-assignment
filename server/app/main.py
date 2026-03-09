from __future__ import annotations

import os
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .auth import get_current_user, get_or_create_user, issue_mock_token
from .jobs import JOBS, Job
from .models import (
    GeneratePromptRequest,
    MockLoginRequest,
    MockLoginResponse,
    SavePromptRequest,
    User,
)
from .supabase_client import get_bucket, get_supabase
from .llm_client import build_system_prompt_with_llm

try:
    from dotenv import load_dotenv  # type: ignore

    load_dotenv()
except Exception:
    pass


app = FastAPI(title="Agent Prompt Builder MVP")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _error(status: int, message: str, code: str | None = None):
    body = {"error": {"message": message}}
    if code:
        body["error"]["code"] = code
    raise HTTPException(status_code=status, detail=body)


@app.on_event("startup")
def on_startup():
    # Validate Supabase config early + seed categories if empty
    sb = get_supabase()

    existing = sb.table("categories").select("id").limit(1).execute()
    existing_data = getattr(existing, "data", None) or []
    if not existing_data:
        sb.table("categories").upsert(
            [
                {
                    "id": "content-creation",
                    "name": "Content Creation",
                    "template_text": (
                        "You are a Content Creation agent.\n"
                        "Use the following context to write in the required style:\n\n{file_content}\n"
                    ),
                },
                {
                    "id": "listing-optimization",
                    "name": "Listing Optimization",
                    "template_text": (
                        "You are a Listing Optimization agent.\n"
                        "Optimize listings using this context:\n\n{file_content}\n"
                    ),
                },
            ],
            on_conflict="id",
        ).execute()


@app.post("/auth/mock-login", response_model=MockLoginResponse)
def mock_login(body: MockLoginRequest):
    if not body.email.strip():
        _error(400, "Email is required", "bad_request")
    user = get_or_create_user(body.email)
    token = issue_mock_token(user.id)
    return MockLoginResponse(token=token, user=user)


@app.get("/me", response_model=User)
def me(user: User = Depends(get_current_user)):
    return user


@app.get("/categories")
def categories(user: User = Depends(get_current_user)):
    sb = get_supabase()
    res = sb.table("categories").select("id,name,template_text").order("name").execute()
    cats = getattr(res, "data", None) or []
    return {"categories": cats}


@app.post("/upload")
async def upload(
    files: Annotated[list[UploadFile], File(...)],
    user: User = Depends(get_current_user),
):
    if not files:
        _error(400, "At least one file is required", "bad_request")

    sb = get_supabase()
    bucket = get_bucket()

    created: list[dict] = []
    for f in files:
        upload_id = uuid.uuid4().hex
        safe_name = os.path.basename(f.filename or "upload.bin")
        rel_path = f"{user.id}/{upload_id}/{safe_name}"

        data = await f.read()

        # Upload to Supabase Storage
        sb.storage.from_(bucket).upload(
            rel_path,
            data,
            file_options={"content-type": f.content_type or "application/octet-stream", "upsert": False},
        )

        inserted = sb.table("uploads").insert(
            {
                "id": upload_id,
                "user_id": user.id,
                "file_path": rel_path,
                "original_filename": safe_name,
                "mime_type": f.content_type or "application/octet-stream",
                "created_at": datetime.utcnow().isoformat(),
            }
        ).execute()
        ins_data = getattr(inserted, "data", None) or []
        created.append(ins_data[0] if ins_data else {"id": upload_id, "user_id": user.id, "file_path": rel_path})

    return {"uploads": created}


def _extract_text_from_storage(file_path: str, original_filename: str, mime_type: str) -> str:
    # TXT and PDF support.
    sb = get_supabase()
    bucket = get_bucket()
    raw = sb.storage.from_(bucket).download(file_path)

    mt = (mime_type or "").lower()
    suffix = os.path.splitext(original_filename)[1].lower()
    if mt.startswith("text/") or suffix in {".txt", ".md"}:
        return raw.decode("utf-8", errors="replace")

    if mt == "application/pdf" or suffix == ".pdf":
        try:
            import fitz  # type: ignore

            doc = fitz.open(stream=raw, filetype="pdf")
            parts: list[str] = []
            for page in doc:
                text = page.get_text("text")
                if text:
                    parts.append(text)
            doc.close()
            text_all = "\n".join(parts).strip()
            if not text_all:
                raise RuntimeError("PDF contained no extractable text.")
            return text_all
        except Exception as e:
            raise RuntimeError(f"Failed to extract text from PDF '{original_filename}': {e}") from e

    raise RuntimeError(f"Unsupported file type for extraction: {original_filename} ({mime_type})")


def _tidy_text(raw: str) -> str:
    """Normalize line breaks while keeping readable paragraphs and lists."""
    import re

    text = raw.replace("\r\n", "\n").replace("\r", "\n")

    # Join bullet markers on their own line with the following line:
    #  "•\nSome text" -> "- Some text"
    text = re.sub(r"^\s*•\s*\n\s*(\S.*)$", r"- \1", text, flags=re.MULTILINE)

    # Convert remaining leading bullets to "- " but keep them on their own lines.
    text = re.sub(r"^\s*•\s*", "- ", text, flags=re.MULTILINE)

    # Collapse runs of >2 blank lines down to a maximum of one blank line between paragraphs.
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Strip trailing spaces on each line.
    lines = [ln.rstrip() for ln in text.split("\n")]
    return "\n".join(lines).strip()

def _render_prompt(template_text: str, file_content: str) -> str:
    if "{file_content}" in template_text:
        return template_text.replace("{file_content}", file_content)
    return f"{template_text.rstrip()}\n\n{file_content}".strip() + "\n"


def _generate_job(job_id: str, user_id: str, category_id: str, upload_ids: list[str]):
    job = JOBS.get(job_id)
    if not job:
        return
    job.status = "running"

    try:
        sb = get_supabase()
        cat_res = sb.table("categories").select("id,template_text").eq("id", category_id).limit(1).execute()
        cat_data = getattr(cat_res, "data", None) or []
        if not cat_data:
            raise RuntimeError("Unknown category")
        template_text = cat_data[0]["template_text"]

        uploads_res = (
            sb.table("uploads")
            .select("id,user_id,file_path,original_filename,mime_type")
            .eq("user_id", user_id)
            .in_("id", upload_ids)
            .execute()
        )
        uploads = getattr(uploads_res, "data", None) or []
        if len(uploads) != len(upload_ids):
            raise RuntimeError("One or more uploads were not found for this user")

        parts: list[str] = []
        for u in uploads:
            text = _extract_text_from_storage(u["file_path"], u["original_filename"], u["mime_type"])
            text = _tidy_text(text)
            if not text:
                continue
            # basic truncation
            if len(text) > 8000:
                text = text[:8000] + "\n...[truncated]"
            parts.append(f"--- {u['original_filename']} ---\n{text}")

        file_content = "\n\n".join(parts).strip()
        if not file_content:
            raise RuntimeError("No extractable text found in uploads (MVP supports TXT reliably).")

        # Prefer an LLM-composed system prompt if OpenAI is configured.
        system_prompt = build_system_prompt_with_llm(
            template_text=template_text,
            file_content=file_content,
            category_id=category_id,
        )

        prompt = system_prompt or _render_prompt(template_text, file_content)
        job.status = "succeeded"
        job.prompt = prompt
    except Exception as e:
        job.status = "failed"
        job.error = str(e)


@app.post("/prompts/generate")
def prompts_generate(
    body: GeneratePromptRequest,
    bg: BackgroundTasks,
    user: User = Depends(get_current_user),
):
    if not body.category_id:
        _error(400, "category_id is required", "bad_request")
    if not body.upload_ids:
        _error(400, "upload_ids must be non-empty", "bad_request")

    sb = get_supabase()
    cat = sb.table("categories").select("id").eq("id", body.category_id).limit(1).execute()
    cat_data = getattr(cat, "data", None) or []
    if not cat_data:
        _error(404, "Category not found", "not_found")

    # Ownership check
    uploads = (
        sb.table("uploads")
        .select("id")
        .eq("user_id", user.id)
        .in_("id", body.upload_ids)
        .execute()
    )
    uploads_data = getattr(uploads, "data", None) or []
    if len(uploads_data) != len(body.upload_ids):
        _error(403, "One or more uploads do not belong to the current user", "forbidden")

    job_id = uuid.uuid4().hex
    JOBS[job_id] = Job(id=job_id, status="queued")
    bg.add_task(_generate_job, job_id, user.id, body.category_id, body.upload_ids)
    return {"job_id": job_id}


@app.get("/jobs/{job_id}")
def job_status(job_id: str, user: User = Depends(get_current_user)):
    job = JOBS.get(job_id)
    if not job:
        _error(404, "Job not found", "not_found")
    return {"job": {"id": job.id, "status": job.status, "prompt": job.prompt, "error": job.error}}


@app.get("/prompts")
def load_prompt(category_id: str, user: User = Depends(get_current_user)):
    sb = get_supabase()
    res = (
        sb.table("saved_prompts")
        .select("category_id,prompt_text,updated_at")
        .eq("user_id", user.id)
        .eq("category_id", category_id)
        .limit(1)
        .execute()
    )
    data = getattr(res, "data", None) or []
    if not data:
        return {"saved": None}
    return {
        "saved": {
            "category_id": data[0]["category_id"],
            "prompt": data[0]["prompt_text"],
            "updated_at": data[0]["updated_at"],
        }
    }


@app.post("/prompts")
def save_prompt(
    body: SavePromptRequest,
    user: User = Depends(get_current_user),
):
    sb = get_supabase()
    cat = sb.table("categories").select("id").eq("id", body.category_id).limit(1).execute()
    cat_data = getattr(cat, "data", None) or []
    if not cat_data:
        _error(404, "Category not found", "not_found")

    now = datetime.utcnow().isoformat()
    payload = {
        "id": uuid.uuid4().hex,
        "user_id": user.id,
        "category_id": body.category_id,
        "prompt_text": body.prompt,
        "updated_at": now,
    }

    saved_res = sb.table("saved_prompts").upsert(payload, on_conflict="user_id,category_id").execute()
    saved_data = getattr(saved_res, "data", None) or []
    saved_row = saved_data[0] if saved_data else payload

    return {
        "saved": {
            "category_id": saved_row["category_id"],
            "prompt": saved_row["prompt_text"],
            "updated_at": saved_row.get("updated_at", now),
        }
    }

