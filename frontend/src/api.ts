export type Source =
  "synthetic_geometry" | "consented_photo" | "uploaded_video" | "webcam";
export type JobStatus =
  | "idle"
  | "queued"
  | "running"
  | "pausing"
  | "paused"
  | "stopping"
  | "completed"
  | "stopped"
  | "failed";
export interface Observation {
  job_id?: string;
  observed_at_utc: string;
  source: Source;
  frame_index: number;
  source_time_seconds: number | null;
  people_in_frame: number;
  processing_seconds: number;
  processing_fps: number | null;
  maximum_svm_score: number | null;
  score_threshold: number;
  max_width: number;
}
export interface Settings {
  min_score: number;
  max_width: number;
  max_frames: number;
  max_seconds: number;
  stride: number;
  camera_index: number;
}
export interface State {
  csrf_token?: string;
  job: {
    id: string | null;
    status: JobStatus;
    source: Source | null;
    frames: number;
    settings: Settings;
    capture_released: boolean | null;
    detail?: string;
  };
  summary: {
    analyzed_frames: number;
    latest_count: number | null;
    peak_count: number | null;
    processing_fps: number | null;
    latency_ms: number | null;
    maximum_svm_score: number | null;
    bounded_scan?: boolean;
    complete_video?: boolean;
    source?: Source;
  };
  model: Record<string, unknown> | null;
  preview_version: number;
  timeline: Observation[];
  limits?: Record<string, unknown>;
  limitations?: string[] | string;
}
export interface History {
  items: Observation[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
  retained_limit: number;
}
let csrfToken = "";
export async function request<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.method && init.method !== "GET")
    headers.set("x-csrf-token", csrfToken);
  const response = await fetch(path, {
    ...init,
    headers,
    credentials: "same-origin",
  });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    throw new Error(
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail
              .map((x: { msg?: string }) => x.msg || "Invalid input")
              .join("; ")
          : "The local service could not complete this request.",
    );
  }
  if (body?.csrf_token) csrfToken = body.csrf_token;
  return body as T;
}
export const sourceLabel: Record<Source, string> = {
  synthetic_geometry: "Synthetic geometry",
  consented_photo: "Consented image",
  uploaded_video: "Uploaded video",
  webcam: "Local webcam",
};
export function number(value: number | null | undefined, decimals = 0) {
  return value == null || !Number.isFinite(value)
    ? "—"
    : value.toFixed(decimals);
}
