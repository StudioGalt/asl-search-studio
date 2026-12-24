import React, { useState } from "react";
import { Globe, Loader2, Upload, X } from "lucide-react";
import { indexVideoUrl, pollVideoStatus, uploadVideoFile } from "../api";
import type { IrisModel, VideoRecord } from "../types";

interface UploadModalProps {
  open: boolean;
  mockMode: boolean;
  onClose: () => void;
  onIndexed: (video: VideoRecord) => void;
}

const MODEL_OPTIONS: { id: IrisModel; label: string; hint: string }[] = [
  {
    id: "iris.5.gaze",
    label: "IRIS 5 Gaze (Recommended)",
    hint: "Highest accuracy for long-form ASL videos (~2.5 min per 10-min video)",
  },
  {
    id: "iris.5.view",
    label: "IRIS 5 View",
    hint: "Great accuracy with faster turnaround",
  },
  {
    id: "iris.5.glimpse",
    label: "IRIS 5 Glimpse",
    hint: "Fastest tier — great for quick test clips",
  },
];

export const UploadModal: React.FC<UploadModalProps> = ({
  open,
  mockMode,
  onClose,
  onIndexed,
}) => {
  const [tab, setTab] = useState<"upload" | "url">("upload");
  const [file, setFile] = useState<File | null>(null);
  const [url, setUrl] = useState("");
  const [title, setTitle] = useState("");
  const [signer, setSigner] = useState("");
  const [attribution, setAttribution] = useState("");
  const [license, setLicense] = useState("");
  const [sourceLink, setSourceLink] = useState("");
  const [description, setDescription] = useState("");
  const [tags, setTags] = useState("");
  const [model, setModel] = useState<IrisModel>("iris.5.gaze");
  const [statusText, setStatusText] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  async function waitForCompletion(initial: VideoRecord): Promise<VideoRecord> {
    let current = initial;
    let attempts = 0;
    while (
      (current.status === "queued" || current.status === "processing") &&
      attempts < 90
    ) {
      setStatusText(
        current.status === "queued"
          ? "Queued on Sign-Speak IRIS 5..."
          : "Translating ASL & extracting timestamps..."
      );
      await new Promise((r) => setTimeout(r, 1500));
      current = await pollVideoStatus(current.id);
      attempts += 1;
    }
    return current;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    setStatusText("Submitting video...");

    try {
      let record: VideoRecord;
      if (tab === "upload") {
        if (!file) throw new Error("Please select an .mp4, .webm, or .mov video.");
        record = await uploadVideoFile({
          file,
          title: title.trim() || file.name.replace(/\.[^.]+$/, ""),
          description: description.trim(),
          signer: signer.trim() || "ASL Signer",
          attribution: attribution.trim(),
          license: license.trim(),
          sourceUrl: sourceLink.trim(),
          model,
          tags: tags.trim(),
        });
      } else {
        if (!url.trim()) throw new Error("Please enter a direct video URL.");
        record = await indexVideoUrl({
          url: url.trim(),
          title: title.trim() || "Indexed ASL Video",
          description: description.trim(),
          signer: signer.trim() || "ASL Signer",
          attribution: attribution.trim(),
          license: license.trim(),
          model,
          tags: tags
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
        });
      }

      const finalRecord = await waitForCompletion(record);
      if (finalRecord.status === "failed") {
        throw new Error(finalRecord.error_message || "Indexing failed.");
      }

      onIndexed(finalRecord);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to index video");
    } finally {
      setSubmitting(false);
      setStatusText(null);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="w-full max-w-xl rounded-2xl border border-slate-800 bg-slate-900 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-white">Index New ASL Video</h2>
            <p className="text-xs text-slate-400">
              {mockMode
                ? "Running in Mock Mode (0 API minutes used) — switch SIGN_SPEAK_MOCK_MODE=false in backend/.env for live IRIS 5"
                : "Live Sign-Speak IRIS 5 indexing — results are cached locally so you never pay twice"}
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-5">
          {/* Source toggle */}
          <div className="grid grid-cols-2 gap-2 rounded-xl bg-slate-950 p-1">
            <button
              type="button"
              onClick={() => setTab("upload")}
              className={`flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-semibold transition ${
                tab === "upload"
                  ? "bg-slate-800 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Upload className="h-4 w-4" />
              Upload Video File
            </button>
            <button
              type="button"
              onClick={() => setTab("url")}
              className={`flex items-center justify-center gap-2 rounded-lg py-2 text-xs font-semibold transition ${
                tab === "url"
                  ? "bg-slate-800 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Globe className="h-4 w-4" />
              Direct Video URL
            </button>
          </div>

          {tab === "upload" ? (
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-700 bg-slate-950/60 p-6 text-center transition hover:border-sky-500/60">
              <Upload className="mb-2 h-7 w-7 text-sky-400" />
              <span className="text-sm font-medium text-slate-200">
                {file ? file.name : "Choose an .mp4, .webm, or .mov ASL video"}
              </span>
              <span className="mt-1 text-xs text-slate-500">
                Duration guardrails protect your 100 free API minutes
              </span>
              <input
                type="file"
                accept="video/mp4,video/webm,video/quicktime,.mp4,.webm,.mov"
                className="hidden"
                onChange={(e) => {
                  const picked = e.target.files?.[0] || null;
                  setFile(picked);
                  if (picked && !title) {
                    setTitle(picked.name.replace(/\.[^.]+$/, ""));
                  }
                }}
              />
            </label>
          ) : (
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Public Video URL (.mp4 / .webm)
              </label>
              <input
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://example.com/asl-talk.mp4"
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">Title</label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Spring Community Update"
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">Signer</label>
              <input
                type="text"
                value={signer}
                onChange={(e) => setSigner(e.target.value)}
                placeholder="Signer name or channel"
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">
              IRIS 5 Model Tier
            </label>
            <div className="space-y-2">
              {MODEL_OPTIONS.map((opt) => (
                <label
                  key={opt.id}
                  className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3 transition ${
                    model === opt.id
                      ? "border-sky-500 bg-sky-500/10"
                      : "border-slate-800 bg-slate-950/60 hover:border-slate-700"
                  }`}
                >
                  <input
                    type="radio"
                    name="iris-model"
                    checked={model === opt.id}
                    onChange={() => setModel(opt.id)}
                    className="mt-1 accent-sky-500"
                  />
                  <div>
                    <div className="text-xs font-semibold text-white">{opt.label}</div>
                    <div className="text-[11px] text-slate-400">{opt.hint}</div>
                  </div>
                </label>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Source / Attribution (optional)
              </label>
              <input
                type="text"
                value={attribution}
                onChange={(e) => setAttribution(e.target.value)}
                placeholder="e.g., Creator via Pexels (#5211959)"
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                License (optional)
              </label>
              <input
                type="text"
                value={license}
                onChange={(e) => setLicense(e.target.value)}
                placeholder="e.g., Pexels License / Public Domain / CC-BY"
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          {tab === "upload" && (
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Original Source Link (optional, for citation)
              </label>
              <input
                type="url"
                value={sourceLink}
                onChange={(e) => setSourceLink(e.target.value)}
                placeholder="https://www.pexels.com/video/..."
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">
              Tags (comma-separated, optional)
            </label>
            <input
              type="text"
              value={tags}
              onChange={(e) => setTags(e.target.value)}
              placeholder="lecture, tutorial, community"
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
            />
          </div>

          {error && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
              {error}
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="rounded-xl border border-slate-700 px-4 py-2 text-xs font-semibold text-slate-300 hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-xl bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  {statusText || "Indexing..."}
                </>
              ) : (
                "Index with IRIS 5"
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
