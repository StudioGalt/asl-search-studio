# ASL Search Studio — Ctrl+F, Auto-Chapters, Caption Studio & Sign-to-Search

Built for **The IRIS 5 Hackathon: Build with Sign-Speak**.

Makes long-form ASL videos searchable, skimmable, and caption-ready using **Sign-Speak IRIS 5** (`iris.5.gaze` / `iris.5.view` for long-form indexing + `iris.5.glimpse` for Quick-Clip **Sign-to-Search**).

---

## Features
* **Library-Wide & In-Video `Ctrl+F` (Pure Python Hybrid Search):** Combines exact phrase matching, light stemming, character n-grams, and ASL-to-English semantic synonym expansion (e.g., searching *"where to leave my car"* finds *"free garage parking"*).
* **Quick-Clip Sign-to-Search (Path 1 REST):** Open the webcam with an ASL signing-box guide, sign a 2–6 s topic, translate via `iris.5.glimpse`, and jump straight to matching ASL timestamps.
* **ASL Studio Player:** `0.5x / 0.75x / 1x / 1.25x` playback, toggleable high-contrast captions, **Loop Phrase**, and a visual timeline heatmap showing chapters and amber low-confidence (`<85%`) segments.
* **Creator Polish & Export:** Filter to **Needs Review**, edit wording or timestamps inline, re-generate auto-chapters, and export **`.srt`**, **`.vtt`**, **YouTube Chapters**, or **JSON**.
* **Quota Guardrails:** Caches all indexed transcripts locally in `backend/data/library.json`, starts in **Mock Mode (0 API minutes used)** until you flip `SIGN_SPEAK_MOCK_MODE=false`, and enforces max clip durations via `ffprobe`.

---

## Quickstart (Windows PowerShell)

### 1. Configure your Sign-Speak API key
```powershell
cd "H:\Galt Workspace\Scripts\Personal\asl-search-studio\backend"
Copy-Item .env.example .env
# Edit backend/.env and paste your SIGN_SPEAK_API_KEY.
# Leave SIGN_SPEAK_MOCK_MODE=true while exploring the UI at 0 API minutes;
# switch to SIGN_SPEAK_MOCK_MODE=false when ready for live IRIS 5 indexing.
```

### 2. Run the FastAPI Backend (Python 3.11+)
```powershell
cd "H:\Galt Workspace\Scripts\Personal\asl-search-studio\backend"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
Backend API docs will be live at `http://127.0.0.1:8000/docs`.

### 3. Run the React / Vite Frontend (Node.js 18+ LTS)
If Node.js is not installed yet, install LTS via WinGet:
```powershell
winget install OpenJS.NodeJS.LTS
```
Then open a fresh terminal and run:
```powershell
cd "H:\Galt Workspace\Scripts\Personal\asl-search-studio\frontend"
npm install
npm run dev
```
Open **`http://localhost:5173`** in your browser.

---

## Smoke-Test Your Live IRIS 5 API Key (~0.15 min)
Before indexing long videos, run a 5–10 second test clip to verify Sign-Speak's exact live JSON response schema:
```powershell
cd "H:\Galt Workspace\Scripts\Personal\asl-search-studio"
python backend/scripts/smoke_test_sign_speak.py --url "https://example.com/short-asl-clip.mp4" --model iris.5.glimpse
```
The raw submit + poll JSON trace is saved to `backend/data/last_smoke_test.json`.

---

## Run Unit Tests
```powershell
cd "H:\Galt Workspace\Scripts\Personal\asl-search-studio"
python -m unittest discover -s backend/tests -v
```
