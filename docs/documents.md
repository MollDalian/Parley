# Document chat (RAG)

1. Pull an embedding model: `ollama pull nomic-embed-text`.
2. Click the paperclip in the composer and choose a `.txt`, `.md` or `.pdf` file.
3. Turn on **Documents** in the bar below the input field.

The sidebar lists your documents; use the trash can to remove one (its chunks are
removed with it).

A scan without a text layer is read with **OCR** once Tesseract is installed
(`winget install UB-Mannheim.TesseractOCR`). Without Tesseract you get a message
with that command; the rest of the app works as usual.

Recognition uses English by default. For another language, set `OCR_LANGUAGE`
(for example `nld+eng`) and put its `.traineddata` file in `backend/tessdata/`
(for example from the tessdata_fast repository of tesseract-ocr); language data in
that folder takes precedence over the system folder. If a language is missing, the
app falls back to English instead of failing.

A large file is not rejected: up to 25 MB the text is extracted and truncated at
`MAX_DOCUMENT_CHARS` (200,000 characters). The sidebar then shows "truncated" next to the document.

The text is split into overlapping chunks, each chunk gets an embedding via Ollama,
and the best matching chunks are added to the prompt. The sources appear as chips
with the answer; the tooltip shows the excerpt.

Endpoints: `POST /api/documents` (multipart with a `file` field),
`GET /api/documents`, `DELETE /api/documents/{id}`. In `/api/chat`, set
`"use_documents": true` to take the documents into account.

## Retrieval evaluation

`backend/eval/rag_set.json` contains six documents and sixteen questions, each with
the excerpt that should contain the answer. The evaluation script reports recall@k
and MRR:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\eval_rag.py
```

Current result with `nomic-embed-text`: **recall@4 100%, MRR 0.97** (16 questions).
The script exits with code 1 below 80% recall, so you can add it to a pipeline.
The regular tests use a fake embedder and do not need Ollama.
