export type IrisModel =
  | "iris.5.glimpse"
  | "iris.5.glance"
  | "iris.5.view"
  | "iris.5.gaze";

export type JobStatus = "queued" | "processing" | "completed" | "failed";

export interface Segment {
  id: string;
  start_time: number;
  end_time: number;
  text: string;
  confidence: number;
  edited: boolean;
}

export interface Chapter {
  id: string;
  title: string;
  start_time: number;
  end_time: number;
  summary: string;
  keywords: string[];
}

export interface VideoRecord {
  id: string;
  title: string;
  description: string;
  signer: string;
  attribution?: string;
  license?: string;
  source_type: "demo" | "upload" | "url";
  source_url?: string | null;
  media_url: string;
  thumbnail_url?: string | null;
  duration_seconds: number;
  api_input_seconds?: number;
  model: string;
  status: JobStatus;
  sign_speak_job_id?: string | null;
  error_message?: string | null;
  overall_confidence?: number | null;
  translation: string;
  segments: Segment[];
  chapters: Chapter[];
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface SearchHit {
  video_id: string;
  video_title: string;
  signer: string;
  thumbnail_url?: string | null;
  segment_id: string;
  start_time: number;
  end_time: number;
  text: string;
  confidence: number;
  chapter_title?: string | null;
  score: number;
  matched_terms: string[];
}

export interface ClosestSignMatch {
  entry_id: string;
  lemma_id: string;
  word: string;
  similarity: number;
  handshape: string;
  non_dominant_handshape: string;
  location: string;
  movement: string;
  sign_type: string;
  lexical_class: string;
  source: string;
  library_hits: number;
}

export interface SearchResponse {
  query: string;
  total_hits: number;
  hits: SearchHit[];
  closest_signs?: ClosestSignMatch[];
}

export interface SignSearchResponse {
  recognized_query: string;
  confidence: number;
  model: string;
  mock_mode: boolean;
  duration_seconds: number;
  total_hits: number;
  hits: SearchHit[];
  closest_signs?: ClosestSignMatch[];
}

export interface HealthInfo {
  status: string;
  mock_mode: boolean;
  has_api_key: boolean;
  ffmpeg_available: boolean;
  video_count: number;
  indexed_non_demo_minutes: number;
  max_upload_duration_seconds: number;
  max_sign_query_duration_seconds: number;
}
