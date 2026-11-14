# syntax=docker/dockerfile:1
# NSEApp multi-stage image.
#
#   frontend-build : builds the Vite SPA once and shares the output
#   api            : the FastAPI backend; also serves the SPA (same-origin)
#   web            : optional nginx front for split-hosting (proxies /api)
#
# Build the backend image:   docker build --target api -t nseapp .
# Build the web image:       docker build --target web -t nseapp-web .
#
# Reference: openspec/changes/deploy-webapp/specs/backend-containerization/spec.md

# ── Stage 1: frontend build ────────────────────────────────────────
FROM node:20-slim AS frontend-build
WORKDIR /web
COPY workspace/frontend/package.json workspace/frontend/package-lock.json* ./
RUN npm ci || npm install
COPY workspace/frontend/ ./
# Empty VITE_API_BASE_URL => same-origin (/api/...), served by the api stage.
ARG VITE_API_BASE_URL=""
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build

# ── Stage 2: backend (default target) ──────────────────────────────
FROM python:3.12-slim AS api
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8000

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY main.py ./

# The built SPA is served by the app for single-origin deployment.
COPY --from=frontend-build /web/dist ./workspace/frontend/dist

# Non-root runtime user.
RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\",\"8000\")}/health', timeout=4)"

# Bind the platform-provided HOST/PORT; default to 0.0.0.0:8000.
CMD ["sh", "-c", "uvicorn main:app --host ${HOST:-0.0.0.0} --port ${PORT:-8000} --workers ${WEB_CONCURRENCY:-2}"]

# ── Stage 3: optional nginx static front (split hosting) ───────────
FROM nginx:1.27-alpine AS web
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=frontend-build /web/dist /usr/share/nginx/html
EXPOSE 80
