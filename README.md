# Human Detection System · Vision Desk

![Original carbon and orange branding; not an application screenshot or detection](docs/banner.svg)

[![Functional checks](https://github.com/rafeek0786/Human-Detection-System/actions/workflows/tests.yml/badge.svg)](https://github.com/rafeek0786/Human-Detection-System/actions/workflows/tests.yml)
![React](https://img.shields.io/badge/React-19-F97316?logo=react&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-27272A?logo=typescript&logoColor=white)
[![MIT](https://img.shields.io/badge/License-MIT-F97316)](LICENSE)

**Local CPU pedestrian detection, frame-level counts and processing evidence.** A custom React/TypeScript industrial interface, local FastAPI adapter and preserved Python/OpenCV HOG engine. Legacy Streamlit remains available. No paid API, GPU, identity recognition or cloud video service.

> Rebuilt portfolio edition. Uses OpenCV’s actual pretrained HOG/linear SVM pedestrian detector. The synthetic geometry demo contains no people and is not claimed as human-detection accuracy. Physical webcam and positive-person validation remain separate checks.

![Actual detector interface on labelled synthetic negatives](docs/screenshots/premium-detection-desktop.png)

## Quick Start — Windows

> **Machine-specific:** These steps use Mohammed Rafeek’s existing project folder and private Python environment. Other users should follow the general installation instructions below.

1. In VS Code, choose **File → Open Folder…** and open **Desktop → projects → Human-Detection-System**.
2. Choose **Terminal → New Terminal**. Use a **PowerShell** terminal.
3. Copy this single command, paste it into the terminal, and press **Enter**:

   ```powershell
   & "$env:USERPROFILE\Documents\PortfolioRebuild-Private\envs\Human-Detection-System\Scripts\python.exe" scripts/start.py
   ```

4. Open **http://127.0.0.1:8604** in your browser.
5. To stop the application, click the same terminal and press **Ctrl+C**.

## Features

- Real-time local webcam scans, bounded by time/frame count, with capture cleanup on errors.
- Uploaded video decoding, frame sampling and explicit partial-analysis limits.
- Consented photograph detection, actual bounding boxes and native SVM scores.
- Per-frame person counts, peak occupancy and measured inference FPS.
- Source-labelled bounded session history, CSV/JSON exports and actual model/version/weight-hash metadata.
- Adaptive320/480/640pixel processing width, two OpenCV CPU threads and OpenCL disabled.
- Explicit unavailable values before processing, privacy controls and honest error handling.

## Windows setup

**Python 3.11 and Node.js 22.12+ with npm**, terminal in this source folder:

```powershell
py -3.11 scripts/install.py --dev
& "$env:USERPROFILE/Documents/PortfolioRebuild-Private/envs/Human-Detection-System/Scripts/python.exe" scripts/start.py
```

Open **http://127.0.0.1:8604**. Setup builds the custom interface; Python serves the production UI/API together on loopback with trusted proxy headers disabled. Separate environment/private uploaded-video temporary copies stay outside OneDrive/GitHub. Override the private location before setup and each run if needed: `$env:PORTFOLIO_PRIVATE_ROOT = Join-Path $env:LOCALAPPDATA 'PortfolioRebuild-Private'`. Strict private ACL validation precedes video temporary storage; unexpected grants/cloud locations fail closed. Do not bypass it. The installer uses tested dependency constraints in `requirements-lock.txt`. Stop **Ctrl+C**. No background service or LAN listener is installed.

## Grounded operation

Idle panels do not invent detections, processing rates or camera availability. Starting the generated geometry test runs the actual detector; shapes are not people, and the result is not a human-accuracy benchmark. Private images/video/webcam require explicit processing consent. The monitor shows actual annotated output, frame-level observations and native model metadata. Stop/pause status must reflect the worker/capture lifecycle, not decorative animation.

The original HOG weights, score semantics, capture limits, CPU-thread configuration and private-storage guard remain unchanged. Scores are native SVM margins, never calibrated percentages. A bounded partial clip does not establish counts for its unprocessed duration. Session history has explicit retention limits and contains observations, not identities.

Legacy UI: `python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8504`. Do not run duplicate applications against the same camera.

## Workflow and input limits

1. Start with **Synthetic geometry test** and run the real detector. Shapes are not people; zero detections is a valid actual result. It does not establish recall/precision on people.
2. Select a consented photograph, uploaded video or local webcam. Read/confirm the processing-consent checkbox.
3. Photograph: PNG/JPEG ≤8MB and12MP. Video: MP4/AVI/MOV/MKV ≤50MB and12MP, subject to installed codec support. Video temporary copies are created only inside verified private storage and removed after capture closes; originals are not modified.
4. Video processes every third frame, at most120analyzed frames and15seconds of processing. A bounded result is labelled partial; it does not summarize a longer recording. Webcam defaults to10seconds. Driver stalls remain hardware-dependent.
5. Inspect actual preview boxes, counts and native SVM margin. Lower processing width reduces work but may miss small people. No synthetic substitute is shown on camera/decoder failure.
6. Read source-labelled history and export CSV/JSON. History retains at most500recent observations in session memory. It contains no images or identities; latest preview remains in session memory only. Closing the session clears it.

The webcam is attached to the server computer, not a remote browser. Windows Camera privacy settings or another application may deny access; errors remain visible. This is a local single-user application, not a public authenticated monitoring service.

## Interpretation

SVM decision margin is **not a calibrated confidence probability**. Default minimum0.3 is a tunable native-score heuristic, not a validated operating point. Counts are detections per sampled frame, not unique tracked people or guaranteed occupancy. HOG is intended for upright pedestrians; seated, distant, occluded, crowded or unusual poses can be missed, and false positives are possible. Never use this alone for safety-critical occupancy decisions, surveillance identity, or access control.

## Verification

```powershell
python -m pytest -q
python -m pip check
python scripts/evaluate_demo.py --output docs/demo_evaluation.json
```

Use the environment's Python. Direct isolated dependency install: `python -m pip install -r requirements-dev.txt -c requirements-lock.txt`. Optional browser checks: `npm install`, `npx playwright install chromium`, `python scripts/check_browser.py`.

[Actual results and limitations](docs/VERIFICATION.md) · [Architecture](docs/ARCHITECTURE.md) · [Workflow](docs/WORKFLOW.md) · [Data card](docs/DATA_CARD.md) · [Interview preparation](docs/INTERVIEW_PREP.md) · [Notices](THIRD_PARTY_NOTICES.md)

MIT for original source. No proprietary dataset or separate model-weight file is bundled; OpenCV/dependencies retain their licenses.


## Interface development

Use the separate environment's Python, then:

```powershell
cd frontend
npm ci
npm test
npm run typecheck
npm run build
cd ..
python scripts/start.py
```

Node is required for setup/building, not for serving an already built interface. The real CI badge links actual hosted checks; local tests, browser checks and physical hardware checks are reported separately in verification. No clean private-storage bootstrap or camera pass is implied by a source commit.

```text
frontend/              custom Carbon/Orange command interface and tests
detection/api.py       loopback sessions, bounded jobs, previews and reports
detection/engine.py    preserved CPU HOG/SVM, annotation and capture
detection/storage.py   unchanged private-folder/ACL guard
detection/reporting.py preserved actual observation exports
app.py                 retained legacy Streamlit interface
scripts/               setup, loopback startup and verification
tests/                 native/legacy/API regressions with isolated fixtures
docs/                  source/score interpretation, actual evidence and workflow
```
