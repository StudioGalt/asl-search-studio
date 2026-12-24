from __future__ import annotations

import json
from typing import Any, Iterable


def _get(item: Any, key: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def format_srt_timestamp(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def format_vtt_timestamp(seconds: float) -> str:
    return format_srt_timestamp(seconds).replace(",", ".")


def format_youtube_timestamp(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def export_srt(segments: Iterable[Any]) -> str:
    blocks: list[str] = []
    for index, seg in enumerate(segments, start=1):
        start = format_srt_timestamp(float(_get(seg, "start_time", 0.0)))
        end = format_srt_timestamp(float(_get(seg, "end_time", 0.0)))
        text = str(_get(seg, "text", "")).strip()
        if not text:
            continue
        blocks.append(f"{index}\n{start} --> {end}\n{text}")
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def export_vtt(segments: Iterable[Any]) -> str:
    blocks: list[str] = ["WEBVTT"]
    for seg in segments:
        start = format_vtt_timestamp(float(_get(seg, "start_time", 0.0)))
        end = format_vtt_timestamp(float(_get(seg, "end_time", 0.0)))
        text = str(_get(seg, "text", "")).strip()
        if not text:
            continue
        blocks.append(f"{start} --> {end}\n{text}")
    return "\n\n".join(blocks) + "\n"


def export_youtube_chapters(chapters: Iterable[Any]) -> str:
    lines: list[str] = []
    chapter_list = list(chapters)
    for idx, ch in enumerate(chapter_list):
        start = 0.0 if idx == 0 else float(_get(ch, "start_time", 0.0))
        title = str(_get(ch, "title", "Chapter")).strip()
        lines.append(f"{format_youtube_timestamp(start)} {title}")
    return "\n".join(lines) + ("\n" if lines else "")


def export_json(video: Any) -> str:
    if hasattr(video, "model_dump"):
        payload = video.model_dump()
    elif isinstance(video, dict):
        payload = video
    else:
        payload = dict(video.__dict__)
    return json.dumps(payload, indent=2, ensure_ascii=False)
