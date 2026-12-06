# Deployment

## Docker

The whole app in one container: the API also serves the built frontend.

```sh
docker compose up --build
```

Open <http://localhost:8000>. Ollama must be running on the host; the container
reaches it through `host.docker.internal` (on Linux set up with `host-gateway`).

On Linux, Ollama listens on `127.0.0.1` only by default, which a container cannot
reach. Start it with `OLLAMA_HOST=0.0.0.0` (for a systemd service:
`systemctl edit ollama.service`). Ollama then accepts connections from your
network too, so block port 11434 in your firewall.

Settings go in a `.env` next to `docker-compose.yml`:

| Variable | Default |
| --- | --- |
| `APP_PORT` | `8000` |
| `OLLAMA_MODEL` | `llama3.2` |
| `OLLAMA_BASE_URL` | `http://host.docker.internal:11434` |
| `LLM_MAX_TOKENS` | `1024` |
| `OLLAMA_NUM_CTX` | `16384` |

Without compose:

```sh
docker build -t parley .
docker run --rm -p 8000:8000 \
  --add-host=host.docker.internal:host-gateway \
  -e OLLAMA_MODEL=llama3.2 parley
```

The image is built in two stages (Node for the frontend, Python for the API), runs
as a non-root user and has a health check on `/api/health`.

## Running it publicly

No public demo is hosted for this project: it is meant to run on your own machine.
If you do want to put it online, the app is a single Docker image. A public
deployment needs a model that does not run on your own laptop: use an
OpenAI-compatible API (Groq, OpenRouter, Together) via `OPENAI_BASE_URL` and
`OPENAI_API_KEY`.

**Render**: connect the repository and choose *Blueprint* — `render.yaml` is ready
and only asks for `OPENAI_API_KEY`. The health check is at `/api/health`.

Note: the free tier has no persistent disk, so conversations are lost on a
redeploy. For lasting history you would connect Postgres later.

**Security for a public demo:**

- `RATE_LIMIT_PER_MINUTE` (default 20) limits chat requests per IP.
- Every response gets `X-Content-Type-Options`, `Referrer-Policy`,
  `X-Frame-Options` and a restrictive `Permissions-Policy`.
- Never expose your Ollama port to the outside; only the backend talks to it.
- Set `LLM_MAX_TOKENS` low, so a single visitor cannot use up your whole quota.
- Visitors can use their own key instead of yours. Only offer that over HTTPS.
  Conversations are not separated per visitor, so everyone sees them.
