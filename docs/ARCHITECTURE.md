# Architecture

```mermaid
flowchart LR
  Source[Consented photo / private video / local camera] --> Bounds[Validate limits and consent]
  Bounds --> Resize[CPU resize and frame sampling]
  Resize --> HOG[OpenCV pretrained HOG + linear SVM]
  HOG --> NMS[Native score filter + IoU suppression]
  NMS --> Output[Annotated preview + per-frame count]
  Output --> Session[Bounded source-labelled session history]
  Session --> Export[CSV / JSON metadata and observations]
  Demo[Explicit synthetic non-human geometry] --> Resize
```

`detection/engine.py`: actual model loading, hash, native inference, scaling/NMS, image limits, bounded capture/release. `storage.py`: strict private-video temporary location. `reporting.py`: source/score/FPS exports. `app.py`: consent, UI, session state and input invalidation. No identity matching, external inference, shell commands or remote execution.

## Premium local adapter

React/TypeScript provides the production interface; FastAPI serves the compiled assets and source-labelled JSON on 127.0.0.1:8604. Cookie-bound RAM sessions, CSRF checks and exact loopback Host/Origin validation precede processing. One process-wide worker executes the unchanged native pipeline off the HTTP event loop. Pause waits occur at frame boundaries outside measured inference time. Busy requests cannot replace active jobs.

Preview JPEGs and at most 500 observations remain session-local in RAM. Source/date-filtered history and exports share the same retained records. Consented video uses only owned private temporary copies, removed after confirmed capture release. Unknown capture-release failures are not reported as successful cleanup. Health checks never probe the camera. There is no remote command, cloud inference or identity tracking.

See [API contract](API.md) and [executed verification](VERIFICATION.md).
