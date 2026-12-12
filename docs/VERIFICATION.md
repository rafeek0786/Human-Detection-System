# Premium interface verification — 12 December 2026

The new VECTOR VISION interface uses the preserved native HOG engine through a loopback-only FastAPI adapter. Legacy verification follows below.

- Complete backend suite: **21 passed in 12.37 seconds**. One upstream Starlette/httpx deprecation warning; no failed or skipped tests. Includes actual generated-image/video decoding and native HOG, authorization/CSRF/consent boundaries, ownership, busy-worker exclusion, bounded history, exports, capture cleanup and pause timing.
- Frontend: **7 passed in 5.74 seconds**. TypeScript checks passed; production build passed in **3.60 seconds** (254.12 kB JavaScript, 80.05 kB gzip).
- Real production browser audit passed: initial unavailable metrics; actual six-frame generated-geometry inference; model hash, measured processing rates and annotated preview; monitor sizing; filtered session history; CSV/JSON events and authenticated response contents; source/consent controls; model limitations; dialog Escape and skip focus; 390×844 and 720×450 reflow; no page errors. Five genuine screenshots below. No camera or uploaded private media was accessed.
- The browser observed zero detections on generated non-human shapes. Actual model coefficient hash: `cb2198952eaa5bc7e43d950b9f2aa1966528063c7295c7262133e7fa0d3d564c`. No person-accuracy claim.
- Seven interface tests use explicit mocks; actual inference is verified separately by Python and browser checks. The controlled-clock pause test establishes exclusion of paused time, not physical performance.
- Static sRGB contrast samples (normal text threshold 4.5:1): body 15.68:1, secondary 7.3:1, orange 6.68:1, button 6.71:1. This is a sampled contrast check, not a complete accessibility certification. Desktop and narrow captures were visually inspected.
- Original engine, storage guard, native reporting and legacy application remain byte-identical to the previous release. No model retraining, thresholds or permission changes.

## Actual premium screenshots

- [Idle desktop](screenshots/premium-idle-desktop.png)
- [Actual generated-negative inference](screenshots/premium-detection-desktop.png)
- [Session history](screenshots/premium-history-desktop.png)
- [Model details](screenshots/premium-model-desktop.png)
- [Narrow screen](screenshots/premium-detection-mobile.png)

## Limitations

Physical webcam, representative positive-person accuracy, actual private video-storage processing and native operating-system Save As interaction remain unverified. Browser download events and actual CSV/JSON bytes were checked. Driver stalls and codecs remain hardware dependent. Sessions/history/previews are bounded RAM state, not durable surveillance storage. No clean-machine installation or universal FPS claim. Date filters use UTC calendar dates; displayed observation timestamps use browser-local formatting.

The initial browser harness used a link-role selector on an intentionally disabled export anchor without an href. The selector was corrected to assert the disabled control; application behavior and assertions were preserved.

---

# Executed verification

11 December2026. Windows, Python3.11.9, OpenCV4.14.0.94, independent local environment. Exact versions: `requirements-lock.txt`.

## Tests and native pipeline

- Full suite **8 passed in11.61seconds**, no warnings/skips.
- Actual bundled HOG/SVM on a blank negative; measured inference timing and unavailable score when nothing detected.
- Controlled NMS, native-score preservation and resize-coordinate mapping checks. These controlled boxes are not presented as real model detections.
- Actual MJPG writer/decoder fixture: nine generated blank frames, every-third-frame processing, three analyzed frames, source times0/.3/.6seconds and Windows file-handle release.
- Injected unavailable-camera/callback failure releases capture; input bounds/invalid image checks.
- Actual JSON rows/model hash and formula-safe CSV.
- Real Streamlit AppTest runs six synthetic frames, preserves explicit source and invalidates current results on source change. Webcam control remains disabled without consent.
- OpenCV initially attempted unavailable OpenCL initialization despite the intended CPU workflow. It is now explicitly disabled, with a further focused native regression **1 passed in1.80seconds**. No GPU requirement or model retraining.
- `pip check` and source compilation passed before the final explicit CPU correction; application/native tests passed afterward. No clean-machine installation claim.

## Actual measured synthetic-negative run

`python scripts/evaluate_demo.py --output docs/demo_evaluation.json`: six generated non-human geometry frames, actual detector outputs `[0,0,0,0,0,0]`. Wall time **0.582622seconds**, inference-only FPS **10.3624** on this run. The latter excludes display/decode overhead and is not a camera FPS or performance guarantee. Model version and coefficient hash are in the [actual report](demo_evaluation.json).

No people appear in this test, so it cannot establish positive-person precision/recall. No fabricated boxes or calibrated probabilities were substituted.

## Browser status

**Six browser check groups passed:** explicit negative-synthetic source, actual native detector/preview, session history, CSV/JSON download-event and actual response contents, narrow horizontal reflow and absence of page errors. Three actual synthetic-only screenshots were captured and visually inspected, desktop1440pxwide and narrow390×844:

- [Detection desk](screenshots/detection-desktop.png)
- [Session history](screenshots/history-desktop.png)
- [Narrow screen](screenshots/detection-mobile.png)

Initial browser failure was a selector targeting the first table in a hidden tab; it was scoped to the visible history panel without changing application logic or weakening the visibility assertion.

## Remaining limitations

- Physical webcam and representative positive-person evaluation are **unverified**. Actual HOG may miss seated/occluded/distant people or produce false positives; no accuracy claim.
- Actual uploaded-video storage needs strict private ACL verification. The guard remains unchanged; no real personal media was used. Decoder regression used only an isolated generated clip.
- Native browser Save As remains manual; browser checks verify download events and actual HTTP response bytes.
- History is at most500session frame observations, not persistent recording or unique identity tracking.
- Bounded sampling is explicitly partial. A decoder failure before its declared frame count is reported instead of claimed complete.
- Hosted CI/publication are not claimed until their actual results and remote commit/blob inventory are observed.
