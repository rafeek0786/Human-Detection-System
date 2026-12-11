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
