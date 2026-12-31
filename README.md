# ASL Search Studio

**`Ctrl+F`, Auto-Chapters, Deaf-Creator Caption Studio, and Sign-to-Search for ASL Videos** — built for **The IRIS 5 Hackathon: Build with Sign-Speak**.

> **Demo Video (2m 42s, Captioned):** [Watch on YouTube](https://youtu.be/jAIr8M8t4c0)

Spoken videos have instant transcripts, `Ctrl+F` search, auto-chapters, and caption editors. Long-form American Sign Language (ASL) videos usually do not—forcing Deaf viewers to scrub blindly to find a topic and Deaf creators to transcribe captions by hand. **ASL Search Studio** bridges that gap end-to-end using **Sign-Speak IRIS 5**.

---

## Key Features

* **ASL-in → ASL-out Sign-to-Search (`iris.5.glimpse`):** Upload a short 2–12 s ASL clip (or record via webcam with an on-screen signing-box guide). IRIS 5 translates the signed query, and the search engine immediately returns matching timestamps across your entire ASL library.
* **Long-Form Video Indexing (`iris.5.gaze`):** Upload local `.mp4`/`.webm`/`.mov` files or paste direct video URLs. Large local uploads (>12 MB) are automatically compressed to crisp 720p H.264 via `ffmpeg` before base64 submission, polled asynchronously, and **cached locally** so you never spend API minutes twice on the same video.
* **Pure-Python Hybrid Semantic Search + ASL-LEX 2.0 Closest-Word Matcher (Zero External LLM Keys):** Combines exact phrase matching, light English stemming (e.g., `"Families."` → `family`), character 3-grams, ASL-to-English semantic synonyms (e.g., `"vehicle"` → `"car"`), and fuzzy closest-word lookup across **2,722 ASL-LEX 2.0 signs** (surfacing handshape, location, sign type, and clickable library hit counts—plus optional custom OCR word lists via `backend/data/custom_dictionary.txt`).
* **Synchronized ASL Studio Player:** High-contrast toggleable caption overlay, **`0.5x / 0.75x / 1x / 1.25x`** playback speeds, **Loop Phrase** mode, smooth auto-scrolling active transcript, and a visual **Timeline Map** showing chapters and amber low-confidence (`<85%`) segments.
* **Deaf-Creator Review & One-Click Exports:** Filter to **Needs Review**, edit wording or start/end timestamps inline, click **Save & Verify** to mark captions reviewed, re-generate auto-chapters, and export **`.srt`**, **`.vtt`**, **YouTube Chapters**, or **JSON**.
* **Quota Guardrails & Live Usage Tracking:** Tracks exact `usage.input_seconds` returned by Sign-Speak in the top navbar (`Live IRIS 5 · X.X / 100 min`), enforces max duration caps via `ffprobe`, and supports a zero-quota **Mock Mode** (`SIGN_SPEAK_MOCK_MODE=true`).

---

## How It Uses Sign-Speak IRIS 5

| Workflow | IRIS 5 Model | Endpoint & Flow |
| :--- | :--- | :--- |
| **Long-Form Indexing** | `iris.5.gaze` *(or `view` / `glimpse`)* | `POST /v1/sign/translations` (`202 Accepted`) → async polling on `GET /v1/sign/translations/{id}` → cached timestamped segments, confidence, and `usage.input_seconds` |
| **Quick-Clip Sign-to-Search** | `iris.5.glimpse` | Short 2–12 s ASL query clip (`webm` → `mp4` via `ffmpeg`) → `POST /v1/sign/translations` → instant hybrid search across indexed library |

---

## Architecture

```text
asl-search-studio/
├── backend/                     # Python 3.11+ / FastAPI
│   ├── main.py                  # REST API routes, exports, static media serving
│   ├── config.py                # Loads backend/.env + quota guardrails
│   ├── models.py                # Pydantic schemas (VideoRecord, Segment, Chapter)
│   ├── store.py                 # Thread-safe local JSON cache (backend/data/library.json)
│   ├── services/
│   │   ├── sign_speak.py        # Async IRIS 5 REST client + schema normalizer + Mock Mode
│   │   ├── video_utils.py       # ffmpeg/ffprobe duration check, thumbnails, 720p compression
│   │   ├── search.py            # Pure-Python hybrid keyword + semantic synonym search
│   │   ├── chapters.py          # Pure-Python lexical-cohesion auto-chaptering
│   │   └── exporters.py         # .srt, .vtt, YouTube Chapters, and JSON exporters
│   ├── scripts/
│   │   └── smoke_test_sign_speak.py  # Standalone stdlib live API schema smoke test
│   └── tests/test_core.py       # Pure-Python unittest suite
└── frontend/                    # React 18 + Vite + TypeScript + Tailwind CSS
    └── src/
        ├── App.tsx              # Library home, cross-video search, live quota badge
        └── components/
            ├── StudioView.tsx         # Player, timeline heatmap, synced/editable transcript
            ├── SignToSearchModal.tsx  # Clip-first & webcam Sign-to-Search modal
            └── UploadModal.tsx        # Upload / URL indexing modal with citations
```

---

## Quickstart (Windows PowerShell)

### Prerequisites
* **Python 3.11+**
* **Node.js 18+ LTS** (`winget install OpenJS.NodeJS.LTS`)
* **FFmpeg / FFprobe** (`winget install Gyan.FFmpeg`)
* A **Sign-Speak API key** (or leave `SIGN_SPEAK_MOCK_MODE=true` to explore the UI at 0 API minutes)

### 1. Configure Environment
```powershell
cd backend
Copy-Item .env.example .env
```
Open `backend\.env` and add your `SIGN_SPEAK_API_KEY`. Set `SIGN_SPEAK_MOCK_MODE=false` for live IRIS 5 calls (keep `true` for zero-quota testing).

### 2. Start the FastAPI Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\uvicorn.exe main:app --reload --port 8000
```
Interactive API docs: `http://127.0.0.1:8000/docs`

### 3. Start the React / Vite Frontend
In a second terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open **`http://localhost:5173`**.

*(Note: `backend/data/library.json` includes cached transcripts, timestamps, chapters, and citations from our live IRIS 5 test runs so search and exports work immediately after cloning; raw `.mp4` video files are gitignored and can be uploaded locally via **+ Index Video**.)*

---

## Running Tests & Smoke Test

```powershell
# Backend unit tests (exporters, auto-chaptering, semantic search, live IRIS 5 schema)
.\backend\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v

# Frontend TypeScript & production build check
cd frontend
npm run build

# Standalone live Sign-Speak smoke test (saves raw JSON trace to backend/data/last_smoke_test.json)
python backend/scripts/smoke_test_sign_speak.py --file path\to\short_clip.mp4 --model iris.5.gaze
```

---

## Sample Media Citations & Attribution

Raw third-party `.mp4` media files are excluded from this repository via `.gitignore`. All demo videos indexed during development use Public Domain or Creative Commons Attribution sources:

1. **ASL: Don't Drive Through Flood Waters** — Video by Christine Gonsalves, FEMA via [DVIDS (#858787)](https://www.dvidshub.net/video/858787/asl-dont-drive-through-flood-waters) · **Public Domain (U.S. Government)**.
2. **Be Prepared — Emergency Preparedness in ASL** — Video by Christine Gonsalves, FEMA via [DVIDS (#858789)](https://www.dvidshub.net/video/858789/prepared-asl) · **Public Domain (U.S. Government)**.
3. **THE FOX AND THE HOUND - ASL Storytelling** — Created by [Dack Virnig (dackvirnig.com)](https://www.youtube.com/watch?v=KXLHWhcP1FY) via YouTube · **Creative Commons Attribution (`CC BY 3.0`)**.
4. **ASL-LEX 2.0 Lexical Database (Metadata Only)** — Caselli, N. K., Sehyr, Z. S., Cohen-Goldberg, A. M., & Emmorey, K. ([asl-lex.org](https://asl-lex.org/) / [OSF zpha4](https://osf.io/zpha4/)) · **Creative Commons Attribution (`CC BY 4.0`)** *(no ASL-LEX reference videos included)*.

> *Non-Endorsement Notice:* The appearance of U.S. government / FEMA visual information does not imply or constitute agency or DoD endorsement.
