# Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `start.cmd is not recognized` | PowerShell does not run anything from the current folder; type `.\start.cmd` or double-click the file. |
| `... .ps1 cannot be loaded` / running scripts is disabled | The execution policy is `Restricted`; use `.\start.cmd`, or `powershell -ExecutionPolicy Bypass -File .\start.ps1`. |
| `ollama is not recognized` | Ollama is not installed or not on the path. Install it with `winget install --id Ollama.Ollama -e` and open a new terminal window. |
| "Could not create a new conversation" | The backend is older than the frontend: the `/api/conversations` route is missing. Restart with `.\stop.cmd` and `.\start.cmd`. |
| "Ollama is unreachable" | `ollama serve` is not running, or `OLLAMA_BASE_URL` points to the wrong place. |
| "Model … is not installed" | Run `ollama pull <model>` or choose another model under the input field. |
| Port is already in use | Run `.\stop.cmd`, or start with `-BackendPort` / `-FrontendPort`. |
| Docker on Linux: "Ollama is unreachable" | Ollama listens on `127.0.0.1` only by default; see [Deployment](deployment.md#docker). |
| Frontend does not start | Check `.run\frontend.log`; often `node_modules` is still missing. |
| `npm.ps1 cannot be loaded` | Same execution policy; use `npm.cmd` or `start.cmd`. |
| `PermissionError: ... .cache\pre-commit` on commit or push | The pre-commit store is in your profile folder. Run `python scripts/install_hooks.py`; it moves the store to `.git/pre-commit-store`. |
| `EADDRINUSE` | A process is already using that port; stop it or choose another. |
| The model forgets earlier messages | The conversation does not fit the context window; increase `OLLAMA_NUM_CTX`. |
| Empty response | The model stopped immediately; try another model or increase `LLM_MAX_TOKENS`. |
