import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  Camera,
  Check,
  Copy,
  Download,
  Edit3,
  ListTree,
  RefreshCw,
  Repeat,
  Search,
  Subtitles,
} from "lucide-react";
import { fetchExportText, rechapterVideo, searchLibrary, updateSegment } from "../api";
import type { SearchHit, Segment, VideoRecord } from "../types";
import { confidenceBadge, formatTime } from "../utils";

interface StudioViewProps {
  video: VideoRecord;
  initialTime?: number;
  onBack: () => void;
  onVideoUpdated: (updated: VideoRecord) => void;
  onOpenSignSearch: () => void;
}

const SPEEDS = [0.5, 0.75, 1, 1.25];

export const StudioView: React.FC<StudioViewProps> = ({
  video,
  initialTime = 0,
  onBack,
  onVideoUpdated,
  onOpenSignSearch,
}) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const segRefs = useRef<Record<string, HTMLDivElement | null>>({});
  const [currentTime, setCurrentTime] = useState(initialTime);
  const [duration, setDuration] = useState(video.duration_seconds || 1);
  const [playbackRate, setPlaybackRate] = useState(1);
  const [showCaptions, setShowCaptions] = useState(true);
  const [loopSegmentId, setLoopSegmentId] = useState<string | null>(null);

  const [rightTab, setRightTab] = useState<"transcript" | "chapters">("transcript");
  const [reviewOnly, setReviewOnly] = useState(false);
  const [localQuery, setLocalQuery] = useState("");
  const [localHits, setLocalHits] = useState<SearchHit[] | null>(null);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState("");
  const [editStart, setEditStart] = useState(0);
  const [editEnd, setEditEnd] = useState(0);
  const [saving, setSaving] = useState(false);
  const [copiedYt, setCopiedYt] = useState(false);
  const [rechaptering, setRechaptering] = useState(false);

  useEffect(() => {
    setDuration(video.duration_seconds || 1);
  }, [video.duration_seconds]);

  useEffect(() => {
    if (videoRef.current && initialTime > 0) {
      videoRef.current.currentTime = initialTime;
      setCurrentTime(initialTime);
    }
  }, [initialTime, video.id]);

  // Debounced in-video search
  useEffect(() => {
    if (!localQuery.trim()) {
      setLocalHits(null);
      return;
    }
    const handle = window.setTimeout(async () => {
      try {
        const res = await searchLibrary(localQuery.trim(), video.id);
        setLocalHits(res.hits);
      } catch {
        setLocalHits([]);
      }
    }, 200);
    return () => window.clearTimeout(handle);
  }, [localQuery, video.id]);

  const activeSegment = useMemo(() => {
    return (
      video.segments.find(
        (s) => currentTime >= s.start_time && currentTime <= s.end_time
      ) || null
    );
  }, [video.segments, currentTime]);

  useEffect(() => {
    if (!activeSegment || editingId || rightTab !== "transcript") return;
    const node = segRefs.current[activeSegment.id];
    if (node) {
      node.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [activeSegment?.id, editingId, rightTab]);

  const needsReviewCount = useMemo(
    () => video.segments.filter((s) => !s.edited && s.confidence < 0.85).length,
    [video.segments]
  );

  const visibleSegments = useMemo(() => {
    let segs = video.segments;
    if (reviewOnly) {
      segs = segs.filter((s) => !s.edited && s.confidence < 0.85);
    }
    if (localHits !== null) {
      const hitIds = new Set(localHits.map((h) => h.segment_id));
      segs = segs.filter((s) => hitIds.has(s.id));
    }
    return segs;
  }, [video.segments, reviewOnly, localHits]);

  function seekTo(seconds: number, autoPlay = true) {
    const el = videoRef.current;
    if (!el) return;
    el.currentTime = Math.max(0, seconds);
    setCurrentTime(seconds);
    if (autoPlay) {
      el.play().catch(() => {});
    }
  }

  function changeSpeed(rate: number) {
    setPlaybackRate(rate);
    if (videoRef.current) {
      videoRef.current.playbackRate = rate;
    }
  }

  function handleTimeUpdate() {
    const el = videoRef.current;
    if (!el) return;
    const t = el.currentTime;
    setCurrentTime(t);

    if (loopSegmentId) {
      const target = video.segments.find((s) => s.id === loopSegmentId);
      if (target && t >= target.end_time) {
        el.currentTime = target.start_time;
      }
    }
  }

  function startEditing(seg: Segment) {
    setEditingId(seg.id);
    setEditText(seg.text);
    setEditStart(seg.start_time);
    setEditEnd(seg.end_time);
  }

  async function saveEdit(segId: string) {
    setSaving(true);
    try {
      const updated = await updateSegment(video.id, segId, {
        text: editText,
        start_time: editStart,
        end_time: editEnd,
      });
      onVideoUpdated(updated);
      setEditingId(null);
    } finally {
      setSaving(false);
    }
  }

  async function triggerDownload(format: "srt" | "vtt" | "json") {
    const text = await fetchExportText(video.id, format);
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${video.id}.${format}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function copyYouTubeChapters() {
    const text = await fetchExportText(video.id, "youtube");
    await navigator.clipboard.writeText(text);
    setCopiedYt(true);
    window.setTimeout(() => setCopiedYt(false), 2000);
  }

  async function handleRechapter() {
    setRechaptering(true);
    try {
      const updated = await rechapterVideo(video.id);
      onVideoUpdated(updated);
    } finally {
      setRechaptering(false);
    }
  }

  const totalDur = Math.max(duration, 1);

  return (
    <div className="space-y-5">
      {/* Studio top bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <button
            onClick={onBack}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:border-slate-700 hover:bg-slate-800"
          >
            <ArrowLeft className="h-4 w-4" />
            Library
          </button>
          <div>
            <h1 className="text-lg font-bold text-white">{video.title}</h1>
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
              <span>{video.signer}</span>
              <span>•</span>
              <span className="font-mono text-sky-300">{video.model}</span>
              {video.overall_confidence !== null && video.overall_confidence !== undefined && (
                <>
                  <span>•</span>
                  <span>Avg confidence {Math.round(video.overall_confidence * 100)}%</span>
                </>
              )}
              {(video.attribution || video.license) && (
                <>
                  <span>•</span>
                  <span className="inline-flex items-center gap-1 text-slate-300">
                    {video.source_url ? (
                      <a
                        href={video.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="underline decoration-slate-600 underline-offset-2 hover:text-sky-300"
                      >
                        {video.attribution || "Source"}
                      </a>
                    ) : (
                      <span>{video.attribution}</span>
                    )}
                    {video.license && (
                      <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                        {video.license}
                      </span>
                    )}
                  </span>
                </>
              )}
            </div>
          </div>
        </div>

        {/* Export buttons */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => triggerDownload("srt")}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200 hover:border-sky-500/50 hover:text-white"
          >
            <Download className="h-3.5 w-3.5 text-sky-400" />
            .SRT
          </button>
          <button
            onClick={() => triggerDownload("vtt")}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200 hover:border-sky-500/50 hover:text-white"
          >
            <Download className="h-3.5 w-3.5 text-sky-400" />
            .VTT
          </button>
          <button
            onClick={copyYouTubeChapters}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200 hover:border-sky-500/50 hover:text-white"
          >
            {copiedYt ? (
              <Check className="h-3.5 w-3.5 text-emerald-400" />
            ) : (
              <Copy className="h-3.5 w-3.5 text-sky-400" />
            )}
            {copiedYt ? "Copied Chapters!" : "YouTube Chapters"}
          </button>
          <button
            onClick={() => triggerDownload("json")}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200 hover:border-sky-500/50 hover:text-white"
          >
            JSON
          </button>
        </div>
      </div>

      {/* Main split studio layout */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Left: Player + Timeline + Chapters summary */}
        <div className="space-y-4 lg:col-span-7">
          <div className="relative overflow-hidden rounded-2xl border border-slate-800 bg-black shadow-xl">
            {video.media_url ? (
              <video
                ref={videoRef}
                src={video.media_url}
                controls
                onTimeUpdate={handleTimeUpdate}
                onLoadedMetadata={(e) => {
                  const dur = e.currentTarget.duration;
                  if (dur && Number.isFinite(dur)) setDuration(dur);
                }}
                className="aspect-video w-full bg-slate-950"
              />
            ) : (
              <div className="flex aspect-video items-center justify-center bg-slate-950 text-sm text-slate-400">
                No local video stream attached to this record.
              </div>
            )}

            {/* High-contrast ASL caption overlay */}
            {showCaptions && activeSegment && (
              <div className="pointer-events-none absolute bottom-14 left-4 right-4 flex justify-center">
                <div className="max-w-xl rounded-xl bg-slate-950/85 px-4 py-2 text-center text-sm font-medium text-white shadow-lg ring-1 ring-white/15 backdrop-blur-sm">
                  {activeSegment.text}
                </div>
              </div>
            )}
          </div>

          {/* ASL Playback Controls Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/80 px-4 py-3">
            <div className="flex items-center gap-1.5">
              <span className="mr-1 text-xs font-medium text-slate-400">Speed:</span>
              {SPEEDS.map((spd) => (
                <button
                  key={spd}
                  onClick={() => changeSpeed(spd)}
                  className={`rounded-lg px-2.5 py-1 font-mono text-xs font-semibold transition ${
                    playbackRate === spd
                      ? "bg-sky-500 text-slate-950"
                      : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                  }`}
                >
                  {spd}x
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={() => setShowCaptions((v) => !v)}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                  showCaptions
                    ? "border-sky-500/40 bg-sky-500/15 text-sky-300"
                    : "border-slate-700 bg-slate-800 text-slate-400"
                }`}
              >
                <Subtitles className="h-3.5 w-3.5" />
                Captions
              </button>

              <button
                onClick={() => {
                  if (loopSegmentId) {
                    setLoopSegmentId(null);
                  } else if (activeSegment) {
                    setLoopSegmentId(activeSegment.id);
                  } else if (video.segments[0]) {
                    setLoopSegmentId(video.segments[0].id);
                    seekTo(video.segments[0].start_time);
                  }
                }}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                  loopSegmentId
                    ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                    : "border-slate-700 bg-slate-800 text-slate-300 hover:bg-slate-700"
                }`}
              >
                <Repeat className="h-3.5 w-3.5" />
                {loopSegmentId ? "Looping Phrase" : "Loop Phrase"}
              </button>
            </div>
          </div>

          {/* Visual Confidence & Chapter Heatmap Timeline */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="mb-2 flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-300">
                Timeline Map (Chapters &amp; Low-Confidence Flags)
              </span>
              <span className="font-mono text-slate-400">
                {formatTime(currentTime)} / {formatTime(totalDur)}
              </span>
            </div>

            <div
              className="relative h-8 cursor-pointer overflow-hidden rounded-lg bg-slate-950 ring-1 ring-slate-800"
              onClick={(e) => {
                const rect = e.currentTarget.getBoundingClientRect();
                const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
                seekTo(ratio * totalDur);
              }}
            >
              {/* Chapter bands */}
              {video.chapters.map((ch, idx) => {
                const left = (ch.start_time / totalDur) * 100;
                const width = Math.max(2, ((ch.end_time - ch.start_time) / totalDur) * 100);
                return (
                  <div
                    key={ch.id}
                    title={`${ch.title} (${formatTime(ch.start_time)})`}
                    className={`absolute bottom-0 top-0 border-r border-slate-950 ${
                      idx % 2 === 0 ? "bg-sky-500/15" : "bg-indigo-500/15"
                    }`}
                    style={{ left: `${left}%`, width: `${width}%` }}
                  />
                );
              })}

              {/* Amber low-confidence markers */}
              {video.segments
                .filter((s) => !s.edited && s.confidence < 0.85)
                .map((s) => {
                  const left = (s.start_time / totalDur) * 100;
                  const width = Math.max(1.5, ((s.end_time - s.start_time) / totalDur) * 100);
                  return (
                    <div
                      key={s.id}
                      title={`Needs review (${Math.round(s.confidence * 100)}%): ${s.text}`}
                      className="absolute bottom-0 h-2.5 bg-amber-400/90"
                      style={{ left: `${left}%`, width: `${width}%` }}
                    />
                  );
                })}

              {/* Playhead */}
              <div
                className="pointer-events-none absolute bottom-0 top-0 w-0.5 bg-white shadow"
                style={{ left: `${Math.min(100, (currentTime / totalDur) * 100)}%` }}
              />
            </div>

            <div className="mt-2 flex items-center gap-4 text-[11px] text-slate-400">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-sky-500/35" />
                Chapters ({video.chapters.length})
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-amber-400" />
                Needs Review ({needsReviewCount})
              </span>
            </div>
          </div>
        </div>

        {/* Right: In-Video Search + Transcript / Chapters Panel */}
        <div className="flex flex-col rounded-2xl border border-slate-800 bg-slate-900/80 lg:col-span-5">
          {/* Tabs + Search */}
          <div className="space-y-3 border-b border-slate-800 p-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex gap-1 rounded-xl bg-slate-950 p-1">
                <button
                  onClick={() => setRightTab("transcript")}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    rightTab === "transcript"
                      ? "bg-slate-800 text-white"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  Transcript ({video.segments.length})
                </button>
                <button
                  onClick={() => setRightTab("chapters")}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    rightTab === "chapters"
                      ? "bg-slate-800 text-white"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <ListTree className="h-3.5 w-3.5" />
                  Chapters ({video.chapters.length})
                </button>
              </div>

              {rightTab === "transcript" ? (
                <button
                  onClick={() => setReviewOnly((v) => !v)}
                  className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition ${
                    reviewOnly
                      ? "border-amber-500/50 bg-amber-500/20 text-amber-200"
                      : "border-slate-800 bg-slate-950 text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
                  Review ({needsReviewCount})
                </button>
              ) : (
                <button
                  onClick={handleRechapter}
                  disabled={rechaptering}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-950 px-2.5 py-1.5 text-xs font-medium text-slate-300 hover:border-sky-500/40"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${rechaptering ? "animate-spin" : ""}`} />
                  Re-chapter
                </button>
              )}
            </div>

            {rightTab === "transcript" && (
              <div className="flex items-center gap-2">
                <div className="relative flex-1">
                  <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
                  <input
                    type="text"
                    value={localQuery}
                    onChange={(e) => setLocalQuery(e.target.value)}
                    placeholder="Ctrl+F inside this ASL video..."
                    className="w-full rounded-xl border border-slate-800 bg-slate-950 py-2 pl-9 pr-3 text-xs text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
                  />
                </div>
                <button
                  onClick={onOpenSignSearch}
                  title="Sign-to-Search inside this video"
                  className="inline-flex items-center gap-1.5 rounded-xl border border-sky-500/40 bg-sky-500/15 px-3 py-2 text-xs font-semibold text-sky-300 hover:bg-sky-500/25"
                >
                  <Camera className="h-4 w-4" />
                  Sign
                </button>
              </div>
            )}
          </div>

          {/* Scrollable body */}
          <div className="max-h-[540px] flex-1 space-y-2 overflow-y-auto p-3">
            {rightTab === "transcript" ? (
              visibleSegments.length === 0 ? (
                <div className="py-12 text-center text-sm text-slate-400">
                  No matching segments. Clear the filter or search to see the full transcript.
                </div>
              ) : (
                visibleSegments.map((seg) => {
                  const isActive = activeSegment?.id === seg.id;
                  const isEditing = editingId === seg.id;
                  const badge = confidenceBadge(seg.confidence, seg.edited);

                  return (
                    <div
                      key={seg.id}
                      ref={(el) => {
                        segRefs.current[seg.id] = el;
                      }}
                      className={`rounded-xl border p-3 transition ${
                        isActive
                          ? "border-sky-500/70 bg-sky-500/10"
                          : "border-slate-800/90 bg-slate-950/60 hover:border-slate-700"
                      }`}
                    >
                      <div className="mb-1.5 flex items-center justify-between gap-2">
                        <button
                          onClick={() => seekTo(seg.start_time)}
                          className="rounded-md bg-slate-800 px-2 py-0.5 font-mono text-[11px] font-semibold text-sky-300 hover:bg-sky-500 hover:text-slate-950"
                        >
                          {formatTime(seg.start_time)} – {formatTime(seg.end_time)}
                        </button>

                        <div className="flex items-center gap-1.5">
                          <span
                            className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${badge.className}`}
                          >
                            {badge.label}
                          </span>
                          {!isEditing && (
                            <button
                              onClick={() => startEditing(seg)}
                              className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
                              title="Edit caption or timestamps"
                            >
                              <Edit3 className="h-3.5 w-3.5" />
                            </button>
                          )}
                        </div>
                      </div>

                      {isEditing ? (
                        <div className="space-y-2">
                          <textarea
                            rows={2}
                            value={editText}
                            onChange={(e) => setEditText(e.target.value)}
                            className="w-full rounded-lg border border-slate-700 bg-slate-900 p-2 text-xs text-white focus:border-sky-500 focus:outline-none"
                          />
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-2 text-[11px] text-slate-400">
                              <label className="flex items-center gap-1">
                                Start
                                <input
                                  type="number"
                                  step="0.1"
                                  value={editStart}
                                  onChange={(e) => setEditStart(Number(e.target.value))}
                                  className="w-16 rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 font-mono text-white"
                                />
                              </label>
                              <label className="flex items-center gap-1">
                                End
                                <input
                                  type="number"
                                  step="0.1"
                                  value={editEnd}
                                  onChange={(e) => setEditEnd(Number(e.target.value))}
                                  className="w-16 rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 font-mono text-white"
                                />
                              </label>
                            </div>
                            <div className="flex items-center gap-1.5">
                              <button
                                onClick={() => setEditingId(null)}
                                className="rounded-lg border border-slate-700 px-2.5 py-1 text-xs text-slate-300 hover:bg-slate-800"
                              >
                                Cancel
                              </button>
                              <button
                                onClick={() => saveEdit(seg.id)}
                                disabled={saving}
                                className="rounded-lg bg-emerald-500 px-2.5 py-1 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                              >
                                {saving ? "Saving..." : "Save & Verify"}
                              </button>
                            </div>
                          </div>
                        </div>
                      ) : (
                        <p
                          onClick={() => seekTo(seg.start_time)}
                          className="cursor-pointer text-sm leading-relaxed text-slate-200"
                        >
                          {seg.text}
                        </p>
                      )}
                    </div>
                  );
                })
              )
            ) : (
              video.chapters.map((ch) => (
                <button
                  key={ch.id}
                  onClick={() => seekTo(ch.start_time)}
                  className="w-full rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 text-left transition hover:border-sky-500/50 hover:bg-slate-900"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-white">{ch.title}</span>
                    <span className="rounded-md bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-sky-300">
                      {formatTime(ch.start_time)}
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-400">{ch.summary}</p>
                  {ch.keywords.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {ch.keywords.slice(0, 4).map((kw) => (
                        <span
                          key={kw}
                          className="rounded-md bg-slate-800/80 px-2 py-0.5 text-[10px] text-slate-300"
                        >
                          #{kw}
                        </span>
                      ))}
                    </div>
                  )}
                </button>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
