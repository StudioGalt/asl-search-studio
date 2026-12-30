from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles

from config import DEMO_MEDIA_DIR, TEMP_DIR, THUMBNAILS_DIR, UPLOADS_DIR, settings
from models import (
    Chapter,
    ClosestSignMatch,
    SearchHit,
    SearchResponse,
    Segment,
    SegmentUpdateRequest,
    SignSearchResponse,
    UrlIndexRequest,
    VideoRecord,
)
from services.chapters import generate_chapters
from services.dictionary import asl_lex
from services.exporters import export_json, export_srt, export_vtt, export_youtube_chapters
from services.search import search_library
from services.sign_speak import SignSpeakError, sign_speak_client
from services.video_utils import (
    convert_to_mp4,
    find_ffmpeg,
    generate_thumbnail,
    probe_duration,
)
from store import store

app = FastAPI(
    title="ASL Search Studio API",
    description="Ctrl+F, Auto-Chapters, Caption Studio & Quick-Clip Sign-to-Search powered by Sign-Speak IRIS 5",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/media/demo", StaticFiles(directory=str(DEMO_MEDIA_DIR)), name="demo-media")
app.mount("/media/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads-media")
app.mount("/thumbnails", StaticFiles(directory=str(THUMBNAILS_DIR)), name="thumbnails")


def _apply_translation_result(record: VideoRecord, result: dict) -> VideoRecord:
    record.status = result["status"]
    if result.get("job_id"):
        record.sign_speak_job_id = result["job_id"]
    if result.get("error_message"):
        record.error_message = result["error_message"]

    if record.status == "completed":
        segments = [Segment(**seg) for seg in result.get("segments", [])]
        record.segments = segments
        record.translation = result.get("translation") or " ".join(s.text for s in segments)
        record.overall_confidence = result.get("confidence")
        if result.get("input_seconds") is not None:
            record.api_input_seconds = round(float(result["input_seconds"]), 2)
        if segments and record.duration_seconds <= 0:
            record.duration_seconds = max(s.end_time for s in segments)
        record.chapters = [Chapter(**ch) for ch in generate_chapters(segments)]
        record.error_message = None

    return store.upsert_video(record)


@app.get("/api/health")
async def health() -> dict:
    videos = store.list_videos()
    return {
        "status": "ok",
        "mock_mode": settings.mock_mode,
        "has_api_key": bool(settings.sign_speak_api_key),
        "ffmpeg_available": bool(find_ffmpeg()),
        "video_count": len(videos),
        "indexed_non_demo_minutes": round(store.total_indexed_seconds() / 60.0, 2),
        "max_upload_duration_seconds": settings.max_upload_duration_seconds,
        "max_sign_query_duration_seconds": settings.max_sign_query_duration_seconds,
    }


@app.get("/api/videos", response_model=list[VideoRecord])
async def list_videos() -> list[VideoRecord]:
    return store.list_videos()


@app.get("/api/videos/{video_id}", response_model=VideoRecord)
async def get_video(video_id: str) -> VideoRecord:
    rec = store.get_video(video_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Video not found")
    return rec


@app.post("/api/videos/index-url", response_model=VideoRecord)
async def index_video_url(payload: UrlIndexRequest) -> VideoRecord:
    vid_id = f"vid_{uuid.uuid4().hex[:10]}"
    record = VideoRecord(
        id=vid_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        signer=payload.signer.strip() or "ASL Signer",
        attribution=payload.attribution.strip(),
        license=payload.license.strip(),
        source_type="url",
        source_url=payload.url.strip(),
        media_url=payload.url.strip(),
        model=payload.model,
        status="queued",
        tags=payload.tags,
    )
    store.upsert_video(record)

    try:
        result = await sign_speak_client.submit_url(payload.url.strip(), model=payload.model)
        return _apply_translation_result(record, result)
    except SignSpeakError as exc:
        record.status = "failed"
        record.error_message = str(exc)
        store.upsert_video(record)
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/videos/upload", response_model=VideoRecord)
async def upload_video(
    file: UploadFile = File(...),
    title: str = Form("Untitled ASL Video"),
    description: str = Form(""),
    signer: str = Form("ASL Signer"),
    attribution: str = Form(""),
    license: str = Form(""),
    source_url: str = Form(""),
    model: str = Form("iris.5.gaze"),
    tags: str = Form(""),
) -> VideoRecord:
    allowed_models = {"iris.5.glimpse", "iris.5.glance", "iris.5.view", "iris.5.gaze"}
    if model not in allowed_models:
        raise HTTPException(status_code=400, detail=f"Unsupported model: {model}")

    vid_id = f"vid_{uuid.uuid4().hex[:10]}"
    ext = Path(file.filename or "upload.mp4").suffix.lower() or ".mp4"
    if ext not in {".mp4", ".webm", ".mov", ".m4v", ".mkv"}:
        raise HTTPException(status_code=400, detail="Please upload an .mp4, .webm, .mov, or .m4v video.")

    saved_path = UPLOADS_DIR / f"{vid_id}{ext}"
    with saved_path.open("wb") as out:
        shutil.copyfileobj(file.file, out)

    # Convert non-MP4 clips when ffmpeg is available for broadest player & API compatibility
    final_path = saved_path
    if ext != ".mp4":
        mp4_target = UPLOADS_DIR / f"{vid_id}.mp4"
        if convert_to_mp4(saved_path, mp4_target):
            saved_path.unlink(missing_ok=True)
            final_path = mp4_target

    duration = probe_duration(final_path) or 0.0
    if duration > settings.max_upload_duration_seconds:
        final_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail=(
                f"Video duration ({duration:.1f}s) exceeds quota guardrail "
                f"({settings.max_upload_duration_seconds:.0f}s). Adjust MAX_UPLOAD_DURATION_SECONDS in backend/.env."
            ),
        )

    thumb_path = THUMBNAILS_DIR / f"{vid_id}.jpg"
    has_thumb = generate_thumbnail(final_path, thumb_path)
    media_rel = f"/media/uploads/{final_path.name}"
    parsed_tags = [t.strip() for t in tags.split(",") if t.strip()]

    record = VideoRecord(
        id=vid_id,
        title=title.strip() or final_path.stem,
        description=description.strip(),
        signer=signer.strip() or "ASL Signer",
        attribution=attribution.strip(),
        license=license.strip(),
        source_type="upload",
        source_url=source_url.strip() or None,
        media_url=media_rel,
        thumbnail_url=f"/thumbnails/{vid_id}.jpg" if has_thumb else None,
        duration_seconds=duration,
        model=model,
        status="queued",
        tags=parsed_tags,
    )
    store.upsert_video(record)

    try:
        result = await sign_speak_client.submit_file(
            file_path=final_path,
            model=model,
            public_media_path=media_rel,
        )
        return _apply_translation_result(record, result)
    except SignSpeakError as exc:
        record.status = "failed"
        record.error_message = str(exc)
        store.upsert_video(record)
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/videos/{video_id}/status", response_model=VideoRecord)
async def poll_video_status(video_id: str) -> VideoRecord:
    record = store.get_video(video_id)
    if not record:
        raise HTTPException(status_code=404, detail="Video not found")
    if record.status in {"completed", "failed"} or not record.sign_speak_job_id:
        return record

    try:
        result = await sign_speak_client.get_job(record.sign_speak_job_id)
        return _apply_translation_result(record, result)
    except SignSpeakError as exc:
        record.status = "failed"
        record.error_message = str(exc)
        store.upsert_video(record)
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.patch("/api/videos/{video_id}/segments/{segment_id}", response_model=VideoRecord)
async def update_segment(
    video_id: str,
    segment_id: str,
    patch: SegmentUpdateRequest,
) -> VideoRecord:
    record = store.get_video(video_id)
    if not record:
        raise HTTPException(status_code=404, detail="Video not found")

    target = next((s for s in record.segments if s.id == segment_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Segment not found")

    if patch.text is not None:
        target.text = patch.text.strip()
    if patch.start_time is not None:
        target.start_time = round(patch.start_time, 2)
    if patch.end_time is not None:
        target.end_time = round(max(target.start_time + 0.2, patch.end_time), 2)
    if patch.confidence is not None:
        target.confidence = round(patch.confidence, 4)
    else:
        # Human-reviewed edits are treated as verified high confidence
        target.confidence = max(target.confidence, 0.99)
    target.edited = True

    record.segments.sort(key=lambda s: s.start_time)
    record.translation = " ".join(s.text for s in record.segments if s.text)
    if record.segments:
        record.overall_confidence = round(
            sum(s.confidence for s in record.segments) / len(record.segments), 4
        )
    return store.upsert_video(record)


@app.post("/api/videos/{video_id}/rechapter", response_model=VideoRecord)
async def rechapter_video(video_id: str) -> VideoRecord:
    record = store.get_video(video_id)
    if not record:
        raise HTTPException(status_code=404, detail="Video not found")
    record.chapters = [Chapter(**ch) for ch in generate_chapters(record.segments)]
    return store.upsert_video(record)


@app.delete("/api/videos/{video_id}")
async def delete_video(video_id: str) -> dict:
    deleted = store.delete_video(video_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Video not found")
    return {"deleted": True, "id": video_id}


@app.get("/api/videos/{video_id}/export/{fmt}")
async def export_captions(video_id: str, fmt: str) -> PlainTextResponse:
    record = store.get_video(video_id)
    if not record:
        raise HTTPException(status_code=404, detail="Video not found")

    fmt_lower = fmt.lower().strip()
    if fmt_lower == "srt":
        return PlainTextResponse(
            content=export_srt(record.segments),
            media_type="application/x-subrip",
            headers={"Content-Disposition": f'attachment; filename="{video_id}.srt"'},
        )
    if fmt_lower == "vtt":
        return PlainTextResponse(
            content=export_vtt(record.segments),
            media_type="text/vtt",
        )
    if fmt_lower == "youtube":
        return PlainTextResponse(
            content=export_youtube_chapters(record.chapters),
            media_type="text/plain",
        )
    if fmt_lower == "json":
        return PlainTextResponse(
            content=export_json(record),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{video_id}.json"'},
        )
    raise HTTPException(status_code=400, detail="Supported export formats: srt, vtt, youtube, json")


@app.get("/api/dictionary/status")
async def dictionary_status() -> dict:
    return asl_lex.status()


@app.get("/api/dictionary/closest", response_model=list[ClosestSignMatch])
async def dictionary_closest(
    q: str = Query(..., min_length=1),
    video_id: str | None = Query(default=None),
    limit: int = Query(default=6, ge=1, le=20),
) -> list[ClosestSignMatch]:
    raw = asl_lex.find_closest(q, videos=store.list_videos(), video_id=video_id, limit=limit)
    return [ClosestSignMatch(**item) for item in raw]


@app.get("/api/search", response_model=SearchResponse)
async def search_videos(
    q: str = Query(..., min_length=1),
    video_id: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
) -> SearchResponse:
    videos = store.list_videos()
    raw_hits = search_library(videos, query=q, video_id=video_id, limit=limit)
    hits = [SearchHit(**h) for h in raw_hits]
    raw_closest = asl_lex.find_closest(q, videos=videos, video_id=video_id, limit=6)
    closest = [ClosestSignMatch(**item) for item in raw_closest]
    return SearchResponse(query=q, total_hits=len(hits), hits=hits, closest_signs=closest)


@app.post("/api/search/sign", response_model=SignSearchResponse)
async def sign_to_search(
    file: UploadFile = File(...),
    video_id: str | None = Form(default=None),
) -> SignSearchResponse:
    """
    Path 1: Quick-Clip Sign-to-Search (REST).
    Accepts a short 2-8s webcam ASL clip, converts webm->mp4 if needed,
    translates with iris.5.glimpse, and immediately searches the ASL video library.
    """
    req_id = f"q_{uuid.uuid4().hex[:8]}"
    ext = Path(file.filename or "query.webm").suffix.lower() or ".webm"
    raw_path = TEMP_DIR / f"{req_id}{ext}"
    mp4_path = TEMP_DIR / f"{req_id}.mp4"

    try:
        with raw_path.open("wb") as out:
            shutil.copyfileobj(file.file, out)

        clip_path = raw_path
        if ext != ".mp4" and convert_to_mp4(raw_path, mp4_path):
            clip_path = mp4_path

        duration = probe_duration(clip_path) or 3.5
        effective_max = max(12.0, settings.max_sign_query_duration_seconds)
        if duration > effective_max + 1.0:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Sign-to-Search clip is {duration:.1f}s; maximum allowed is "
                    f"{effective_max:.0f}s to protect API quota."
                ),
            )

        result = await sign_speak_client.translate_short_clip_sync(
            file_path=clip_path,
            model="iris.5.glimpse",
        )
        if result["status"] == "failed":
            raise HTTPException(
                status_code=502,
                detail=result.get("error_message") or "Sign-to-Search translation failed",
            )

        recognized_query = (result.get("translation") or "").strip()
        confidence = float(result.get("confidence") or 0.0)
        videos = store.list_videos()
        raw_hits = (
            search_library(videos, query=recognized_query, video_id=video_id, limit=20)
            if recognized_query
            else []
        )
        hits = [SearchHit(**h) for h in raw_hits]
        raw_closest = (
            asl_lex.find_closest(recognized_query, videos=videos, video_id=video_id, limit=6)
            if recognized_query
            else []
        )
        closest = [ClosestSignMatch(**item) for item in raw_closest]

        return SignSearchResponse(
            recognized_query=recognized_query,
            confidence=round(confidence, 4),
            model="iris.5.glimpse",
            mock_mode=settings.mock_mode,
            duration_seconds=round(duration, 2),
            total_hits=len(hits),
            hits=hits,
            closest_signs=closest,
        )
    except SignSpeakError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    finally:
        raw_path.unlink(missing_ok=True)
        mp4_path.unlink(missing_ok=True)
