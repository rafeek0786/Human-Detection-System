# Vision Command local API

Run the adapter on `127.0.0.1:8604` only, with proxy header trust disabled. The unchanged Streamlit entry point remains available separately. No camera, private folder, upload, or native model is opened during import or initial page load.

`GET /api/state` creates a bounded RAM session and returns an HttpOnly SameSite Strict cookie and `csrf_token`. Send that token as `X-CSRF-Token` on all mutations. All API requests require a loopback peer and Host; Origin, if supplied, must exactly match the request origin. Forwarded headers, cross-site requests and WebSockets are refused. Sessions expire after 30 minutes of inactivity; at most four are retained. Authentication and consent happen before multipart parsing. There are no accounts, remote execution, remote sources, or cloud inference.

## State and jobs

State contains `job`, `summary`, `model`, `preview_version`, `timeline`, `limits`, and `limitations`. `job` includes `id`, `status`, `source`, `frames`, `settings`, and `capture_released`. Status is `idle`, `queued`, `running`, `pausing`, `paused`, `stopping`, `completed`, `stopped`, or `failed`. Native model metadata is null before a job prepares it. Summary contains analyzed_frames and nullable latest_count, peak_count, processing_fps, latency_ms and maximum_svm_score. Before inference these measurements are null, not invented zeros. Counts are per frame, never unique people. The native SVM margin is not a calibrated confidence probability. Processing FPS measures detector work, not camera FPS or end-to-end throughput.

Every start returns 202 with full state; poll state for completion. One process-global native vision operation runs at a time; attempts while busy return 409 before altering the running job. Job settings are immutable snapshots. Each observation includes actual native timestamps, source, frame index, count, timing, model hash, native scores, actual bounding boxes and job ID. Synthetic geometry is always labelled `synthetic_geometry` and is not a detection accuracy evaluation.

| Method/path | Input |
| --- | --- |
| POST /api/jobs/synthetic | JSON settings; runs at most six actual generated geometry frames |
| POST /api/jobs/webcam | JSON settings plus explicit consent=true; local camera 0–2 |
| POST /api/jobs/image | Multipart exactly one `file`; query consent=true, min_score=.3, max_width=640 |
| POST /api/jobs/video | Multipart exactly one `file`; same queries plus max_frames=120, max_seconds=15, stride=3 |
| POST /api/job/pause | Pause at the next analyzed-frame boundary |
| POST /api/job/resume | Continue the paused job |
| POST /api/job/stop | Request cancellation at the next frame boundary |
| GET /api/preview?v=version | Authorized latest JPEG in RAM; 404 before a real processed frame |
| DELETE /api/session | Clear RAM and request capture cancellation |

JSON settings: min_score 0–3 (default .3), max_width 320/480/640 (default 640), max_frames 1–300 (120), max_seconds 1–30 (15), stride 1–10 (3), camera_index 0–2 (0), consent false. Extra JSON fields, NaN/infinity and unsupported controls are rejected. Native HOG weights, default threshold and width are unchanged. No duplicate inference is used to obtain boxes.

Pause holds the capture for at most 30 seconds, then stops it. Capture wall-time and frame bounds remain those enforced by the original engine; pause time counts toward the capture wall bound. `pausing` and `stopping` acknowledge requests, not completed device release. `capture_released` becomes true only after native capture finally returns successfully. A blocked device read must return before cancellation can finish; release failures are not reported as successful release. Session expiry, clearing and server shutdown request cancellation too.

## Uploads and retention

Images are decoded using the unchanged validated image loader: at most 8 MiB and 12 megapixels. Videos are at most 50 MiB; total requests are capped at 50 MiB plus 256 KiB multipart overhead even without Content-Length. Multipart is memory-only with one file and no form fields, with no parser spill to disk. Videos receive random server-owned filenames; client filenames and paths are ignored. Only an explicitly uploaded video opens the unchanged strict private_home storage guard. Only that job's owned temporary file is deleted after successful native capture release; unrelated private files are never enumerated or modified. If release cannot be confirmed, cleanup is deferred rather than deleting an open recording. Production uses the existing protected private root; tests inject an isolated temporary directory. JPEG previews are at most 2 MiB, never persisted or exported.

## History and reports

`GET /api/history?source=&start=1970-01-01&end=9999-12-31&page=1&page_size=20` returns items, total, page, page_size, pages and retained_limit=500. Page size is 1–100. Source is empty or one of synthetic_geometry, consented_photo, uploaded_video, webcam; dates are inclusive UTC dates. Only the latest 500 observations remain in RAM. Timeline is the latest 30 observations of the current job.

`GET /api/export.csv` and `/api/export.json` use the identical source/date filters and retained row source as history, in the same newest-first order. Empty matches return 409. JSON associates each exported job with its actual model hash and controls, preserving multi-job provenance. CSV uses the unchanged formula-safe report function. No images, identity information or original video is exported. `GET /api/health` does not probe physical hardware.

Tests use actual native HOG on generated geometry, blank images and generated video. Webcam lifecycle tests substitute a controlled capture; no test accesses a real camera. No physical camera verification is claimed.
