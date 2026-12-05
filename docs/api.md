# API

| Endpoint        | Method | Description                                               |
| --------------- | ------- | --------------------------------------------------------- |
| `/api/health`   | GET     | Status, whether Ollama is reachable and available models  |
| `/api/models`   | GET     | Models of the providers configured on the server          |
| `/api/providers` | GET    | Cloud providers that accept your own key                  |
| `/api/providers/{name}/models` | GET | Models for the key in `X-Provider-Key`         |
| `/api/chat`     | POST    | Start a streaming response                                |
| `/api/conversations` | GET | Conversations, with `?q=`, `?limit=` and `?offset=`  |
| `/api/conversations` | POST | Create a new conversation                             |
| `/api/conversations/{id}` | GET | Conversation with all messages                      |
| `/api/conversations/{id}` | PATCH | Change the title or pin                           |
| `/api/conversations/{id}` | DELETE | Delete (soft delete)                             |
| `/api/conversations/{id}/export` | GET | Download with `?format=md` or `json`          |

`POST /api/chat` expects:

```json
{
  "messages": [
    { "role": "user", "content": "Hi" },
    { "role": "assistant", "content": "Hello!" },
    { "role": "user", "content": "Explain WebSockets" }
  ],
  "model": "llama3.2",
  "conversation_id": "optional"
}
```

For a cloud provider, add `"provider"` (for example `"anthropic"`) and send your
key in the `X-Provider-Key` header.

With a `conversation_id` the backend saves the new message and the response; the
title is set automatically on the first message. Without a `conversation_id` the
endpoint works as before, without storage.

The response is `text/event-stream` with four event types:

```
event: start   data: {"model": "llama3.2"}
event: delta   data: {"text": "WebSockets are "}
event: done    data: {"model": "llama3.2", "chars": 842, "eval_count": 210}
event: error   data: {"message": "Model 'x' is not installed. Run: ollama pull x"}
```

The client stops generation by aborting the fetch; the backend then closes the
upstream connection.
