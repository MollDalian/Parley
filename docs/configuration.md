# Configuration

All settings are in `backend/.env` (see `backend/.env.example`).

| Variable            | Default                   | Meaning                                    |
| ------------------- | ------------------------- | ------------------------------------------ |
| `OLLAMA_BASE_URL`   | `http://127.0.0.1:11434`  | Address of the Ollama server               |
| `OLLAMA_MODEL`      | `llama3.2`                | Default model                              |
| `OLLAMA_NUM_CTX`    | `16384`                   | Context window of Ollama in tokens         |
| `DATABASE_URL`      | `sqlite+aiosqlite:///./chat.db` | Conversation database (SQLite)       |
| `OPENAI_BASE_URL`   | empty (off)               | Add an OpenAI-compatible provider          |
| `OPENAI_API_KEY`    | empty                     | Key for that provider                      |
| `OPENAI_MODEL`      | `gpt-4o-mini`             | Default model of that provider             |
| `LLM_TEMPERATURE`   | `0.7`                     | Creativity (0–2)                           |
| `LLM_MAX_TOKENS`    | `1024`                    | Maximum number of tokens per response      |
| `REQUEST_TIMEOUT`   | `180`                     | Upstream timeout in seconds                |
| `RATE_LIMIT_PER_MINUTE` | `20`                 | Chat requests per minute per IP (0 = off)   |
| `EMBED_MODEL`       | `nomic-embed-text`        | Ollama model for document embeddings       |
| `RAG_CHUNKS`        | `4`                       | Number of chunks used per question         |
| `MAX_UPLOAD_BYTES`  | `25000000`                | Maximum file size of an upload             |
| `OCR_ENABLED`       | `true`                    | Read scans with Tesseract                  |
| `OCR_LANGUAGE`      | `nld+eng`                 | Tesseract languages for recognition        |
| `OCR_MAX_PAGES`     | `20`                      | Number of pages read per scan              |
| `MAX_INPUT_CHARS`   | `24000`                   | Maximum total input per request            |
| `MAX_MESSAGES`      | `60`                      | Maximum number of messages per request     |
| `SYSTEM_PROMPT`     | built-in assistant prompt | System prompt (optional)                   |
| `ALLOWED_ORIGINS`   | `localhost:5173,127.0.0.1:5173` | CORS origins for development         |

The limits are sent to the frontend through `/api/health`, so the counter in the
input field matches what the server accepts.

Every request carries the whole conversation. `OLLAMA_NUM_CTX` has to be large
enough for that history, the document excerpts and the answer; otherwise Ollama
drops the oldest messages without an error. A larger window uses more memory.
Raise it together with `MAX_INPUT_CHARS`. The OpenAI-compatible provider ignores
this setting; configure the window on that server.

## Providers

By default everything runs on Ollama. You can add a second provider with any
OpenAI-compatible API (LM Studio, vLLM, OpenRouter, Groq) — set this in
`backend/.env`:

```sh
OPENAI_BASE_URL=http://127.0.0.1:1234/v1
OPENAI_API_KEY=your-key
OPENAI_MODEL=qwen2.5-7b-instruct
```

The selector in the top bar groups the models by provider. A provider that cannot
be reached is listed with "(offline)", and errors such as an invalid key or a
context that is too long are shown as readable messages.
