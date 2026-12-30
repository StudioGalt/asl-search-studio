import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Camera,
  Clock,
  Film,
  Play,
  Plus,
  Search,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { deleteVideo, getHealth, listVideos, searchLibrary } from "./api";
import { SignToSearchModal } from "./components/SignToSearchModal";
import { StudioView } from "./components/StudioView";
import { UploadModal } from "./components/UploadModal";
import type { ClosestSignMatch, HealthInfo, SearchHit, VideoRecord } from "./types";
import { confidenceBadge, formatTime } from "./utils";

const SAMPLE_QUERIES = [
  "vehicle",
  "flood",
  "family",
  "alert app",
  "9-1-1",
  "see you again",
];

export default function App() {
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [videos, setVideos] = useState<VideoRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedVideo, setSelectedVideo] = useState<VideoRecord | null>(null);
  const [jumpTime, setJumpTime] = useState<number>(0);

  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[] | null>(null);
  const [closestSigns, setClosestSigns] = useState<ClosestSignMatch[]>([]);
  const [searching, setSearching] = useState(false);

  const [uploadOpen, setUploadOpen] = useState(false);
  const [signSearchOpen, setSignSearchOpen] = useState(false);

  async function loadAll() {
    setLoading(true);
    setError(null);
    try {
      const [h, vids] = await Promise.all([getHealth(), listVideos()]);
      setHealth(h);
      setVideos(vids);
    } catch (err) {
      setError(
        err instanceof Error
          ? `${err.message} — is FastAPI running on http://127.0.0.1:8000?`
          : "Could not reach backend API"
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function runSearch(text: string) {
    setQuery(text);
    const trimmed = text.trim();
    if (!trimmed) {
      setHits(null);
      setClosestSigns([]);
      return;
    }
    setSearching(true);
    try {
      const res = await searchLibrary(trimmed);
      setHits(res.hits);
      setClosestSigns(res.closest_signs ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setSearching(false);
    }
  }

  function openVideoAt(videoId: string, seconds = 0) {
    const found = videos.find((v) => v.id === videoId);
    if (!found) return;
    setJumpTime(seconds);
    setSelectedVideo(found);
  }

  function handleVideoUpdated(updated: VideoRecord) {
    setVideos((prev) => {
      const exists = prev.some((v) => v.id === updated.id);
      return exists ? prev.map((v) => (v.id === updated.id ? updated : v)) : [updated, ...prev];
    });
    setSelectedVideo(updated);
  }

  async function handleDeleteVideo(e: React.MouseEvent, vid: VideoRecord) {
    e.stopPropagation();
    if (!window.confirm(`Remove "${vid.title}" from your ASL library?`)) return;
    try {
      await deleteVideo(vid.id);
      setVideos((prev) => prev.filter((v) => v.id !== vid.id));
      getHealth().then(setHealth).catch(() => {});
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete video");
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-slate-950/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <button
            onClick={() => setSelectedVideo(null)}
            className="flex items-center gap-2.5 text-left"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-sky-400 to-indigo-500 text-slate-950 shadow-lg shadow-sky-500/20">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-white">
                ASL Search Studio
              </div>
              <div className="text-[11px] text-slate-400">
                Ctrl+F &amp; Caption Studio · Powered by Sign-Speak IRIS 5
              </div>
            </div>
          </button>

          <div className="flex items-center gap-2.5">
            {health && (
              <span
                className={`hidden items-center gap-1.5 rounded-full border px-3 py-1 text-[11px] font-semibold sm:inline-flex ${
                  health.mock_mode
                    ? "border-amber-500/40 bg-amber-500/10 text-amber-300"
                    : "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    health.mock_mode ? "bg-amber-400" : "bg-emerald-400"
                  }`}
                />
                {health.mock_mode
                  ? "Mock Mode (0 min used)"
                  : `Live IRIS 5 · ${health.indexed_non_demo_minutes.toFixed(1)} / 100 min`}
              </span>
            )}

            <button
              onClick={() => setSignSearchOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-sky-500/40 bg-sky-500/15 px-3 py-2 text-xs font-semibold text-sky-300 transition hover:bg-sky-500/25"
            >
              <Camera className="h-4 w-4" />
              Sign-to-Search
            </button>

            <button
              onClick={() => setUploadOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-sky-500 px-3.5 py-2 text-xs font-semibold text-slate-950 transition hover:bg-sky-400"
            >
              <Plus className="h-4 w-4" />
              Index Video
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {error && (
          <div className="mb-5 rounded-2xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
            {error}
          </div>
        )}

        {selectedVideo ? (
          <StudioView
            video={selectedVideo}
            initialTime={jumpTime}
            onBack={() => setSelectedVideo(null)}
            onVideoUpdated={handleVideoUpdated}
            onOpenSignSearch={() => setSignSearchOpen(true)}
          />
        ) : (
          <div className="space-y-8">
            {/* Hero Search Section */}
            <section className="rounded-3xl border border-slate-800 bg-gradient-to-b from-slate-900 to-slate-950 p-6 sm:p-8">
              <div className="max-w-2xl">
                <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
                  Search inside ASL videos by meaning — or by signing.
                </h1>
                <p className="mt-2 text-sm text-slate-400">
                  Index long-form ASL vlogs, lectures, and town halls with{" "}
                  <span className="font-mono text-sky-300">iris.5.gaze</span>. Jump directly to
                  exact signing timestamps, review low-confidence lines, and export clean captions.
                </p>
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  runSearch(query);
                }}
                className="mt-5 flex flex-col gap-2.5 sm:flex-row"
              >
                <div className="relative flex-1">
                  <Search className="pointer-events-none absolute left-4 top-3.5 h-4 w-4 text-slate-400" />
                  <input
                    type="text"
                    value={query}
                    onChange={(e) => {
                      const val = e.target.value;
                      setQuery(val);
                      if (!val.trim()) setHits(null);
                    }}
                    placeholder="Search across all ASL videos (e.g. 'vehicle', 'flood', 'family')..."
                    className="w-full rounded-2xl border border-slate-700 bg-slate-950 py-3 pl-11 pr-10 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
                  />
                  {query && (
                    <button
                      type="button"
                      onClick={() => {
                        setQuery("");
                        setHits(null);
                        setClosestSigns([]);
                      }}
                      className="absolute right-3 top-3 rounded p-0.5 text-slate-400 hover:text-white"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  )}
                </div>

                <button
                  type="submit"
                  className="rounded-2xl bg-sky-500 px-5 py-3 text-sm font-semibold text-slate-950 transition hover:bg-sky-400"
                >
                  {searching ? "Searching..." : "Search"}
                </button>

                <button
                  type="button"
                  onClick={() => setSignSearchOpen(true)}
                  className="inline-flex items-center justify-center gap-2 rounded-2xl border border-sky-500/40 bg-sky-500/15 px-5 py-3 text-sm font-semibold text-sky-300 transition hover:bg-sky-500/25"
                >
                  <Camera className="h-4 w-4" />
                  Sign Query
                </button>
              </form>

              <div className="mt-3.5 flex flex-wrap items-center gap-2 text-xs">
                <span className="text-slate-500">Try semantic search:</span>
                {SAMPLE_QUERIES.map((sq) => (
                  <button
                    key={sq}
                    onClick={() => runSearch(sq)}
                    className="rounded-full border border-slate-800 bg-slate-900 px-3 py-1 text-slate-300 transition hover:border-sky-500/50 hover:text-sky-300"
                  >
                    {sq}
                  </button>
                ))}
              </div>
            </section>

            {/* Cross-Video Search Results */}
            {hits !== null && (
              <section className="space-y-4">
                {/* Closest ASL-LEX Dictionary Words */}
                {closestSigns.length > 0 && (
                  <div className="rounded-2xl border border-indigo-500/30 bg-indigo-500/[0.06] p-4">
                    <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2 text-xs font-semibold text-indigo-200">
                        <BookOpen className="h-4 w-4 text-indigo-400" />
                        <span>Closest ASL-LEX Dictionary Signs</span>
                        <span className="rounded-full bg-indigo-500/20 px-2 py-0.5 text-[10px] font-medium text-indigo-300">
                          2,722 signs · CC BY 4.0
                        </span>
                      </div>
                      <span className="text-[11px] text-slate-400">
                        Click any sign to search your video library
                      </span>
                    </div>

                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                      {closestSigns.map((sign) => (
                        <button
                          key={`${sign.entry_id}-${sign.word}`}
                          onClick={() => runSearch(sign.word)}
                          className="flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-950/80 p-3 text-left transition hover:border-indigo-400/60 hover:bg-slate-900"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-sm font-bold uppercase tracking-wide text-white">
                              {sign.word}
                            </span>
                            <div className="flex items-center gap-1.5">
                              {sign.library_hits > 0 && (
                                <span className="rounded-md bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                                  {sign.library_hits} hit{sign.library_hits === 1 ? "" : "s"}
                                </span>
                              )}
                              <span className="rounded-md bg-indigo-500/15 px-1.5 py-0.5 font-mono text-[10px] text-indigo-300">
                                {Math.round(sign.similarity * 100)}%
                              </span>
                            </div>
                          </div>

                          <div className="mt-2 flex flex-wrap gap-1 text-[10px] text-slate-300">
                            {sign.handshape && (
                              <span className="rounded bg-slate-800 px-1.5 py-0.5">
                                Hand: {sign.handshape}
                              </span>
                            )}
                            {sign.location && (
                              <span className="rounded bg-slate-800 px-1.5 py-0.5">
                                Loc: {sign.location}
                              </span>
                            )}
                            {sign.sign_type && (
                              <span className="rounded bg-slate-800 px-1.5 py-0.5">
                                {sign.sign_type}
                              </span>
                            )}
                          </div>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-200">
                    Found {hits.length} matching ASL moment{hits.length === 1 ? "" : "s"} for{" "}
                    <span className="text-sky-300">&ldquo;{query}&rdquo;</span>
                  </h2>
                  <button
                    onClick={() => {
                      setQuery("");
                      setHits(null);
                      setClosestSigns([]);
                    }}
                    className="text-xs text-slate-400 hover:text-white"
                  >
                    Clear search
                  </button>
                </div>

                {hits.length === 0 ? (
                  <div className="rounded-2xl border border-slate-800 bg-slate-900/50 p-8 text-center text-sm text-slate-400">
                    No matching ASL segments found. Try another phrase or sign a broader query.
                  </div>
                ) : (
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    {hits.map((hit) => (
                      <button
                        key={`${hit.video_id}-${hit.segment_id}`}
                        onClick={() => openVideoAt(hit.video_id, hit.start_time)}
                        className="group flex flex-col justify-between rounded-2xl border border-slate-800 bg-slate-900/80 p-4 text-left transition hover:border-sky-500/60 hover:bg-slate-900"
                      >
                        <div>
                          <div className="flex items-center justify-between gap-2">
                            <span className="truncate text-xs font-semibold text-sky-300">
                              {hit.video_title}
                            </span>
                            <span className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-sky-500/15 px-2.5 py-0.5 font-mono text-xs font-semibold text-sky-300 group-hover:bg-sky-500 group-hover:text-slate-950">
                              <Play className="h-3 w-3 fill-current" />
                              {formatTime(hit.start_time)}
                            </span>
                          </div>
                          <p className="mt-2 text-sm leading-relaxed text-slate-100">
                            &ldquo;{hit.text}&rdquo;
                          </p>
                        </div>

                        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                          <span>{hit.chapter_title ? `Chapter: ${hit.chapter_title}` : hit.signer}</span>
                          <span>Match {Math.round(hit.score * 100)}%</span>
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </section>
            )}

            {/* Indexed ASL Video Library */}
            <section className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-base font-semibold text-white">
                  <Film className="h-4 w-4 text-sky-400" />
                  Indexed ASL Library ({videos.length})
                </h2>
              </div>

              {loading ? (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                  {[1, 2, 3].map((n) => (
                    <div
                      key={n}
                      className="h-64 animate-pulse rounded-2xl border border-slate-800 bg-slate-900/60"
                    />
                  ))}
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {videos.map((vid) => {
                    const reviewCount = vid.segments.filter(
                      (s) => !s.edited && s.confidence < 0.85
                    ).length;
                    const badge = confidenceBadge(vid.overall_confidence ?? 0.9);
                    return (
                      <button
                        key={vid.id}
                        onClick={() => openVideoAt(vid.id, 0)}
                        className="group flex flex-col overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/75 text-left transition hover:border-sky-500/60 hover:bg-slate-900"
                      >
                        <div className="relative aspect-video w-full overflow-hidden bg-slate-950">
                          {vid.thumbnail_url ? (
                            <img
                              src={vid.thumbnail_url}
                              alt={vid.title}
                              className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.03]"
                            />
                          ) : (
                            <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-slate-900 to-slate-950">
                              <Film className="h-10 w-10 text-slate-700" />
                            </div>
                          )}
                          <span className="absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-md bg-black/75 px-2 py-0.5 font-mono text-[11px] text-white">
                            <Clock className="h-3 w-3 text-sky-400" />
                            {formatTime(vid.duration_seconds)}
                          </span>
                          <span className="absolute left-2 top-2 rounded-md bg-slate-950/80 px-2 py-0.5 font-mono text-[10px] font-semibold text-sky-300">
                            {vid.model}
                          </span>
                          <span
                            role="button"
                            tabIndex={0}
                            title="Delete video from library"
                            onClick={(e) => handleDeleteVideo(e, vid)}
                            onKeyDown={(e) => {
                              if (e.key === "Enter" || e.key === " ") {
                                handleDeleteVideo(e as unknown as React.MouseEvent, vid);
                              }
                            }}
                            className="absolute right-2 top-2 rounded-lg bg-slate-950/80 p-1.5 text-slate-400 opacity-0 transition hover:bg-rose-600 hover:text-white group-hover:opacity-100"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </span>
                        </div>

                        <div className="flex flex-1 flex-col justify-between p-4">
                          <div>
                            <h3 className="line-clamp-2 text-sm font-semibold text-white group-hover:text-sky-300">
                              {vid.title}
                            </h3>
                            <p className="mt-1 text-xs text-slate-400">{vid.signer}</p>
                            {(vid.attribution || vid.license) && (
                              <p className="mt-1 truncate text-[11px] text-slate-500">
                                {vid.attribution}
                                {vid.attribution && vid.license ? " · " : ""}
                                {vid.license}
                              </p>
                            )}
                            <p className="mt-2 line-clamp-2 text-xs text-slate-400">
                              {vid.description || vid.translation}
                            </p>
                          </div>

                          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80 pt-3 text-[11px]">
                            <span className="text-slate-400">
                              {vid.chapters.length} chapters · {vid.segments.length} captions
                            </span>
                            <div className="flex items-center gap-1.5">
                              {reviewCount > 0 && (
                                <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/40 bg-amber-500/15 px-2 py-0.5 text-[10px] font-semibold text-amber-300">
                                  <AlertTriangle className="h-2.5 w-2.5" />
                                  {reviewCount} review
                                </span>
                              )}
                              <span
                                className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${badge.className}`}
                              >
                                {Math.round((vid.overall_confidence ?? 0.9) * 100)}%
                              </span>
                            </div>
                          </div>
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}
            </section>
          </div>
        )}
      </main>

      <UploadModal
        open={uploadOpen}
        mockMode={health?.mock_mode ?? true}
        onClose={() => setUploadOpen(false)}
        onIndexed={(rec) => {
          handleVideoUpdated(rec);
          setJumpTime(0);
          getHealth().then(setHealth).catch(() => {});
        }}
      />

      <footer className="mt-10 border-t border-slate-900 px-4 py-5 text-center text-[11px] text-slate-500">
        ASL Search Studio · Built for The IRIS 5 Hackathon (Sign-Speak) · Lexical metadata via
        ASL-LEX 2.0 (Caselli et al., CC BY 4.0). The appearance of U.S. government / FEMA visual
        information does not imply or constitute agency endorsement.
      </footer>

      <SignToSearchModal
        open={signSearchOpen}
        videoId={selectedVideo?.id}
        maxSeconds={Math.min(6, health?.max_sign_query_duration_seconds ?? 6)}
        onClose={() => setSignSearchOpen(false)}
        onApplyQuery={(recognized, foundHits, foundClosest) => {
          if (!selectedVideo) {
            setQuery(recognized);
            setHits(foundHits);
            setClosestSigns(foundClosest ?? []);
          }
        }}
        onJumpToHit={(hit) => openVideoAt(hit.video_id, hit.start_time)}
      />
    </div>
  );
}
