import React, { useEffect, useRef, useState } from "react";
import { Camera, Film, Loader2, Search, Square, Upload, Video, X } from "lucide-react";
import { signToSearch } from "../api";
import type { ClosestSignMatch, SearchHit, SignSearchResponse } from "../types";
import { formatTime } from "../utils";

interface SignToSearchModalProps {
  open: boolean;
  videoId?: string;
  maxSeconds?: number;
  onClose: () => void;
  onApplyQuery: (query: string, hits: SearchHit[], closest?: ClosestSignMatch[]) => void;
  onJumpToHit: (hit: SearchHit) => void;
}

export const SignToSearchModal: React.FC<SignToSearchModalProps> = ({
  open,
  videoId,
  maxSeconds = 6,
  onClose,
  onApplyQuery,
  onJumpToHit,
}) => {
  const [mode, setMode] = useState<"clip" | "webcam">("clip");

  // Clip mode state
  const [clipFile, setClipFile] = useState<File | null>(null);
  const [clipPreviewUrl, setClipPreviewUrl] = useState<string | null>(null);

  // Webcam mode state
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);

  const [cameraReady, setCameraReady] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);

  // Shared submission state
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<SignSearchResponse | null>(null);

  useEffect(() => {
    if (!open) {
      cleanupMedia();
      setResult(null);
      setError(null);
      setElapsed(0);
      return;
    }
    if (mode !== "webcam") {
      cleanupMedia();
      return;
    }

    let cancelled = false;
    async function initCamera() {
      setCameraError(null);
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { width: { ideal: 960 }, height: { ideal: 540 }, facingMode: "user" },
          audio: false,
        });
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
        setCameraReady(true);
      } catch (err) {
        setCameraError(
          err instanceof Error
            ? `Camera unavailable: ${err.message}`
            : "Unable to access webcam. Switch to Sign Clip Query to upload a short ASL clip."
        );
      }
    }

    initCamera();
    return () => {
      cancelled = true;
      cleanupMedia();
    };
  }, [open, mode]);

  useEffect(() => {
    return () => {
      if (clipPreviewUrl) URL.revokeObjectURL(clipPreviewUrl);
    };
  }, [clipPreviewUrl]);

  function cleanupMedia() {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      try {
        recorderRef.current.stop();
      } catch {
        // ignore
      }
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    setCameraReady(false);
    setRecording(false);
  }

  function handleSelectClip(file: File | null) {
    if (!file) return;
    if (clipPreviewUrl) URL.revokeObjectURL(clipPreviewUrl);
    setClipFile(file);
    setClipPreviewUrl(URL.createObjectURL(file));
    setError(null);
    setResult(null);
  }

  function startRecording() {
    if (!streamRef.current) return;
    setError(null);
    setResult(null);
    chunksRef.current = [];

    const preferredTypes = [
      "video/webm;codecs=vp9",
      "video/webm;codecs=vp8",
      "video/webm",
      "video/mp4",
    ];
    const mimeType = preferredTypes.find((t) => MediaRecorder.isTypeSupported(t)) || "";

    const recorder = new MediaRecorder(
      streamRef.current,
      mimeType ? { mimeType } : undefined
    );
    recorderRef.current = recorder;

    recorder.ondataavailable = (ev) => {
      if (ev.data && ev.data.size > 0) chunksRef.current.push(ev.data);
    };

    recorder.onstop = async () => {
      if (timerRef.current) {
        window.clearInterval(timerRef.current);
        timerRef.current = null;
      }
      setRecording(false);
      const blob = new Blob(chunksRef.current, { type: mimeType || "video/webm" });
      if (blob.size < 500) {
        setError("Clip was too short—please sign for 2–5 seconds.");
        return;
      }
      await sendClip(blob);
    };

    recorder.start(250);
    setRecording(true);
    setElapsed(0);

    const startedAt = Date.now();
    timerRef.current = window.setInterval(() => {
      const sec = (Date.now() - startedAt) / 1000;
      setElapsed(Math.min(maxSeconds, sec));
      if (sec >= maxSeconds && recorder.state === "recording") {
        recorder.stop();
      }
    }, 100);
  }

  function stopRecording() {
    if (recorderRef.current && recorderRef.current.state === "recording") {
      recorderRef.current.stop();
    }
  }

  async function sendClip(blob: Blob) {
    setSubmitting(true);
    setError(null);
    try {
      const res = await signToSearch(blob, videoId);
      setResult(res);
      onApplyQuery(res.recognized_query, res.hits, res.closest_signs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-to-Search failed");
    } finally {
      setSubmitting(false);
    }
  }

  if (!open) return null;

  const progressPct = Math.min(100, (elapsed / maxSeconds) * 100);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="w-full max-w-2xl overflow-hidden rounded-2xl border border-slate-800 bg-slate-900 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sky-500/15 text-sky-400">
              <Camera className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-white">
                Sign-to-Search (ASL Video Query)
              </h2>
              <p className="text-xs text-slate-400">
                Sign a short ASL query → translated by{" "}
                <span className="font-mono text-sky-300">iris.5.glimpse</span> → jumps directly to
                matching timestamps
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
            aria-label="Close Sign-to-Search"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-4 p-5">
          {/* Mode switcher */}
          <div className="grid grid-cols-2 gap-2 rounded-xl bg-slate-950 p-1">
            <button
              type="button"
              onClick={() => setMode("clip")}
              className={`flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-semibold transition ${
                mode === "clip"
                  ? "bg-slate-800 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Film className="h-4 w-4 text-sky-400" />
              Sign Clip Query (2–12s)
            </button>
            <button
              type="button"
              onClick={() => setMode("webcam")}
              className={`flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-semibold transition ${
                mode === "webcam"
                  ? "bg-slate-800 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Camera className="h-4 w-4 text-sky-400" />
              Live Webcam
            </button>
          </div>

          {mode === "clip" ? (
            <div className="space-y-3">
              {clipPreviewUrl ? (
                <div className="relative overflow-hidden rounded-xl border border-slate-800 bg-black">
                  <video
                    src={clipPreviewUrl}
                    controls
                    playsInline
                    className="aspect-video w-full bg-slate-950"
                  />
                  <div className="flex items-center justify-between border-t border-slate-800 bg-slate-950/90 px-3 py-2 text-xs">
                    <span className="truncate font-medium text-slate-200">{clipFile?.name}</span>
                    <label className="cursor-pointer font-semibold text-sky-400 hover:text-sky-300">
                      Change Clip
                      <input
                        type="file"
                        accept="video/mp4,video/webm,video/quicktime,.mp4,.webm,.mov"
                        className="hidden"
                        onChange={(e) => handleSelectClip(e.target.files?.[0] || null)}
                      />
                    </label>
                  </div>
                </div>
              ) : (
                <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-700 bg-slate-950/60 px-6 py-10 text-center transition hover:border-sky-500/60">
                  <Upload className="mb-2.5 h-8 w-8 text-sky-400" />
                  <span className="text-sm font-semibold text-white">
                    Choose a short ASL query clip (.mp4 / .webm)
                  </span>
                  <span className="mt-1 text-xs text-slate-400">
                    2–12 seconds · clean front framing · translated via{" "}
                    <span className="font-mono text-sky-300">iris.5.glimpse</span>
                  </span>
                  <input
                    type="file"
                    accept="video/mp4,video/webm,video/quicktime,.mp4,.webm,.mov"
                    className="hidden"
                    onChange={(e) => handleSelectClip(e.target.files?.[0] || null)}
                  />
                </label>
              )}

              <div className="flex items-center justify-between gap-3">
                <span className="text-xs text-slate-400">
                  Clips over 12 MB auto-compress to 720p before upload.
                </span>
                <button
                  onClick={() => clipFile && sendClip(clipFile)}
                  disabled={!clipFile || submitting}
                  className="inline-flex items-center gap-2 rounded-xl bg-sky-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {submitting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Translating ASL...
                    </>
                  ) : (
                    <>
                      <Search className="h-4 w-4" />
                      Translate &amp; Search Library
                    </>
                  )}
                </button>
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              {/* Webcam preview with ASL framing box */}
              <div className="relative aspect-video overflow-hidden rounded-xl border border-slate-800 bg-slate-950">
                <video
                  ref={videoRef}
                  autoPlay
                  muted
                  playsInline
                  className="h-full w-full -scale-x-100 object-cover"
                />

                {cameraReady && (
                  <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
                    <div className="h-[84%] w-[68%] rounded-2xl border-2 border-dashed border-sky-400/45 bg-sky-400/[0.03]">
                      <span className="m-2 inline-block rounded bg-slate-950/70 px-2 py-0.5 text-[11px] text-sky-200">
                        Keep head &amp; signing space inside frame
                      </span>
                    </div>
                  </div>
                )}

                {recording && (
                  <div className="absolute right-3 top-3 flex items-center gap-2 rounded-full bg-rose-600/90 px-3 py-1 text-xs font-semibold text-white">
                    <span className="h-2 w-2 animate-pulse rounded-full bg-white" />
                    Recording {elapsed.toFixed(1)}s / {maxSeconds}s
                  </div>
                )}

                {cameraError && (
                  <div className="absolute inset-0 flex flex-col items-center justify-center p-6 text-center">
                    <Video className="mb-2 h-8 w-8 text-slate-500" />
                    <p className="text-sm text-rose-300">{cameraError}</p>
                  </div>
                )}
              </div>

              <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                <div
                  className={`h-full transition-all duration-100 ${
                    recording ? "bg-rose-500" : "bg-sky-500"
                  }`}
                  style={{ width: `${progressPct}%` }}
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="text-xs text-slate-400">
                  Auto-stops at {maxSeconds}s to protect your Sign-Speak API minutes.
                </div>
                {!recording ? (
                  <button
                    onClick={startRecording}
                    disabled={!cameraReady || submitting}
                    className="inline-flex items-center gap-2 rounded-xl bg-sky-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {submitting ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" />
                        Translating ASL...
                      </>
                    ) : (
                      <>
                        <Camera className="h-4 w-4" />
                        Start Signing Query
                      </>
                    )}
                  </button>
                ) : (
                  <button
                    onClick={stopRecording}
                    className="inline-flex items-center gap-2 rounded-xl bg-rose-500 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-rose-400"
                  >
                    <Square className="h-4 w-4 fill-current" />
                    Stop &amp; Search
                  </button>
                )}
              </div>
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
              {error}
            </div>
          )}

          {/* Recognized ASL query & quick hits */}
          {result && (
            <div className="space-y-3 rounded-xl border border-slate-800 bg-slate-950/70 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-xs text-slate-400">
                  <Search className="h-3.5 w-3.5 text-sky-400" />
                  <span>Recognized ASL Query ({result.model}):</span>
                  {result.mock_mode && (
                    <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-300">
                      MOCK MODE
                    </span>
                  )}
                </div>
                <span className="rounded-full border border-sky-500/30 bg-sky-500/10 px-2.5 py-0.5 text-xs text-sky-300">
                  {Math.round(result.confidence * 100)}% confidence
                </span>
              </div>

              <p className="text-base font-medium text-white">
                &ldquo;{result.recognized_query || "(no signing detected)"}&rdquo;
              </p>

              {result.closest_signs && result.closest_signs.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                  <span className="text-slate-400">Closest ASL-LEX signs:</span>
                  {result.closest_signs.slice(0, 4).map((sign) => (
                    <span
                      key={sign.entry_id}
                      className="rounded-md border border-indigo-500/35 bg-indigo-500/10 px-2 py-0.5 font-semibold text-indigo-200"
                    >
                      {sign.word.toUpperCase()}
                      {sign.handshape ? ` · ${sign.handshape}` : ""}
                      {sign.location ? ` · ${sign.location}` : ""}
                    </span>
                  ))}
                </div>
              )}

              {result.hits.length === 0 ? (
                <p className="text-sm text-slate-400">
                  No matching clips found yet. Try a clip with a topic covered in your library.
                </p>
              ) : (
                <div className="max-h-48 space-y-2 overflow-y-auto pr-1">
                  {result.hits.slice(0, 6).map((hit) => (
                    <button
                      key={`${hit.video_id}-${hit.segment_id}`}
                      onClick={() => {
                        onJumpToHit(hit);
                        onClose();
                      }}
                      className="flex w-full items-start justify-between gap-3 rounded-lg border border-slate-800 bg-slate-900 p-2.5 text-left transition hover:border-sky-500/50 hover:bg-slate-800/80"
                    >
                      <div className="min-w-0">
                        <div className="truncate text-xs font-medium text-sky-300">
                          {hit.video_title}
                        </div>
                        <p className="mt-0.5 line-clamp-2 text-xs text-slate-200">{hit.text}</p>
                      </div>
                      <span className="shrink-0 rounded bg-slate-800 px-2 py-0.5 font-mono text-xs text-sky-300">
                        {formatTime(hit.start_time)}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
