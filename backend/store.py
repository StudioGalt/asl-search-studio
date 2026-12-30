from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from config import DEMO_MEDIA_DIR, LIBRARY_PATH, THUMBNAILS_DIR
from models import Chapter, Segment, VideoRecord, utc_now_iso
from services.chapters import generate_chapters
from services.video_utils import generate_demo_placeholder_video, generate_thumbnail


def _seed_demo_records() -> list[VideoRecord]:
    demos: list[dict[str, Any]] = [
        {
            "id": "demo_townhall_2026",
            "title": "Deaf Community Town Hall: Parking, Interpreters & Spring Registration",
            "description": (
                "Monthly community update covering downtown event parking validation, "
                "how to request ASL interpreters for city meetings, and spring workshop registration deadlines."
            ),
            "signer": "Maya Chen (Community Lead)",
            "accent": "0x0f172a",
            "duration_seconds": 120.0,
            "model": "iris.5.gaze",
            "tags": ["community", "town hall", "parking", "registration", "interpreters"],
            "segments": [
                ("seg_1", 0.5, 9.2, "Hello everyone, welcome to our monthly Deaf community town hall update.", 0.96),
                ("seg_2", 9.6, 20.4, "First, let's talk about where to leave your car when visiting the downtown civic center.", 0.94),
                ("seg_3", 20.8, 31.5, "Free garage parking validation is available at the main lobby kiosk if you arrive before 6 PM.", 0.91),
                ("seg_4", 32.0, 42.1, "Overflow surface lots on Oak Street are also open all weekend with accessible shuttle vans.", 0.89),
                ("seg_5", 43.2, 54.0, "Next topic: requesting live ASL interpreters or VRI access for public city hearings.", 0.95),
                ("seg_6", 54.5, 65.8, "Please submit interpreter requests at least 48 hours ahead through the accessibility portal.", 0.82),
                ("seg_7", 66.2, 77.4, "For urgent clinic or emergency room visits, 24/7 on-demand interpreting tablets remain free of charge.", 0.93),
                ("seg_8", 78.8, 90.2, "Now for our spring ASL storytelling and tech workshops: online enrollment opens this Monday.", 0.95),
                ("seg_9", 90.6, 102.5, "The final registration cutoff is Friday, January 15th at midnight, and youth seats are completely free.", 0.94),
                ("seg_10", 103.0, 118.5, "If you have questions about scholarships or volunteering, send a video message or email our team anytime.", 0.77),
            ],
        },
        {
            "id": "demo_tax_grants_asl",
            "title": "Freelance Taxes, 1099 Deductions & Deaf Creator Grants Explained in ASL",
            "description": (
                "Plain-language ASL walkthrough of quarterly tax deadlines, studio equipment deductions, "
                "and arts/accessibility micro-grants for independent Deaf creators."
            ),
            "signer": "Marcus Rivera (CPA & Creator)",
            "accent": "0x172554",
            "duration_seconds": 105.0,
            "model": "iris.5.gaze",
            "tags": ["taxes", "finance", "grants", "freelance", "creators"],
            "segments": [
                ("seg_1", 0.4, 10.0, "Welcome back! Today we are breaking down freelance taxes and creator grants in clear ASL.", 0.96),
                ("seg_2", 10.5, 22.0, "If you earn freelance income with 1099 forms, remember that federal taxes are due quarterly, not only in April.", 0.93),
                ("seg_3", 22.4, 34.2, "Set aside roughly 25 percent of every client payment in a separate savings account so tax season never surprises you.", 0.91),
                ("seg_4", 35.0, 47.0, "Cameras, ring lights, backdrops, and editing software used for your ASL channel count as deductible business expenses.", 0.94),
                ("seg_5", 47.6, 58.9, "Keep digital receipts organized by month—especially for home studio space and high-speed internet bills.", 0.81),
                ("seg_6", 60.0, 72.5, "Next, let's cover community micro-grants supporting Deaf educators, filmmakers, and open-source builders.", 0.95),
                ("seg_7", 73.0, 86.4, "Most accessibility grants accept an ASL video pitch instead of a ten-page written essay—check the application checklist early.", 0.92),
                ("seg_8", 87.0, 103.2, "Spring grant applications close on February 1st, so draft your project budget and timeline this week.", 0.94),
            ],
        },
        {
            "id": "demo_filming_asl_guide",
            "title": "Filming Clear ASL Videos: Camera Framing, Lighting & Non-Manual Markers",
            "description": (
                "Practical studio guide for Deaf vloggers and ASL dataset contributors on framing the signing space, "
                "soft front lighting, and keeping facial grammar crisp for viewers and AI captioning."
            ),
            "signer": "Elena Park (Video Producer)",
            "accent": "0x1e1b4b",
            "duration_seconds": 96.0,
            "model": "iris.5.view",
            "tags": ["video", "filming", "lighting", "framing", "asl grammar"],
            "segments": [
                ("seg_1", 0.6, 10.2, "Hi everyone—here is a quick studio guide for filming crisp, easy-to-read ASL videos.", 0.97),
                ("seg_2", 10.6, 22.8, "Frame your camera from just above the head down to your waist so low signs and fingerspelling never clip out of frame.", 0.95),
                ("seg_3", 23.2, 35.4, "Wear a solid-colored shirt that contrasts with your skin tone and avoid busy striped patterns behind you.", 0.93),
                ("seg_4", 36.2, 48.0, "Place two soft lights in front of you at a 45-degree angle rather than sitting in front of a bright window.", 0.92),
                ("seg_5", 48.5, 60.8, "Clear eye-level lighting preserves eyebrows, mouth morphemes, and subtle head tilts that carry ASL grammar.", 0.79),
                ("seg_6", 61.5, 74.2, "Record at 30 or 60 frames per second to eliminate motion blur during rapid fingerspelling and classifiers.", 0.94),
                ("seg_7", 74.8, 94.0, "Once uploaded here, review any amber low-confidence lines and export clean SRT or VTT captions for YouTube.", 0.95),
            ],
        },
    ]

    records: list[VideoRecord] = []
    for item in demos:
        vid_id = item["id"]
        segments = [
            Segment(
                id=s_id,
                start_time=start,
                end_time=end,
                text=text,
                confidence=conf,
                edited=False,
            )
            for s_id, start, end, text, conf in item["segments"]
        ]
        raw_chapters = generate_chapters(segments)
        chapters = [Chapter(**ch) for ch in raw_chapters]
        overall_conf = round(sum(s.confidence for s in segments) / len(segments), 4)
        translation = " ".join(s.text for s in segments)

        mp4_path = DEMO_MEDIA_DIR / f"{vid_id}.mp4"
        thumb_path = THUMBNAILS_DIR / f"{vid_id}.jpg"
        has_video = generate_demo_placeholder_video(
            output_path=mp4_path,
            title=item["title"][:46],
            duration_seconds=item["duration_seconds"],
            accent_hex=item["accent"],
        )
        has_thumb = generate_thumbnail(mp4_path, thumb_path, at_seconds=2.0) if has_video else False

        records.append(
            VideoRecord(
                id=vid_id,
                title=item["title"],
                description=item["description"],
                signer=item["signer"],
                attribution="Built-in demo placeholder fixture (ASL Search Studio)",
                license="Demo Fixture",
                source_type="demo",
                media_url=f"/media/demo/{vid_id}.mp4" if has_video else "",
                thumbnail_url=f"/thumbnails/{vid_id}.jpg" if has_thumb else None,
                duration_seconds=item["duration_seconds"],
                model=item["model"],
                status="completed",
                overall_confidence=overall_conf,
                translation=translation,
                segments=segments,
                chapters=chapters,
                tags=item["tags"],
            )
        )
    return records


class LibraryStore:
    def __init__(self, path: Path = LIBRARY_PATH) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._records: dict[str, VideoRecord] = {}
        self._load_or_seed()

    def _ensure_demo_media_files(self) -> None:
        accents = {
            "demo_townhall_2026": "0x0f172a",
            "demo_tax_grants_asl": "0x172554",
            "demo_filming_asl_guide": "0x1e1b4b",
        }
        changed = False
        for rec in self._records.values():
            if rec.source_type != "demo":
                continue
            mp4_path = DEMO_MEDIA_DIR / f"{rec.id}.mp4"
            thumb_path = THUMBNAILS_DIR / f"{rec.id}.jpg"
            if not mp4_path.exists():
                if generate_demo_placeholder_video(
                    output_path=mp4_path,
                    title=rec.title[:46],
                    duration_seconds=rec.duration_seconds or 90.0,
                    accent_hex=accents.get(rec.id, "0x0f172a"),
                ):
                    rec.media_url = f"/media/demo/{rec.id}.mp4"
                    changed = True
            if mp4_path.exists() and not thumb_path.exists():
                if generate_thumbnail(mp4_path, thumb_path, at_seconds=2.0):
                    rec.thumbnail_url = f"/thumbnails/{rec.id}.jpg"
                    changed = True
        if changed:
            self._save()

    def _load_or_seed(self) -> None:
        if self._path.exists():
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                for item in raw.get("videos", []):
                    rec = VideoRecord(**item)
                    self._records[rec.id] = rec
                if self._records:
                    self._ensure_demo_media_files()
                    return
            except Exception:
                pass

        for rec in _seed_demo_records():
            self._records[rec.id] = rec
        self._save()

    def _save(self) -> None:
        payload = {"videos": [rec.model_dump() for rec in self._records.values()]}
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._path)

    def list_videos(self) -> list[VideoRecord]:
        with self._lock:
            return sorted(self._records.values(), key=lambda r: r.created_at, reverse=True)

    def get_video(self, video_id: str) -> VideoRecord | None:
        with self._lock:
            rec = self._records.get(video_id)
            return rec.model_copy(deep=True) if rec else None

    def upsert_video(self, record: VideoRecord) -> VideoRecord:
        with self._lock:
            record.updated_at = utc_now_iso()
            self._records[record.id] = record
            self._save()
            return record.model_copy(deep=True)

    def delete_video(self, video_id: str) -> bool:
        with self._lock:
            if video_id not in self._records:
                return False
            del self._records[video_id]
            self._save()
            return True

    def total_indexed_seconds(self) -> float:
        with self._lock:
            return round(
                sum(
                    (r.api_input_seconds if r.api_input_seconds > 0 else r.duration_seconds)
                    for r in self._records.values()
                    if r.source_type != "demo" and r.status == "completed"
                ),
                1,
            )


store = LibraryStore()
