# syntax=docker/dockerfile:1
#
# Eén image die zowel de API als de gebouwde frontend serveert.
# Bouwen:  docker build -t chat-ai .
# Draaien: docker run --rm -p 8000:8000 --add-host=host.docker.internal:host-gateway chat-ai

# ---------------------------------------------------------------- frontend
FROM node:22-alpine AS frontend

WORKDIR /app/frontend

# Eerst alleen de manifesten: zo blijft deze laag gecachet zolang de
# dependencies niet wijzigen.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# ---------------------------------------------------------------- runtime
FROM python:3.13-slim AS runtime

LABEL org.opencontainers.image.title="Chat AI" \
      org.opencontainers.image.description="Lokale LLM-chat met streaming antwoorden" \
      org.opencontainers.image.source="https://github.com/MollDalian/Chat-Websocket"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN useradd --create-home --uid 10001 app
RUN mkdir -p /data && chown app:app /data

ENV DATABASE_URL=sqlite+aiosqlite:////data/chat.db

# Dependencies los van de broncode, zodat een codewijziging deze laag niet breekt.
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend/ /app/backend/
COPY --from=frontend /app/frontend/dist /app/frontend/dist

RUN chown -R app:app /app

USER app
WORKDIR /app/backend

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
