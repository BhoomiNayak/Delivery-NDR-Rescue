# ─────────────────────────────────────────────
# Stage 1 — build the React / Vite frontend
# ─────────────────────────────────────────────
FROM node:20-alpine AS frontend-build

WORKDIR /build/frontend

# Install dependencies first (cached layer)
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

# Copy source and build
COPY frontend/ ./
RUN npm run build
# Output: /build/frontend/dist


# ─────────────────────────────────────────────
# Stage 2 — final image
# ─────────────────────────────────────────────
FROM python:3.11-slim AS runtime

# System packages needed by asyncpg / cryptography
RUN apt-get update && apt-get install -y --no-install-recommends \
        libssl3 \
        libpq5 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ── Python dependencies ───────────────────────
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# ── Backend application code ──────────────────
COPY backend/ ./backend/

# ── Frontend build output ─────────────────────
# FastAPI resolves Path(__file__).parent.parent.parent / "frontend/dist"
# which is  /app/backend/app/../../.. / frontend/dist  =  /app/frontend/dist
COPY --from=frontend-build /build/frontend/dist ./frontend/dist/

# ── Runtime environment ───────────────────────
ENV PYTHONPATH=/app/backend
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
# PORT is injected by Railway; default to 8000 for local docker run
ENV PORT=8000

WORKDIR /app/backend

# Alembic needs to find alembic.ini in the working directory.
# Start: run migrations, then hand off to uvicorn on Railway's PORT.
CMD alembic upgrade head && \
    uvicorn app.main:app \
        --host 0.0.0.0 \
        --port "${PORT}" \
        --workers 2 \
        --forwarded-allow-ips "*" \
        --proxy-headers

# ─────────────────────────────────────────────
# Worker override (Railway service 2):
#   Start Command → python -m app.workers.main
# ─────────────────────────────────────────────
