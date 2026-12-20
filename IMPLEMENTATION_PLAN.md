# CivicBridge implementation checklist

## Existing foundation retained

- [x] FastAPI, SQLAlchemy, JWT, Argon2, Gemini, Hugging Face, and pgvector modules.
- [x] Citizen registration and login; registration always creates a citizen.
- [x] Admin user-role and status endpoints with self-change and last-admin safeguards.
- [x] Conversation ownership checks and list/read/delete routes.

## Initial integration pass

- [x] Frontend API base URL uses `VITE_API_BASE_URL` and sends the saved bearer token.
- [x] Auth context restores the profile and handles expired sessions.
- [x] Login and registration forms display backend validation errors.
- [x] Protected citizen/admin/officer routes.
- [x] Citizen chat sends the API's actual request shape and displays answers/citations.
- [x] Conversation list, load, and delete controls.
- [x] Admin user management connected to protected APIs.
- [x] Question persistence saves user and assistant messages only after answer generation succeeds.
- [x] Environment examples, ignore rules, and initial setup documentation.

## Remaining implementation

- [x] Department model, officer assignments, and server-enforced department access.
- [x] Safe upload metadata model and additive migration from existing SQLite schema.
- [x] Admin upload/review/approve/reject/delete/reprocess workflow.
- [x] Approved-only indexing, pgvector document-version replacement, and deletion.
- [x] DOCX/TXT/CSV extraction and configurable OCR.
- [x] Retrieval filters for approval state and officer department.
- [x] Alembic environment and non-destructive migrations for existing databases.
- [x] Officer dashboard backed by department-scoped API data.
- [x] Officer questions use department-scoped approved documents and department-bound conversation history.
- [x] Authentication and AI endpoint rate limits.
- [x] Deterministic general/government/mixed question routing and follow-up rewriting.
- [x] Hybrid answers with approved internal retrieval, optional official government search, source metadata, and Gemini general-knowledge fallback marked unverified when sources are unavailable.
- [x] HTTPS government host validation, bounded fetching, and untrusted-source prompt instructions.
- [x] Optional document validity dates, active-date retrieval enforcement, and additive migration.
- [x] Mocked tests for internal retrieval, external fallback, general knowledge, mixed answers, unsupported questions, follow-ups, expired documents, and official URL validation.
- [ ] Configure `GOVERNMENT_SEARCH_URL` for live official-source search (provider-specific).
- [ ] Final live integration check with Gemini, Supabase pgvector, and an external search provider.
