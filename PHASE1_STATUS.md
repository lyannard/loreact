# Phase 1 implementation status — 17 December 2026

Read `backend/README.md` first. The new real application entry point is `backend/app/main.py:create_app` (Uvicorn factory). `frontend_phase1/` contains the real identity screens. The historical root dashboard remains available for development of later features only; the FastAPI allowlist does not serve it. The proposed engineering API, database seed, rule/tool schemas and historical frontend documentation are preserved for later phases. In Phase 1, the runtime FastAPI routes are authoritative; the proposed full API is not implemented. The current `/api/v1/account` response carries profile/CSRF, not the legacy workspace bootstrap. No fallback to mock/demo on provider or database failure.

## Evidence

- Real API routes + Alembic migration + SQLite integration tests, with mocked Supabase transport: see test report.
- PostgreSQL migration has not been executed on an actual PostgreSQL server in this environment; psycopg and PostgreSQL server are unavailable here.
- Supabase Auth, SMTP and deployment are not configured or live-tested; no real user registration was performed during tests.
- Existing JS and CSS were expanded with parser-based formatting; HTML was indented. Original frontend remains a legacy prototype; visual regression was not exhaustive.
- No commercial readiness claim. Remaining account requirements: Google OAuth, refresh tokens, email change, completed deletion process, live auth, SMTP, production security review. All workspace and AI systems are future phases.

## Phase 2 handoff

Implement workspace/membership authorization after reviewing `engineering/06_IDENTITY_SECURITY.md`. Add migrations incrementally, keep profiles tied to verified provider IDs, enforce policy acceptance and deletion state on workspace actions, and never trust roles supplied by the browser. Do not expose legacy demo workspace snapshots or unpaid results. Keep the real account UI while connecting the eventual dashboard through the production adapter.
