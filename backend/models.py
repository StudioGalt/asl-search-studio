from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

IrisModel = Literal[
    "iris.5.glimpse",
    "iris.5.glance",
    "iris.5.view",
    "iris.5.gaze",
]

JobStatus = Literal["queued", "processing", "completed", "failed"]
SourceType = Literal["demo", "upload", "url"]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Segment(BaseModel):
    id: str
    start_time: float = Field(ge=0.0)
    end_time: float = Field(ge=0.0)
    text: str
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    edited: bool = False


class Chapter(BaseModel):
    id: str
    title: str
    start_time: float = Field(ge=0.0)
    end_time: float = Field(ge=0.0)
    summary: str = ""
    keywords: list[str] = Field(default_factory=list)


class VideoRecord(BaseModel):
    id: str
    title: str
    description: str = ""
    signer: str = "Community Signer"
    attribution: str = ""
    license: str = ""
    source_type: SourceType = "upload"
    source_url: str | None = None
    media_url: str = ""
    thumbnail_url: str | None = None
    duration_seconds: float = 0.0
    api_input_seconds: float = 0.0
    model: str = "iris.5.gaze"
    status: JobStatus = "queued"
    sign_speak_job_id: str | None = None
    error_message: str | None = None
    overall_confidence: float | None = None
    translation: str = ""
    segments: list[Segment] = Field(default_factory=list)
    chapters: list[Chapter] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class UrlIndexRequest(BaseModel):
    url: str = Field(min_length=4)
    title: str = Field(default="Untitled ASL Video", min_length=1, max_length=200)
    description: str = ""
    signer: str = "ASL Signer"
    attribution: str = ""
    license: str = ""
    model: IrisModel = "iris.5.gaze"
    tags: list[str] = Field(default_factory=list)


class SegmentUpdateRequest(BaseModel):
    text: str | None = None
    start_time: float | None = Field(default=None, ge=0.0)
    end_time: float | None = Field(default=None, ge=0.0)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class SearchHit(BaseModel):
    video_id: str
    video_title: str
    signer: str
    thumbnail_url: str | None = None
    segment_id: str
    start_time: float
    end_time: float
    text: str
    confidence: float
    chapter_title: str | None = None
    score: float
    matched_terms: list[str] = Field(default_factory=list)


class ClosestSignMatch(BaseModel):
    entry_id: str
    lemma_id: str
    word: str
    similarity: float = Field(ge=0.0, le=1.0)
    handshape: str = ""
    non_dominant_handshape: str = ""
    location: str = ""
    movement: str = ""
    sign_type: str = ""
    lexical_class: str = ""
    source: str = "ASL-LEX 2.0"
    library_hits: int = 0


class SearchResponse(BaseModel):
    query: str
    total_hits: int
    hits: list[SearchHit]
    closest_signs: list[ClosestSignMatch] = Field(default_factory=list)


class SignSearchResponse(BaseModel):
    recognized_query: str
    confidence: float
    model: str
    mock_mode: bool
    duration_seconds: float
    total_hits: int
    hits: list[SearchHit]
    closest_signs: list[ClosestSignMatch] = Field(default_factory=list)
