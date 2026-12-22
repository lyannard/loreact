FROM node:22-bookworm-slim AS node
FROM python:3.12-slim-bookworm AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/loreact
RUN apt-get update && apt-get install -y --no-install-recommends libseccomp2 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt backend/constraints.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt && useradd -r -u 10001 loreact
COPY backend/app backend/app
COPY backend/migrations backend/migrations
COPY backend/alembic.ini backend/
COPY frontend_phase1 frontend_phase1
COPY assets assets
COPY styles.css app.js liquid.js faq.js auth-mode.js auth.css rays.js dashboard.css icons.js documents.js insights.js operations.js insights.css delivery.js delivery.css chimes.js ./

FROM base AS development
ENV PYTEST_ADDOPTS="-o cache_dir=/tmp/loreact-pytest-cache"
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY . .
RUN test -s docs/workspace-example.json && test -s engineering/contracts/onboarding-client.mjs
RUN pip install --no-cache-dir -r backend/requirements-test.txt && mkdir -p dist .local && chown loreact dist .local
USER loreact
CMD ["python","scripts/local.py"]

FROM base AS production
WORKDIR /srv/loreact/backend
USER loreact
EXPOSE 8000
CMD ["uvicorn","app.main:create_app","--factory","--host","0.0.0.0","--port","8000","--no-access-log"]
