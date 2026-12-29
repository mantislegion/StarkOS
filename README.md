# J.A.R.V.I.S. — Stark OS

A local, desktop "Stark-OS" assistant dashboard. It's a single-page web UI (`index.html`) that talks to a small Python backend (`backend.py`) for real computer control, and to [Ollama](https://ollama.com) running a local LLM for the conversational fallback. Everything runs on your own machine — no cloud, no API keys, no Node/npm.

```
Browser dashboard (index.html)
        │  http://127.0.0.1:5000
        ▼
Python backend (backend.py)  ──►  psutil, nvidia-smi, keybd_event, Ollama /api/generate
        │
        ▼
Ollama (localhost:11434)  ──►  qwen3.5:0.8b
```

## Features

- **System overview** — live RAM / CPU / GPU / uptime cards, polled every 5 s.
- **Quick actions** — take a screenshot, open Chrome / Explorer / Notepad / VS Code / Calc / CMD, lock the screen, raise volume, new note.
- **Voice control** — in-app dictation (Web Speech API) with a live transcript and visualizer, plus text-to-speech for replies.
- **AI assistant** — typed or dictated free-text goes to the backend; recognized commands are executed locally, everything else is routed to a local Ollama model that answers "in character."
- **Model selector** — switch between small local models (`qwen3.5:0.8b` default, `qwen2.5:1.5b`, `qwen3.5:2b`, `nomic-embed-text:latest`).

## How it works

| Piece | What it does | Where |
|---|---|---|
| `index.html` | The entire dashboard UI + frontend JS. Served by the backend at `/`. | Browser |
| `backend.py` | Stdlib `http.server` on `127.0.0.1:5000`. Serves the page and exposes the JSON API below. Uses Windows `keybd_event` for volume, `rundll32 LockWorkStation` for locking, and `subprocess` to launch apps. | Python |
| Ollama | Local LLM server on `127.0.0.1:11434`. The backend's command fallback POSTs to `/api/generate`; the frontend also calls it directly as a backup. | Ollama |

The frontend prefers the backend for commands (`POST /api/command`) and falls back to calling Ollama directly if the backend is unreachable. It polls `GET /api/system-stats` every 5 s.

---

## Prerequisites

| Requirement | Needed for | Notes |
|---|---|---|
| **Python 3.x** | Backend | 3.8+. `python` must be on your PATH. |
| **`psutil`** | Backend (required) | Imported at module load — the backend crashes without it. |
| **Ollama** | AI fallback | Install from [ollama.com](https://ollama.com); runs on `localhost:11434`. |
| **`qwen3.5:0.8b` model** | AI fallback | Pulled with `ollama pull qwen3.5:0.8b`. |
| **A browser** | The dashboard | **Chrome or Edge** for voice dictation (Firefox lacks Web Speech recognition). Firefox works for everything else. |
| `pyautogui` | Screenshots (optional) | The screenshot action degrades gracefully with a hint if missing. |
| `nvidia-smi` | GPU readout (optional) | GPU card shows `N/A` without it (non-NVIDIA GPUs). |

No Node, npm, or build step is required.

---

## Installation (manual)

Follow these in order on a clean machine.

### 1. Get the code

```bash
git clone <this-repo-url>
cd jarvis-test
```

### 2. Install Python dependencies

```bash
pip install psutil
# optional — only needed for the screenshot action:
pip install pyautogui
```

`psutil` is the only hard requirement; the backend will not start without it.

### 3. Install Ollama and the model

Install [Ollama](https://ollama.com/download) (on Windows it lands in `%LOCALAPPDATA%\Programs\Ollama\`). Then pull the default model:

```bash
ollama pull qwen3.5:0.8b
```

Ollama listens on `localhost:11434`. If you want a different model, pull it here and select it from the dashboard's model dropdown.

### 4. Start the backend

```bash
python backend.py
```

You should see a startup banner and:

```
Server running at http://127.0.0.1:5000
```

Leave this terminal open — it is the running server. Stop it with `Ctrl+C`.

### 5. Open the dashboard

In Chrome or Edge, go to:

```
http://127.0.0.1:5000
```

That's it. The dashboard should load, the system cards should start filling in, and the AI panel should report Ollama's status.

---

## One-click launcher (Windows)

`start-jarvis.bat` automates the above: it checks/starts Ollama, ensures the model is pulled, starts the backend in a minimized window titled **"JARVIS Backend"** if port 5000 is free, then opens the dashboard. Double-click it (or right-click → *Run as administrator*).

**Before relying on it, check two machine-specific defaults in the file:**

- **Ollama path** — it launches a hardcoded `C:\Users\epugl\AppData\Local\Programs\Ollama\ollama.exe`. If Ollama is installed elsewhere (or the service name differs), edit that path to match yours (normally `%LOCALAPPDATA%\Programs\Ollama\ollama.exe`).
- **Browser** — it opens the dashboard in **Firefox**. If you need voice dictation, change `firefox` to `chrome` or `msedge` on the final `start` line.

The launcher reuses an already-running Ollama or backend rather than starting a second one. To stop the backend it started, close the minimized "JARVIS Backend" window.

---

## Configuration

| Setting | Default | Where to change |
|---|---|---|
| Backend host/port | `127.0.0.1:5000` | `HOST` / `PORT` at the top of `backend.py` |
| Ollama URL | `http://127.0.0.1:11434` | Frontend `STATE.ollamaUrl` in `index.html` and `ollama_generate` in `backend.py` |
| Default model | `qwen3.5:0.8b` | Frontend `STATE.currentModel` / dropdown in `index.html`, and the `model` arg in `ollama_generate` |
| Backend URL the UI uses | `http://127.0.0.1:5000` | `STATE.backendUrl` in `index.html`, or the "Backend API URL" field in the in-app settings overlay |
| Voice-input language | `en-US` | In-app settings (also `en-GB`) |
| Text-to-speech / auto-speak | on | In-app settings |

**Port-in-use behavior:** if port 5000 is already taken, `main()` prints a notice and retries on 5001, then 5002, and so on. The banner shows which port it actually landed on — use that in your browser.

## API reference

All JSON endpoints send permissive CORS headers (`Access-Control-Allow-Origin: *`) so the browser page can call them.

| Method & path | Description | Example response |
|---|---|---|
| `GET /` or `GET /index.html` | Serve the dashboard | `index.html` |
| `GET /health` | Health check | `{"status":"ok","version":"1.0.0"}` |
| `GET /api/system-stats` | RAM / CPU / GPU / uptime | `{"ram":"4 GB used / 16 GB total","cpu":"12%","gpu":"N/A","uptime":"1d 2h 3m"}` |
| `GET /api/voicebox` | Voicebox voice-profile status | `{"available":false,"voice":"default"}` |
| `POST /api/command` | Run a command: `{"command":"open chrome"}` | `{"response":"Opening Chrome, sir.","handled":true}` |
| `POST /api/action/<name>` or `POST /api/action` | Quick action by name (`screenshot`, `systeminfo`, `openchrome`, `newnote`, `lockscreen`, `volumeup`); optional `{"note":"..."}` body for `newnote` | `{"message":"...","success":true}` |

Recognized command keywords (case-insensitive) include: `screenshot`, `system info`/`info`, `open chrome`/`open browser`, `open vscode`/`open code`/`open visual studio`, `open calculator`, `open explorer`/`open files`, `open notepad`, `open cmd`/`open terminal`, `lock screen`, `volume up`/`volume increase`, `new note`/`create note`, `time`, `date`. Anything else is forwarded to Ollama for an AI reply.

### Verify it's working

```bash
curl http://127.0.0.1:5000/health
curl http://127.0.0.1:5000/api/system-stats
```

A `{"status":"ok",...}` and a stats object confirm the backend is up. Ollama's health is checked at `http://127.0.0.1:11434/api/tags` (the AI panel in the UI does this automatically).

---

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `ImportError: psutil` when starting the backend | Run `pip install psutil` in the same Python you launch the backend with. |
| Backend starts but the page is on an unexpected port | Port 5000 was busy — it auto-increments. Read the banner to see the port actually in use, or free up 5000. |
| Screenshot says "pyautogui not available" | `pip install pyautogui`. |
| GPU shows `N/A` | Non-NVIDIA GPU, or `nvidia-smi` isn't on PATH. Harmless; RAM/CPU/uptime still work. |
| AI replies say "Is Ollama running on port 11434?" | Ollama isn't running, or the model isn't pulled. Start Ollama and `ollama pull qwen3.5:0.8b`. |
| Voice dictation does nothing | Use **Chrome or Edge** — Firefox has no Web Speech recognition. Grant the mic permission when the browser asks. |
| `start-jarvis.bat` can't find Ollama / opens Firefox | The launcher has a machine-specific Ollama path and a Firefox default — edit both for your machine, or use the manual steps above. |

## Project structure

```
jarvis-test/
├── index.html          # Dashboard UI + frontend JS (served by backend)
├── backend.py          # Python HTTP server + computer-control API
├── start-jarvis.bat    # One-click Windows launcher (Ollama + backend + browser)
├── .gitignore          # Ignores dev tooling (__pycache__/, .impeccable/, .remember/, etc.)
└── README.md
```

`__pycache__/`, `.impeccable/`, and `.remember/` are development-tooling artifacts and are not needed to run the app.

## License

Unspecified — see the repository for terms of use.
