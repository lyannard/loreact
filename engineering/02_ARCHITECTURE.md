# Architecture and engineering decisions
## Selected path (one modular monolith)
Python 3.12, FastAPI/Uvicorn, Pydantic v2, SQLAlchemy 2 + psycopg 3, Alembic, PostgreSQL, Supabase Auth and private Storage for hosted deployment; pypdf/openpyxl/csv, Decimal, RapidFuzz, httpx, pytest, Playwright. Local Postgres and private filesystem adapter for development; model adapter to llama.cpp HTTP server using Qwen3-4B-Instruct-2507 candidate (benchmark before selection). Hosted inference optional, authorized account and budget only. No requirement for Redis, vector DB, Kubernetes, fine-tuning or multiple LLMs. Exact versions intentionally not fabricated: resolve compatible versions, run tests, lock dependencies, pin image/model digests and record SBOM/license. Python 3.12 is target, not evidence of tested installation here.

```mermaid
flowchart TD
 U[Browser UI] -->|Same-origin HTTPS| A[FastAPI gateway]
 A --> I[Identity and membership service]
 I --> S[Supabase Auth]
 A --> D[(PostgreSQL private schema)]
 A --> O[Private storage adapter]
 D --> W[Separate leased job worker]
 W --> O
 W --> M[LLM provider adapter]
 W --> T[Allowlisted deterministic tools]
 T --> D
 A --> R[Settlement and export service]
 R --> D
 R --> O
```
Only backend reaches storage/DB/model. Worker receives tenant and job context from trusted DB, not from model. Browser reads projections. Money, approvals, privileges and exports are outside model tool capabilities. Use a same-origin reverse proxy (or FastAPI static serving explicit public files) with `/api/v1` routing; never serve the whole repository, engineering docs, env files, fixture internals or backend code from a static root.
## Target repository
```
backend/
  app/main.py, config.py, dependencies.py, errors.py
  app/api/{auth,account,workspaces,jobs,reviews,interviews,rules,billing,exports}.py
  app/domain/{identity,documents,rules,agent,verification,ledger,delivery}.py
  app/repositories/             # parameterized queries; tenant scope mandatory
  app/providers/{auth,storage,llm}.py
  app/worker/{runner,leases,handlers}.py
  app/schemas/                  # Pydantic request, response, domain schemas
  migrations/                  # Alembic, generated from reviewed design
  tests/{unit,integration,security,e2e,model_eval}/
  pyproject.toml, lockfile, Dockerfile
```
Existing root frontend remains. Prefer typed immutable domain objects. API controllers validate/authenticate, service methods enforce business rules, repository methods transact, worker orchestrates bounded steps. Avoid holding DB locks during LLM/network calls. For every job freeze rule version, contract, source digest, price and policy version. Each derived artifact carries immutable input digests. Use UTC timestamps in storage, display WIB/local timezone. UUID internally, separate display IDs/SKUs; legacy route SKU must resolve uniquely within job. All monetary integer values in IDR; Decimal for technical values and calculated unit prices. No JS floats for settlement. Serialize decimal as strings in new API and adapt UI formatter (legacy UI expects numbers; bounded v1 safe values can be converted only in projection).
## ADR decisions
ADR-001 existing static UI retained; ADR-002 backend-only authority; ADR-003 bounded declarative DSL not generated code; ADR-004 DB queue and ledger transaction; ADR-005 source verification distinct from factual truth; ADR-006 fixed previews and immutable result versions; ADR-007 real model in demo, fake money clearly marked. Record changes with context, alternatives, tradeoffs, migration and tests.
