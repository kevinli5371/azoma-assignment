# Agent Settings File Upload & Prompt Builder — Design Doc

## Problem Context

Users of AI-powered agents need to customize system prompts to align agent behavior with their specific context—brand voice, product catalogs, style guidelines, or domain knowledge. Today, users either:

- **Manually craft prompts** — Time-consuming, error-prone, and difficult to maintain as context changes
- **Copy-paste content** — Tedious for large documents; token limits and formatting become issues
- **Use generic prompts** — Agents lack domain-specific context, leading to generic or off-brand outputs

There is no unified way to **upload context files**, **generate category-specific prompts**, and **persist them per user and category**. This creates friction for teams that want to scale agent customization across use cases (e.g., Content Creation, Listing Optimization) without rebuilding prompts from scratch each time.

**Current state:** Ad-hoc or manual prompt management. No structured flow from file upload → prompt generation → storage.

**Pain points:**
- No reusable templates per agent category
- Context scattered across documents, not systematically ingested
- No single source of truth for “saved” prompts per user/category

---

## Proposed Solution

A **File Upload & Prompt Builder** system that:

1. Lets users select an AI agent category (e.g., Content Creation, Listing Optimization)
2. Accepts one or more file uploads containing context (PDFs, docs, text, etc.)
3. Generates a category-specific system prompt by combining:
   - A category template
   - Extracted/processed content from uploaded files
4. Persists the generated prompt per user and per category for reuse

**Differentiators:**
- **Category-driven** — Prompts are tailored to agent type, not one-size-fits-all
- **File-aware** — Context is pulled from uploaded files instead of manual copy-paste
- **Persistent** — Users save and reuse prompts without regenerating each time

---

## Goals and Non-Goals

### Goals

- **Category selection** — Users can choose from a defined set of agent categories (Content Creation, Listing Optimization, etc.)
- **Multi-file upload** — Support one or more files per session; define supported formats (e.g., PDF, DOCX, TXT, CSV)
- **Prompt generation** — System produces a coherent system prompt from category template + file contents
- **Per-user, per-category storage** — Each user has one saved prompt per category; updates overwrite previous
- **High-level architecture** — Clear separation of frontend, backend, and storage responsibilities
- **Scalable design** — Architecture supports adding new categories and file types without major refactors

### Non-Goals

- **Real-time streaming generation** — Initial design assumes synchronous or near-synchronous prompt generation; streaming can be a future enhancement
- **Version history** — Single “current” prompt per user/category; no versioning or rollback in v1
- **Collaborative editing** — Prompts are user-scoped; no shared editing or approval workflows
- **LLM fine-tuning** — System generates prompts only; no model fine-tuning or embedding-based retrieval

---

## Design

### High-Level Architecture

The system is composed of three main layers: **Frontend**, **Backend**, and **Data Storage**. The flow is request-driven: user actions trigger API calls, which orchestrate file processing and prompt generation before persisting results.

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              FRONTEND (Web App)                                  │
├─────────────────────────────────────────────────────────────────────────────────┤
│  • Category selector (dropdown / cards)                                          │
│  • File upload (drag-drop, multi-file)                                           │
│  • Prompt preview & edit (read-only or editable)                                  │
│  • Save / Regenerate actions                                                     │
└─────────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        │ HTTPS / REST
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              BACKEND (API + Services)                             │
├─────────────────────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ Upload API   │  │ Prompt Gen   │  │ Save/Load    │  │ Category Templates   │  │
│  │ (receive,    │  │ Service      │  │ API          │  │ (per-category        │  │
│  │  validate)   │  │ (template +  │  │              │  │  prompt skeletons)   │  │
│  │              │  │  file text)  │  │              │  │                      │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────────┬───────────┘  │
│         │                 │                 │                      │              │
│         └────────────────┴─────────────────┴──────────────────────┘              │
└─────────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        │ Read/Write
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              DATA STORAGE                                         │
├─────────────────────────────────────────────────────────────────────────────────┤
│  • Object Storage (S3/GCS): uploaded files (raw + optional processed cache)       │
│  • Database (Postgres): users, categories, saved prompts, metadata                │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

### Frontend Responsibilities

| Responsibility | Description |
|----------------|-------------|
| **Category selection** | Render category options (dropdown, cards, or tabs). Send selected category ID to backend. |
| **File upload UI** | Drag-and-drop or file picker; support multi-file. Validate client-side (type, size) before upload. |
| **Upload orchestration** | Upload files to backend (or pre-signed URL); receive file IDs or URLs for prompt generation. |
| **Prompt display** | Show generated prompt in a text area. Optionally allow inline edits before save. |
| **Save / Regenerate** | Trigger save (persist prompt) or regenerate (re-run generation with same/different files). |
| **Loading & error states** | Handle async uploads, generation latency, and API errors. |

**Key flows:**
- **New prompt:** Select category → Upload files → Click "Generate" → Preview → Save
- **Load existing:** Select category → Fetch saved prompt (if any) → Display; user can regenerate or edit

---

### Backend Responsibilities

| Component | Responsibility |
|-----------|----------------|
| **Upload API** | Accept multipart file uploads; validate type/size; store in object storage; return file references (IDs or paths). |
| **File processing** | Extract text from supported formats (PDF, DOCX, TXT, etc.). Use libraries (e.g., PyMuPDF, python-docx) or external services. Optionally cache extracted text. |
| **Category templates** | Store per-category prompt skeletons (e.g., "You are a {category} agent. Use the following context: {file_content}"). Templates define structure and placeholders. |
| **Prompt generation service** | Combine template + extracted file content. Optionally use an LLM to summarize or structure content before injection. Return final prompt string. |
| **Save/Load API** | `GET /prompts?user_id=&category_id=` → return saved prompt. `POST /prompts` → save prompt for user + category (upsert). |
| **Auth** | Validate user identity (JWT, session) for all endpoints. Ensure users only access their own prompts. |

**Request paths:**

1. **Upload files:** `POST /upload` → returns `{ file_ids: [...] }`
2. **Generate prompt:** `POST /prompts/generate` with `{ category_id, file_ids }` → returns `{ prompt: "..." }`
3. **Save prompt:** `POST /prompts` with `{ category_id, prompt }` → upsert
4. **Load prompt:** `GET /prompts?category_id=` → returns `{ prompt: "..." }` or 404

---

### Data Storage

| Store | Purpose | Key Data |
|-------|---------|----------|
| **Object storage (S3/GCS)** | Raw uploaded files; optional cache of extracted text | `{user_id}/{upload_id}/{filename}` |
| **Database (Postgres)** | Users, categories, saved prompts, upload metadata | See schema below |

**Proposed schema (simplified):**

```
users
  id, email, ...

categories
  id, name, template_text, ...

uploads
  id, user_id, file_path, original_filename, mime_type, created_at

saved_prompts
  id, user_id, category_id, prompt_text, updated_at
  UNIQUE(user_id, category_id)  -- one prompt per user per category
```

**Storage flow:**
- Files → object storage; metadata (path, user, upload_id) → `uploads` table
- Generated prompt → returned to client; on save → upsert into `saved_prompts`
- Category templates → stored in `categories` or a config store (DB or file)

---

### Data Flow Summary

```
User selects category
       │
       ▼
User uploads files ──► Backend validates & stores in S3
       │                      │
       │                      ▼
       │              Extract text (PDF, DOCX, etc.)
       │                      │
       ▼                      ▼
User clicks "Generate" ──► Backend: template + file text → prompt
       │                      │
       │                      ▼
       ▼              Return prompt to frontend
User previews/edits
       │
       ▼
User clicks "Save" ──► Backend upserts saved_prompts(user_id, category_id, prompt)
```

---

## Alternatives Considered

### 1. Client-side prompt generation (no backend processing)

**Idea:** Extract text in the browser (e.g., PDF.js) and build prompt entirely on the client.

**Rejected because:** 
- Heavy client-side dependencies; inconsistent support for DOCX/other formats
- Templates and logic would be exposed; harder to update without redeploying frontend
- No centralized control over prompt quality or abuse

### 2. LLM-based extraction and summarization for every generation

**Idea:** Always run uploaded files through an LLM to summarize before injecting into template.

**Rejected for v1 because:**
- Adds latency and cost to every generation
- Raw extraction (PDF → text) is sufficient for many use cases
- Can be added later as an optional "summarize context" step

### 3. Version history for prompts

**Idea:** Store multiple versions per user/category with timestamps.

**Deferred because:**
- Increases complexity (version selection UI, storage, API)
- Single "current" prompt meets initial requirements
- Can be introduced in a follow-up iteration

### 4. Embedding-based retrieval instead of full file injection

**Idea:** Embed file chunks; at runtime, retrieve relevant chunks for the prompt.

**Rejected for this scope because:**
- Assignment focuses on prompt generation and storage, not runtime retrieval
- Full file injection is simpler and sufficient for many agent categories
- RAG-style retrieval could be a future enhancement

---

## Open Questions

1. **File size and token limits** — What max file size and total token budget should we enforce? Should we truncate or summarize when content exceeds a threshold?

2. **Supported file types** — Start with PDF + TXT only, or include DOCX, CSV, Markdown? Each format may require different extraction libraries.

3. **Template ownership** — Are category templates managed by admins (internal) or configurable by users? Affects whether templates live in DB vs. config files.

4. **Edit-before-save** — Should users be able to manually edit the generated prompt before saving, or is it always system-generated only?

5. **Regeneration with different files** — When user uploads new files and regenerates, do we replace the previous upload references or keep a history of which files were used?

---

## Parties Involved

- **Backend engineer** — API, file processing, prompt generation service, DB schema
- **Frontend engineer** — Upload UI, category selector, prompt preview, save/load flows
- **Product** — Category definitions, template content, UX for edit vs. read-only
- **DevOps/Infra** — Object storage setup, DB provisioning, deployment

---

## Timeline and Milestones

| Phase | Milestone | Duration (est.) |
|-------|-----------|-----------------|
| 1 | Design review, schema finalization, API spec | 1 week |
| 2 | Backend: upload API, file processing, object storage | 2 weeks |
| 3 | Backend: prompt generation service, save/load API | 1–2 weeks |
| 4 | Frontend: category selector, upload UI, prompt preview | 2 weeks |
| 5 | Integration, E2E testing, security review | 1 week |
| 6 | Launch (beta) | — |

---

## Appendix

### Architecture Diagram (Visual)

![High-Level Architecture](assets/architecture-diagram.png)

### A. Example Category Templates

**Content Creation:**
```
You are a content creation agent. Your role is to produce on-brand content based on the following context.

CONTEXT FROM UPLOADED FILES:
{file_content}

Use this context to inform tone, terminology, and examples. Stay consistent with the brand voice described above.
```

**Listing Optimization:**
```
You are a listing optimization agent. Your goal is to improve product listings for clarity and conversion.

REFERENCE MATERIAL:
{file_content}

Use the above (style guide, product specs, best practices) to optimize listing titles and descriptions.
```

### B. Supported File Types (Proposed v1)

| Type | Extension | Extraction approach |
|------|-----------|----------------------|
| Plain text | .txt | Direct read |
| PDF | .pdf | PyMuPDF / pdfplumber |
| Word | .docx | python-docx |
| CSV | .csv | Parse; include as structured context or table |

### C. Architecture Diagram (Mermaid)

```mermaid
flowchart TB
    subgraph Frontend
        A[Category Selector]
        B[File Upload]
        C[Prompt Preview]
        D[Save / Regenerate]
    end

    subgraph Backend
        E[Upload API]
        F[File Processor]
        G[Prompt Generator]
        H[Save/Load API]
        I[Category Templates]
    end

    subgraph Storage
        J[(Postgres)]
        K[(S3/GCS)]
    end

    A --> H
    B --> E
    C --> D
    D --> H
    E --> F
    E --> K
    F --> G
    G --> I
    H --> J
```
