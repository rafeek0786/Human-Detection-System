# Demonstration workflow

1. Start on loopback. Default synthetic geometry has no actual people.
2. Run the real detector; inspect measured frame counts/FPS and explicit source. Zero detections is not evidence of real-person recall.
3. Session history shows timestamps, per-frame counts, native score or unavailable, source and settings.
4. Export evidence JSON/CSV; actual model version/weights hash and per-observation settings are retained.
5. With consent, select an actual photograph/video or the local server webcam. Review score/width and bounded-analysis policy.
6. Observe actual preview boxes and scores. A partial video result does not cover the entire recording; no unique identity tracking is performed.
7. Stop with Ctrl+C. Uploaded source originals remain untouched; only owned private temporary copies are cleaned up after capture release.

## Custom interface controls

Run `scripts/start.py` after installation/build, then open http://127.0.0.1:8604. The native geometry test requires no private media. Images/video/webcam require explicit consent before Start. Pause/Resume/Stop reflect actual worker transitions. Expand monitor changes only presentation. Session history supports bounded pagination, source and UTC-date filters; exports include the same matching retained observations. Clear session requests cancellation and clears that browser session; it does not delete original files. Physical webcam access remains a separate local consented verification.
