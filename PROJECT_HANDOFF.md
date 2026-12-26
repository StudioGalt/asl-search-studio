# PROJECT_HANDOFF.md — ASL Search Studio (IRIS 5 Hackathon)

Context handoff so any new Antigravity session (e.g. on a laptop) can pick up right where we left off.

> **Security reminder:** Never commit `backend/.env` or paste `SIGN_SPEAK_API_KEY` into tracked files (including `backend/.env.example`).

---

## 1. Hackathon Context & Goal
* **Event:** The IRIS 5 Hackathon: Build with Sign-Speak (`https://www.sign-speak.com/hackathon`)
* **Submission Deadline:** **December 31, 2026** (winners announced around January 6, 2027 at CES)
* **Prizes & Quota:** $7,500 pool ($5k / $1.5k / $1k); **100 free minutes** of Sign-Speak API access.
* **Primary Judging Criterion:** Real-world impact on the Deaf community.
* **Product Concept:** **`Ctrl+F`, Auto-Chapters, Caption Studio & Quick-Clip Sign-to-Search for ASL Videos** — make long-form ASL videos searchable by meaning (or by signing a short ASL query), skimmable via chapters, reviewable via confidence flags, and exportable to `.srt`, `.vtt`, YouTube Chapters, and JSON.

---

## 2. Locked-In Architecture Decisions
* **Stack (Option B):** Python **FastAPI** backend (`backend/`) + **React / Vite / TypeScript / Tailwind** frontend (`frontend/`).
* **Search & Chaptering:** **100% pure Python** (no external LLM/embedding API keys required):
  * `backend/services/search.py` — Hybrid keyword + light stemmer + char 3-gram + ASL-to-English semantic synonym expansion (e.g., `"where to leave my car"` matches `"free garage parking"`).
  * `backend/services/chapters.py` — Pure-Python lexical-cohesion topic-shift detector + acronym-aware title generator.
* **Sign-to-Search (Path 1 — Quick-Clip REST):**
  * Browser records a short 2–6 s webcam clip (`MediaRecorder`) with an ASL signing-box overlay → `POST /api/search/sign` → `ffmpeg` converts `webm` → `mp4` → calls Sign-Speak REST `iris.5.glimpse` → runs hybrid library search and jumps directly to matching ASL timestamps.
* **Quota Guardrails:**
  * Every completed translation is cached in `backend/data/library.json` so you never spend API minutes twice on the same video.
  * `SIGN_SPEAK_MOCK_MODE=true` by default in `backend/.env.example` (0 API minutes used during UI work); flip to `false` in `backend/.env` for live IRIS 5 calls.
  * `ffprobe` enforces `MAX_UPLOAD_DURATION_SECONDS` (600 s) and `MAX_SIGN_QUERY_DURATION_SECONDS` (8 s).

---

## 3. Verified Live Sign-Speak IRIS 5 API Behavior
We ran a live smoke test (`backend/scripts/smoke_test_sign_speak.py`) against `POST https://api.sign-speak.com/v1/sign/translations` with `model: "iris.5.gaze"` on a `10.76 s` (3.5 MB) ASL clip:

* **Direct inline base64 upload works natively!** (`input: {"data": "<base64>", "mime_type": "video/mp4"}`) — no S3/R2 bucket or public tunnel needed for local uploads or Quick-Clip Sign-to-Search.
* **Async lifecycle:** `POST /v1/sign/translations` returns `HTTP 202` with `status: "queued"` and `id: "slrtx_..."` → `GET /v1/sign/translations/{id}` returns `in_progress` → `completed` (~27 s wall-clock for 10.76 s clip).
* **Exact verified live JSON schema:**
  ```json
  {
    "id": "slrtx_ac7bd0d2b5a649ec8bbf0752c0c5310b",
    "object": "sign.translation",
    "model": "iris.5.gaze",
    "sign_language": "ase",
    "language": "en",
    "status": "completed",
    "confidence": 0.9925651232280226,
    "text": "Happy birthday to you!",
    "segments": [
      {
        "id": "seg_2d9acbd7ac114877abea1bc1e5ec4c9a",
        "start": 3.32,
        "end": 6.8,
        "text": "Happy birthday to you!"
      }
    ],
    "usage": { "input_seconds": 10.76 }
  }
  ```
* `backend/services/sign_speak.py` (`normalize_translation_payload`) is verified against this exact schema (`5/5` unit tests in `backend/tests/test_core.py`).
* **Quota spent so far:** ~`10.76 s` (~0.18 min out of 100 free minutes).

---

## 4. Current Repo Status (What Works Right Now)
* Full FastAPI backend + React/Vite Studio UI are built and verified locally:
  * Library home, cross-video semantic search + sample chips, Mock/Live status pill
  * Synchronized Studio player (`0.5x/0.75x/1x/1.25x`, high-contrast caption overlay, **Loop Phrase**, timeline heatmap with chapters & amber `<85%` review markers)
  * Clickable & inline-editable transcript + **Needs Review** filter + `.srt` / `.vtt` / YouTube Chapters / JSON export
  * Source **attribution**, **license**, and clickable **source_url** fields wired in backend + frontend
  * Missing placeholder demo `.mp4`/thumbnails auto-regenerate via `ffmpeg` on first boot after `git clone`
  * `.gitignore` excludes `.env`, `.venv`, `node_modules`, `*.mp4/*.webm/*.mov`, `demo_media/`, `thumbnails/`, and `last_smoke_test.json`

---

## 5. Media Licensing Notes for Demo Videos
* **Best legally clean long-form ASL footage (zero AI/redistribution gray area):**
  * **FEMA ASL videos on DVIDS (`dvidshub.net`)** — U.S. federal government Public Domain, direct `.mp4` downloads, great multi-topic content (emergency prep, flood safety, disaster registration).
  * **CDC ASL public health videos** (verify no third-party stock/music in description) or **YouTube Creative Commons (`CC-BY`)** ASL lectures/vlogs, or **your own/consented ASL recordings**.
* **Pexels caveat:** Pexels License allows free personal/commercial use & edits, and attribution is good practice (cite creator + Pexels ID), **but** Pexels ToS restricts AI/ML training/eval datasets and standalone raw `.mp4` redistribution. Keep raw `.mp4` files gitignored and prefer Public Domain / CC-BY / your own footage for anything uploaded to hosted AI APIs.

---

## 6. Remaining Priorities Before Dec 31 Submission
1. **Auto-compress large video uploads before base64 encoding (`backend/services/video_utils.py` + `main.py`):**
   * Re-encode uploads larger than ~12–15 MB to crisp 720p H.264 (~1–1.5 Mbps, `yuv420p`, `-an`) before calling Sign-Speak so 3–10 min ASL videos upload fast and avoid HTTP payload limits.
   * Also increase `httpx` timeout in `submit_file()` if needed for longer multi-minute uploads.
2. **Track real API usage minutes in UI:**
   * Store `usage.input_seconds` on `VideoRecord` (already parsed by `normalize_translation_payload`) and show cumulative live API minutes used in the navbar/health bar.
3. **Index 3–5 real cleared long-form ASL videos with live `iris.5.gaze`:**
   * Flip `SIGN_SPEAK_MOCK_MODE=false` in `backend/.env`, index real public-domain (FEMA/DVIDS) or consented ASL videos with proper citations/licenses, and verify auto-chapters + semantic search quality on real transcripts (tweak `chapters.py` / `search.py` synonym groups if needed).
4. **End-to-end live test of Quick-Clip Sign-to-Search (`iris.5.glimpse`):**
   * Record a real 3–5 s webcam ASL query in the browser and verify `webm -> mp4 -> iris.5.glimpse -> search hits -> jump to timestamp`.
5. **Polish, Deploy / Package & Record Demo Video:**
   * Clean README with screenshots + citation credits.
   * Record a crisp 90–120 s demo video for submission showing: **Sign-to-Search → jump straight to matching ASL timestamp → slow playback / Loop Phrase → fix amber low-confidence caption → export `.srt` & YouTube chapters**.

---

## 7. Laptop Quickstart
```powershell
git clone https://github.com/StudioGalt/asl-search-studio.git
cd asl-search-studio\backend
Copy-Item .env.example .env
# Paste SIGN_SPEAK_API_KEY into backend\.env

python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\uvicorn.exe main:app --reload --port 8000
```
In a second terminal:
```powershell
cd asl-search-studio\frontend
npm install
npm run dev
```
Open `http://localhost:5173`.
