import type {
  HealthInfo,
  IrisModel,
  SearchResponse,
  SignSearchResponse,
  VideoRecord,
} from "./types";

async function parseJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) message = String(body.detail);
    } catch {
      const text = await res.text();
      if (text) message = text.slice(0, 300);
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export async function getHealth(): Promise<HealthInfo> {
  return parseJson<HealthInfo>(await fetch("/api/health"));
}

export async function listVideos(): Promise<VideoRecord[]> {
  return parseJson<VideoRecord[]>(await fetch("/api/videos"));
}

export async function getVideo(videoId: string): Promise<VideoRecord> {
  return parseJson<VideoRecord>(await fetch(`/api/videos/${videoId}`));
}

export async function pollVideoStatus(videoId: string): Promise<VideoRecord> {
  return parseJson<VideoRecord>(await fetch(`/api/videos/${videoId}/status`));
}

export async function indexVideoUrl(payload: {
  url: string;
  title: string;
  description: string;
  signer: string;
  attribution?: string;
  license?: string;
  model: IrisModel;
  tags: string[];
}): Promise<VideoRecord> {
  return parseJson<VideoRecord>(
    await fetch("/api/videos/index-url", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    })
  );
}

export async function uploadVideoFile(payload: {
  file: File;
  title: string;
  description: string;
  signer: string;
  attribution?: string;
  license?: string;
  sourceUrl?: string;
  model: IrisModel;
  tags: string;
}): Promise<VideoRecord> {
  const form = new FormData();
  form.append("file", payload.file);
  form.append("title", payload.title);
  form.append("description", payload.description);
  form.append("signer", payload.signer);
  if (payload.attribution) form.append("attribution", payload.attribution);
  if (payload.license) form.append("license", payload.license);
  if (payload.sourceUrl) form.append("source_url", payload.sourceUrl);
  form.append("model", payload.model);
  form.append("tags", payload.tags);

  return parseJson<VideoRecord>(
    await fetch("/api/videos/upload", {
      method: "POST",
      body: form,
    })
  );
}

export async function updateSegment(
  videoId: string,
  segmentId: string,
  patch: { text?: string; start_time?: number; end_time?: number }
): Promise<VideoRecord> {
  return parseJson<VideoRecord>(
    await fetch(`/api/videos/${videoId}/segments/${segmentId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patch),
    })
  );
}

export async function rechapterVideo(videoId: string): Promise<VideoRecord> {
  return parseJson<VideoRecord>(
    await fetch(`/api/videos/${videoId}/rechapter`, { method: "POST" })
  );
}

export async function deleteVideo(videoId: string): Promise<void> {
  await parseJson<{ deleted: boolean }>(
    await fetch(`/api/videos/${videoId}`, { method: "DELETE" })
  );
}

export async function fetchExportText(
  videoId: string,
  format: "srt" | "vtt" | "youtube" | "json"
): Promise<string> {
  const res = await fetch(`/api/videos/${videoId}/export/${format}`);
  if (!res.ok) throw new Error(`Export failed (${res.status})`);
  return await res.text();
}

export async function searchLibrary(
  query: string,
  videoId?: string
): Promise<SearchResponse> {
  const params = new URLSearchParams({ q: query });
  if (videoId) params.set("video_id", videoId);
  return parseJson<SearchResponse>(await fetch(`/api/search?${params.toString()}`));
}

export async function signToSearch(
  clipBlob: Blob,
  videoId?: string
): Promise<SignSearchResponse> {
  const form = new FormData();
  const ext = clipBlob.type.includes("mp4") ? "mp4" : "webm";
  form.append("file", clipBlob, `sign_query.${ext}`);
  if (videoId) form.append("video_id", videoId);

  return parseJson<SignSearchResponse>(
    await fetch("/api/search/sign", {
      method: "POST",
      body: form,
    })
  );
}
