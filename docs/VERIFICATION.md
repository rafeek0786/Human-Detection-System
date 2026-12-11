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
