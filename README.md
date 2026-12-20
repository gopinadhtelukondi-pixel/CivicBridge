# CivicBridge

CivicBridge is a FastAPI and React application for answering civic questions from a curated document collection.

## Current implementation

- Citizen registration, login, profile retrieval, JWT authentication, and Argon2 password hashing.
- Admin-only registered-user listing, role changes, and account activation controls.
- Citizen-owned conversation history, message storage, and conversation deletion.
- An authenticated question flow that returns an answer and source citations from the RAG service.
- A React landing page, authentication forms, citizen chat, and admin user management view.
- Department administration, officer assignment, and server-enforced department document access.
- Admin upload/review/reject/delete/reprocess flows for PDF, DOCX, TXT, and CSV documents.
- Private Supabase Storage for uploaded originals, with temporary downloads for extraction and OCR.
- Approved document extraction, chunking, pgvector indexing, version replacement, and version-aware retrieval.
- Alembic baseline and additive migrations that preserve existing SQLite records.
- Profile pages and a department-backed officer workspace.
- Basic per-IP rate limits for registration, login, and questions.

The process-local rate limiter is intended for local and single-process deployments. Use a shared rate-limit store for multi-worker production. External MCP retrieval is not connected because no trusted external source is configured. When approved documents and configured official sources do not provide an answer, Gemini still responds from general knowledge and the UI marks the answer as unverified.

## Requirements

- Python 3.11 or newer and Node.js 20 or newer.
- PostgreSQL with the `vector` extension for persistent semantic search. Local SQLite remains available for development and automated tests.
- A Gemini API key. Government answers use approved documents stored in pgvector, with optional official web search fallback.
- An optional JSON government search provider for official web fallback; when no official evidence is available, Gemini answers from general knowledge and the response is marked unverified.
- Tesseract OCR and Poppler only if scanned-PDF OCR is used.

## Configure

Copy `backend/.env.example` to `backend/.env` and set a unique `JWT_SECRET_KEY` and `GOOGLE_API_KEY`. Keep secrets out of source control. Copy `frontend/.env.example` to `frontend/.env` if the API is not at the default local URL.

For persistent uploaded files, set backend-only `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and `SUPABASE_STORAGE_BUCKET=civicbridge-documents`. Use the service-role key only in the backend environment. Keep the existing bucket private. When these Supabase Storage values are blank, local development uses the configured `UPLOAD_DIRECTORY` on disk.

## Start the backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Apply migrations before starting the API:

```powershell
alembic upgrade head
```

Then run:

```powershell
uvicorn app.main:app --reload
```

This is additive and preserves existing user, conversation, and document rows. The API is available at `http://127.0.0.1:8000`; interactive API documentation is at `/docs`. Create the initial admin account after migrations with `python -m app.create_admin` from the `backend` folder.

## Start the frontend

```powershell
cd frontend
npm install
npm run dev
```

The browser app runs at `http://localhost:5173`. Register a citizen account to use chat. Admin accounts must be created with the CLI command above.

## API routes currently used by the frontend

- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/auth/me`
- `POST /api/ask`
- `GET /api/conversations`
- `GET /api/conversations/{conversation_id}`
- `DELETE /api/conversations/{conversation_id}`
- `GET /api/admin/users`
- `PATCH /api/admin/users/{user_id}/role`
- `PATCH /api/admin/users/{user_id}/status`
- `PATCH /api/admin/users/{user_id}/department`
- `GET|POST /api/admin/departments`
- `PATCH|DELETE /api/admin/departments/{department_id}`
- `GET /api/officer/department`
- `GET /api/officer/documents/{document_id}/download`
- `GET /api/conversations` (scoped to the signed-in user's current role and department)
- `GET /api/admin/documents`
- `POST /api/admin/documents/upload`
- `POST /api/admin/documents/{document_id}/approve`
- `POST /api/admin/documents/{document_id}/reject`
- `POST /api/admin/documents/{document_id}/reprocess`
- `DELETE /api/admin/documents/{document_id}`

## Data and migrations

Alembic owns schema creation and updates; the API does not alter the database automatically. For Supabase, set `DATABASE_URL` to its PostgreSQL connection string and enable the `vector` extension. Migration `0005_pgvector_document_chunks` creates the vector table and cosine index. Apply it with `alembic upgrade head` after backing up a non-development database. The migration does not alter user, conversation, department, document, or authentication tables. Existing documents remain pending after migration and must be reviewed and indexed before they become retrievable. If an older database has conversations without an owner column, the migration adds a nullable owner field and retains those rows; ownerless legacy conversations are not exposed through user history endpoints. Officer conversations are scoped to the department active when they were created.

## Uploaded document storage

The upload endpoint validates the incoming bytes, temporarily writes them for format and readability checks, then stores the original in the private `civicbridge-documents` Supabase bucket when `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` are configured. PostgreSQL keeps the bucket-relative object path in `documents.file_path`. During approval or reprocessing, the backend downloads the object to a temporary file, extracts and indexes its text, then removes the temporary file. Authorized officer downloads are streamed through the backend after the existing department and approval checks. The API does not return private bucket URLs.

The existing bucket can remain private and needs no public access policy. The backend service-role key is used only by the server and must not be added to any `VITE_*` variable. For local development, leaving both Supabase Storage credentials blank uses `UPLOAD_DIRECTORY`. Before deploying to Render, add `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and `SUPABASE_STORAGE_BUCKET=civicbridge-documents` to the backend service's environment settings. Do not add the service-role key to the frontend service.

## Hybrid question answering

`POST /api/ask` classifies a question as general, government, or mixed. General questions use Gemini's general knowledge without retrieval. Government questions use only approved, processed, currently valid documents allowed for the signed-in user; low-similarity internal matches are filtered using `RAG_RELEVANCE_THRESHOLD` (default `0.25`). If that evidence is missing, CivicBridge can query the optional provider configured with `GOVERNMENT_SEARCH_URL`. The provider must return JSON shaped like `{"results":[{"title":"...","url":"https://service.gov.in/page"}]}`. CivicBridge fetches the pages itself and accepts only HTTPS `*.gov.in` and `*.nic.in` URLs. Set `GOVERNMENT_SEARCH_API_KEY` if the provider requires a bearer token. When neither approved documents nor official search provide evidence, Gemini answers from general knowledge and the response is marked unverified; citizens should confirm changeable details with the responsible official source.

Admins can set optional `valid_from` and `valid_until` dates during document upload. Those boundaries are enforced against the live document row during vector retrieval, alongside approval, processing, current version, and officer department checks. Migrations `0004_document_validity` and `0005_pgvector_document_chunks` add these capabilities without changing existing records. Answers include a `source_status` and source metadata; the chat displays external official links and internal document citations separately.

Run the mock-backed backend suite from `backend` with `python -m unittest discover -s tests -v`. pgvector behavior is covered with SQLite and mocked embeddings. Production Supabase connectivity requires applying the migration and testing with the configured PostgreSQL instance.

The sentence-transformer embedding model runs from its local cache by default (`HF_HUB_OFFLINE=1`). On a fresh machine without the model cached, set `HF_HUB_OFFLINE=0` temporarily while connected to Hugging Face, start the backend once to download the model, then switch it back to `1` for offline operation.
