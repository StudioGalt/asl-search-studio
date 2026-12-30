from __future__ import annotations

import asyncio
import base64
import mimetypes
import uuid
from pathlib import Path
from typing import Any

try:
    import httpx
except ImportError:  # Allows pure-Python unit tests without httpx installed
    httpx = None

from config import TEMP_DIR, settings
from services.video_utils import compress_for_sign_speak


class SignSpeakError(RuntimeError):
    """Raised when a Sign-Speak API call fails or is misconfigured."""


def normalize_translation_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Normalizes Sign-Speak REST responses across minor schema variations into:
    {
      "status": "queued" | "processing" | "completed" | "failed",
      "job_id": str | None,
      "translation": str,
      "confidence": float | None,
      "segments": [{id, start_time, end_time, text, confidence, edited}],
      "error_message": str | None,
      "raw": payload,
    }
    """
    raw_status = str(payload.get("status", "")).lower().strip()
    if raw_status in {"completed", "complete", "succeeded", "done", "success"}:
        status = "completed"
    elif raw_status in {"failed", "error", "cancelled", "canceled"}:
        status = "failed"
    elif raw_status in {"processing", "running", "in_progress"}:
        status = "processing"
    elif raw_status in {"queued", "pending", "accepted"}:
        status = "queued"
    elif payload.get("translation") or payload.get("timestamps") or payload.get("segments"):
        status = "completed"
    else:
        status = "queued"

    job_id = payload.get("job_id") or payload.get("id") or payload.get("request_id")
    translation = str(
        payload.get("translation")
        or payload.get("text")
        or payload.get("transcript")
        or ""
    ).strip()

    overall_conf = payload.get("confidence")
    if overall_conf is not None:
        overall_conf = max(0.0, min(1.0, float(overall_conf)))

    raw_items = (
        payload.get("timestamps")
        or payload.get("segments")
        or payload.get("phrases")
        or payload.get("words")
        or []
    )

    segments: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_items):
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or item.get("translation") or item.get("word") or "").strip()
        if not text:
            continue
        start = float(item.get("start_time", item.get("start", 0.0)))
        end = float(item.get("end_time", item.get("end", max(start + 1.0, start))))
        if end < start:
            end = start + 0.5
        conf_val = item.get("confidence", overall_conf if overall_conf is not None else 0.9)
        conf = max(0.0, min(1.0, float(conf_val)))
        segments.append(
            {
                "id": str(item.get("id") or f"seg_{idx + 1}"),
                "start_time": round(start, 2),
                "end_time": round(end, 2),
                "text": text,
                "confidence": round(conf, 4),
                "edited": False,
            }
        )

    # Fallback: if the API returned translation text without timestamps, create one segment
    if status == "completed" and not segments and translation:
        segments.append(
            {
                "id": "seg_1",
                "start_time": 0.0,
                "end_time": 5.0,
                "text": translation,
                "confidence": round(overall_conf if overall_conf is not None else 0.9, 4),
                "edited": False,
            }
        )

    if not translation and segments:
        translation = " ".join(s["text"] for s in segments)

    if overall_conf is None and segments:
        overall_conf = round(sum(s["confidence"] for s in segments) / len(segments), 4)

    error_msg = payload.get("error") or payload.get("error_message") or payload.get("detail")
    if isinstance(error_msg, dict):
        error_msg = error_msg.get("message") or str(error_msg)

    usage = payload.get("usage") if isinstance(payload.get("usage"), dict) else {}
    input_seconds = usage.get("input_seconds")

    return {
        "status": status,
        "job_id": str(job_id) if job_id else None,
        "translation": translation,
        "confidence": overall_conf,
        "segments": segments,
        "input_seconds": float(input_seconds) if input_seconds is not None else None,
        "error_message": str(error_msg) if error_msg else None,
        "raw": payload,
    }


class SignSpeakClient:
    """Async client for Sign-Speak REST `/v1/sign/translations` with zero-quota mock mode."""

    def __init__(self) -> None:
        self._mock_jobs: dict[str, dict[str, Any]] = {}

    def _headers(self) -> dict[str, str]:
        if not settings.sign_speak_api_key:
            raise SignSpeakError(
                "SIGN_SPEAK_API_KEY is not set in backend/.env. "
                "Add your key or set SIGN_SPEAK_MOCK_MODE=true for local UI testing."
            )
        return {
            "Authorization": f"Bearer {settings.sign_speak_api_key}",
            "Content-Type": "application/json",
        }

    async def submit_url(self, video_url: str, model: str = "iris.5.gaze") -> dict[str, Any]:
        if settings.mock_mode:
            return self._create_mock_job(source_label=video_url, model=model)

        if httpx is None:
            raise SignSpeakError("httpx is not installed. Run `pip install -r backend/requirements.txt`.")

        endpoint = f"{settings.sign_speak_base_url}/v1/sign/translations"
        body = {
            "model": model,
            "input": {"url": video_url},
            "sign_language": "ase",
            "language": "en",
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(endpoint, headers=self._headers(), json=body)
            if resp.status_code >= 400:
                raise SignSpeakError(
                    f"Sign-Speak POST /v1/sign/translations failed ({resp.status_code}): {resp.text[:400]}"
                )
            return normalize_translation_payload(resp.json())

    async def submit_file(
        self,
        file_path: Path,
        model: str = "iris.5.gaze",
        public_media_path: str | None = None,
    ) -> dict[str, Any]:
        if settings.mock_mode:
            return self._create_mock_job(source_label=file_path.name, model=model)

        # If a public tunnel/origin is configured, pass the hosted URL directly (cleanest for large files)
        if settings.public_base_url and public_media_path:
            full_url = f"{settings.public_base_url}{public_media_path}"
            return await self.submit_url(full_url, model=model)

        if httpx is None:
            raise SignSpeakError("httpx is not installed. Run `pip install -r backend/requirements.txt`.")

        # Auto-compress large local uploads (>12 MB) to crisp 720p H.264 before base64 encoding
        compressed_tmp = TEMP_DIR / f"upload_{uuid.uuid4().hex[:8]}.mp4"
        upload_path = compress_for_sign_speak(file_path, compressed_tmp, max_mb=12.0)
        try:
            mime, _ = mimetypes.guess_type(str(upload_path))
            mime = mime or "video/mp4"
            encoded = base64.b64encode(upload_path.read_bytes()).decode("ascii")
        finally:
            if compressed_tmp.exists():
                compressed_tmp.unlink(missing_ok=True)

        endpoint = f"{settings.sign_speak_base_url}/v1/sign/translations"
        body = {
            "model": model,
            "input": {"data": encoded, "mime_type": mime},
            "sign_language": "ase",
            "language": "en",
        }
        async with httpx.AsyncClient(timeout=180.0) as client:
            resp = await client.post(endpoint, headers=self._headers(), json=body)
            if resp.status_code >= 400:
                raise SignSpeakError(
                    f"Sign-Speak file submission failed ({resp.status_code}): {resp.text[:350]}. "
                    "Tip: if Sign-Speak requires a public video URL, set PUBLIC_BASE_URL in backend/.env "
                    "or run `python backend/scripts/smoke_test_sign_speak.py` to verify input format."
                )
            return normalize_translation_payload(resp.json())

    async def get_job(self, job_id: str) -> dict[str, Any]:
        if settings.mock_mode or job_id.startswith("mock_"):
            job = self._mock_jobs.get(job_id)
            if not job:
                return {
                    "status": "completed",
                    "job_id": job_id,
                    "translation": "Mock translation completed.",
                    "confidence": 0.91,
                    "segments": [
                        {
                            "id": "seg_1",
                            "start_time": 0.0,
                            "end_time": 5.0,
                            "text": "Mock translation completed.",
                            "confidence": 0.91,
                            "edited": False,
                        }
                    ],
                    "error_message": None,
                    "raw": {},
                }
            job["polls"] += 1
            if job["polls"] >= 2:
                return job["result"]
            return {
                "status": "processing",
                "job_id": job_id,
                "translation": "",
                "confidence": None,
                "segments": [],
                "error_message": None,
                "raw": {"status": "processing"},
            }

        if httpx is None:
            raise SignSpeakError("httpx is not installed.")

        endpoint = f"{settings.sign_speak_base_url}/v1/sign/translations/{job_id}"
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(endpoint, headers=self._headers())
            if resp.status_code >= 400:
                raise SignSpeakError(
                    f"Sign-Speak GET /v1/sign/translations/{job_id} failed ({resp.status_code}): {resp.text[:300]}"
                )
            return normalize_translation_payload(resp.json())

    async def translate_short_clip_sync(
        self,
        file_path: Path,
        model: str = "iris.5.glimpse",
        public_media_path: str | None = None,
        max_wait_seconds: float = 60.0,
    ) -> dict[str, Any]:
        """Submits a short 2–8s ASL Sign-to-Search clip and polls until complete."""
        if settings.mock_mode:
            await asyncio.sleep(0.5)
            return {
                "status": "completed",
                "job_id": f"mock_q_{uuid.uuid4().hex[:8]}",
                "translation": "when is the registration deadline and parking info",
                "confidence": 0.91,
                "segments": [
                    {
                        "id": "seg_1",
                        "start_time": 0.2,
                        "end_time": 3.4,
                        "text": "when is the registration deadline and parking info",
                        "confidence": 0.91,
                        "edited": False,
                    }
                ],
                "error_message": None,
                "raw": {"mock": True},
            }

        submitted = await self.submit_file(
            file_path=file_path,
            model=model,
            public_media_path=public_media_path,
        )
        if submitted["status"] in {"completed", "failed"}:
            return submitted

        job_id = submitted.get("job_id")
        if not job_id:
            raise SignSpeakError("Sign-Speak did not return a job_id for async polling.")

        elapsed = 0.0
        interval = 0.8
        while elapsed < max_wait_seconds:
            await asyncio.sleep(interval)
            elapsed += interval
            polled = await self.get_job(job_id)
            if polled["status"] in {"completed", "failed"}:
                return polled

        raise SignSpeakError("Timed out waiting for Sign-to-Search translation.")

    def _create_mock_job(self, source_label: str, model: str) -> dict[str, Any]:
        job_id = f"mock_{uuid.uuid4().hex[:10]}"
        segments = [
            {
                "id": "seg_1",
                "start_time": 0.5,
                "end_time": 6.2,
                "text": f"Hello everyone, welcome to this ASL overview of {source_label}.",
                "confidence": 0.95,
                "edited": False,
            },
            {
                "id": "seg_2",
                "start_time": 6.4,
                "end_time": 13.8,
                "text": "First, make sure your camera framing keeps your head and chest clearly visible.",
                "confidence": 0.92,
                "edited": False,
            },
            {
                "id": "seg_3",
                "start_time": 14.1,
                "end_time": 21.0,
                "text": "Good front lighting helps sign recognition capture facial expressions accurately.",
                "confidence": 0.78,
                "edited": False,
            },
            {
                "id": "seg_4",
                "start_time": 21.5,
                "end_time": 28.4,
                "text": "Finally, you can edit any flagged lines here and export SRT or VTT captions in one click.",
                "confidence": 0.94,
                "edited": False,
            },
        ]
        result = {
            "status": "completed",
            "job_id": job_id,
            "translation": " ".join(s["text"] for s in segments),
            "confidence": 0.90,
            "segments": segments,
            "error_message": None,
            "raw": {"mock": True, "model": model},
        }
        self._mock_jobs[job_id] = {"polls": 0, "result": result}
        return {
            "status": "queued",
            "job_id": job_id,
            "translation": "",
            "confidence": None,
            "segments": [],
            "error_message": None,
            "raw": {"status": "queued", "mock": True},
        }


sign_speak_client = SignSpeakClient()
