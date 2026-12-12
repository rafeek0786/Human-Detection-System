import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  ArrowDownToLine,
  ArrowUpRight,
  Camera,
  Check,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  Cpu,
  Crosshair,
  Expand,
  FileImage,
  Film,
  FlaskConical,
  History as HistoryIcon,
  Layers3,
  LoaderCircle,
  LockKeyhole,
  Monitor,
  Pause,
  Play,
  Radio,
  RefreshCw,
  ScanLine,
  ShieldCheck,
  Square,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { number, request, sourceLabel } from "./api";
import type { History, Settings, Source, State } from "./api";

const initialSettings: Settings = {
  min_score: 0.3,
  max_width: 640,
  max_frames: 120,
  max_seconds: 15,
  stride: 3,
  camera_index: 0,
};
const sourceOptions: { value: Source; title: string; Icon: typeof Monitor }[] =
  [
    { value: "synthetic_geometry", title: "Test geometry", Icon: FlaskConical },
    { value: "consented_photo", title: "Image", Icon: FileImage },
    { value: "uploaded_video", title: "Video", Icon: Film },
    { value: "webcam", title: "Webcam", Icon: Camera },
  ];
const emptyHistory: History = {
  items: [],
  total: 0,
  page: 1,
  page_size: 20,
  pages: 0,
  retained_limit: 500,
};
const activeStates = ["queued", "running", "pausing", "paused", "stopping"];
export default function App() {
  const [state, setState] = useState<State | null>(null);
  const [connected, setConnected] = useState(false);
  const [source, setSource] = useState<Source>("synthetic_geometry");
  const [settings, setSettings] = useState(initialSettings);
  const [consent, setConsent] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<"activity" | "history" | "method">("activity");
  const [history, setHistory] = useState<History>(emptyHistory);
  const [filter, setFilter] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [page, setPage] = useState(1);
  const [clearOpen, setClearOpen] = useState(false);
  const [previewError, setPreviewError] = useState(false);
  const [previewExpanded, setPreviewExpanded] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const clearTrigger = useRef<HTMLButtonElement>(null);
  const main = useRef<HTMLElement>(null);
  const mounted = useRef(true);
  const syncInFlight = useRef(false);
  const status = state?.job.status || "idle";
  const active = activeStates.includes(status);
  const summary = state?.summary;
  const rows = state?.timeline || [];
  const query = new URLSearchParams({
    ...(filter ? { source: filter } : {}),
    ...(startDate ? { start: startDate } : {}),
    ...(endDate ? { end: endDate } : {}),
  }).toString();

  const sync = useCallback(async () => {
    if (syncInFlight.current) return;
    syncInFlight.current = true;
    try {
      const next = await request<State>("/api/state");
      if (mounted.current) {
        setState(next);
        setConnected(true);
      }
    } catch {
      if (mounted.current) setConnected(false);
    } finally {
      syncInFlight.current = false;
    }
  }, []);
  useEffect(() => {
    mounted.current = true;
    void sync();
    const timer = setInterval(
      () => {
        if (!document.hidden) void sync();
      },
      active ? 850 : 5000,
    );
    return () => {
      mounted.current = false;
      clearInterval(timer);
    };
  }, [sync, active]);
  useEffect(() => {
    setPreviewError(false);
  }, [state?.preview_version]);
  useEffect(() => {
    if (!connected || tab !== "history") return;
    let cancelled = false;
    request<History>(
      "/api/history?" + query + "&page=" + page + "&page_size=20",
    )
      .then((result) => {
        if (!cancelled) setHistory(result);
      })
      .catch((reason) => {
        if (!cancelled) setError(reason.message);
      });
    return () => {
      cancelled = true;
    };
  }, [connected, tab, query, page, state?.summary.analyzed_frames]);
  useEffect(() => {
    if (clearOpen && dialog.current && !dialog.current.open)
      dialog.current.showModal();
    else if (!clearOpen && dialog.current?.open) dialog.current.close();
  }, [clearOpen]);

  async function perform(action: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await action();
      await sync();
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Request failed. Please retry.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function launch() {
    await perform(async () => {
      if (source === "synthetic_geometry" || source === "webcam") {
        await request(
          "/api/jobs/" + (source === "webcam" ? "webcam" : "synthetic"),
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              ...settings,
              ...(source === "webcam" ? { max_seconds: 10, stride: 1 } : {}),
              consent,
            }),
          },
        );
      } else {
        if (!file || !consent)
          throw new Error("Choose a file and confirm processing consent.");
        const maximum = source === "consented_photo" ? 8 : 50;
        if (file.size > maximum * 1024 * 1024)
          throw new Error(
            "This source accepts files up to " + maximum + " MB.",
          );
        const form = new FormData();
        form.append("file", file);
        const options = new URLSearchParams({
          consent: "true",
          ...Object.fromEntries(
            Object.entries(settings).map(([key, value]) => [
              key,
              String(value),
            ]),
          ),
        });
        await request(
          "/api/jobs/" +
            (source === "consented_photo" ? "image" : "video") +
            "?" +
            options,
          { method: "POST", body: form },
        );
      }
    });
  }
  function closeClear() {
    setClearOpen(false);
    clearTrigger.current?.focus();
  }
  const launchDisabled =
    !connected ||
    busy ||
    active ||
    (source !== "synthetic_geometry" && !consent) ||
    ((source === "consented_photo" || source === "uploaded_video") && !file);
  const chartRows = rows.slice(-32);
  const maxCount = Math.max(1, ...chartRows.map((row) => row.people_in_frame));
  const chartPath = chartRows
    .map(
      (row, index) =>
        (index === 0 ? "M" : "L") +
        (20 + (index * 640) / Math.max(1, chartRows.length - 1)) +
        "," +
        (90 - (row.people_in_frame * 68) / maxCount),
    )
    .join(" ");
  return (
    <div className="application">
      <a
        className="skip-link"
        href="#main"
        onClick={() => main.current?.focus()}
      >
        Skip to main content
      </a>
      <header className="topbar">
        <a
          href="#main"
          className="wordmark"
          aria-label="Vector Vision home"
          onClick={() => main.current?.focus()}
        >
          <span className="logo">
            <img
              src="/brand.svg"
              width="34"
              height="34"
              alt=""
              aria-hidden="true"
            />
          </span>
          <span>
            VECTOR<span className="wordmark-light">VISION</span>
            <small>LOCAL VISION COMMAND CENTER</small>
          </span>
        </a>
        <div className="top-right">
          <span className="local-badge">
            <LockKeyhole size={14} /> LOCAL PROCESSING
          </span>
          <span className={"connection " + (connected ? "connected" : "")}>
            <i />
            {connected ? "Service connected" : "Connecting to local service"}
          </span>
          <span className="edition">
            HOG / SVM <span>01</span>
          </span>
        </div>
      </header>
      <div className="shell">
        <aside className="ops-rail" aria-label="Workspace sections">
          <span className="rail-index">V / 04</span>
          <a
            href="#main"
            className="rail-button selected"
            aria-label="Detection monitor"
            title="Detection monitor"
            onClick={() => main.current?.focus()}
          >
            <Monitor />
          </a>
          <button
            className="rail-button"
            aria-label="Open session history"
            title="Session history"
            onClick={() => {
              setTab("history");
              document
                .getElementById("evidence")
                ?.scrollIntoView({ block: "start" });
            }}
          >
            <HistoryIcon />
          </button>
          <button
            className="rail-button"
            aria-label="Open detector methods"
            title="Detector methods"
            onClick={() => {
              setTab("method");
              document
                .getElementById("evidence")
                ?.scrollIntoView({ block: "start" });
            }}
          >
            <Layers3 />
          </button>
          <span className="rail-bottom">
            <Cpu size={19} />
            <span>CPU</span>
          </span>
        </aside>
        <main id="main" tabIndex={-1} ref={main}>
          <section className="page-heading">
            <div>
              <p className="eyebrow">
                <span /> PEDESTRIAN DETECTION / OPERATIONS
              </p>
              <h1>
                Every frame. <span>Accounted for.</span>
              </h1>
              <p>Local inference. Visible evidence. No identity tracking.</p>
            </div>
            <div className="model-note">
              <Cpu size={18} />
              <div>
                OpenCV HOG + linear SVM
                <small>CPU optimized · 2 inference threads</small>
              </div>
              <ArrowUpRight size={18} />
            </div>
          </section>
          {!connected && (
            <div className="service-notice" role="status">
              <Radio size={18} />
              <span>
                Waiting for the local vision service. No camera or detector is
                active in this interface.
              </span>
              <button
                onClick={() => void sync()}
                aria-label="Reconnect local service"
              >
                <RefreshCw size={16} />
                Retry
              </button>
            </div>
          )}
          {error && (
            <div className="error-banner" role="alert">
              <CircleHelp size={20} />
              <span>{error}</span>
              <button aria-label="Dismiss error" onClick={() => setError("")}>
                <X size={18} />
              </button>
            </div>
          )}
          {state?.job.status === "failed" && (
            <div className="error-banner" role="alert">
              Analysis stopped:{" "}
              {state.job.detail ||
                "The source could not be processed. No synthetic replacement is shown."}
            </div>
          )}
          <div className="workspace">
            <section className="monitor-column" aria-label="Detection monitor">
              <div className="metrics">
                <Metric
                  label="LATEST FRAME COUNT"
                  value={number(summary?.latest_count)}
                  unit="detections / frame"
                  Icon={Crosshair}
                  accent
                />
                <Metric
                  label="ANALYZED FRAMES"
                  value={summary ? number(summary.analyzed_frames) : "—"}
                  unit="sampled observations"
                  Icon={Layers3}
                />
                <Metric
                  label="INFERENCE SPEED"
                  value={number(summary?.processing_fps, 1)}
                  unit="measured FPS"
                  Icon={Activity}
                />
                <Metric
                  label="PROCESSING LATENCY"
                  value={number(summary?.latency_ms, 1)}
                  unit="milliseconds / frame"
                  Icon={Cpu}
                />
              </div>
              <div className={"monitor " + (previewExpanded ? "expanded" : "")}>
                <div className="monitor-top">
                  <span>
                    <i
                      className={
                        status === "running" ? "live-dot running" : "live-dot"
                      }
                    />
                    {state?.job.source
                      ? sourceLabel[state.job.source]
                      : "SOURCE OFFLINE"}
                  </span>
                  <span className={"status-pill " + status}>
                    {status.toUpperCase()}
                  </span>
                </div>
                <div className="viewport">
                  {state && state.summary.analyzed_frames>0 && state.preview_version > 0 && !previewError ? (
                    <img
                      className="preview"
                      src={"/api/preview?v=" + state.preview_version}
                      alt={
                        "Actual annotated detector output from " +
                        (state.job.source
                          ? sourceLabel[state.job.source]
                          : "last source")
                      }
                      onError={() => setPreviewError(true)}
                    />
                  ) : (
                    <div className="empty-monitor">
                      <div className="target-mark">
                        <ScanLine size={48} strokeWidth={1.15} />
                      </div>
                      <p>
                        {previewError
                          ? "Preview unavailable"
                          : "Awaiting a source"}
                      </p>
                      <span>
                        {previewError
                          ? "Frame metrics remain available. Retry the source to refresh its preview."
                          : "Select an input and start a local detection session."}
                      </span>
                      <small>NO CAMERA ACCESS · NO SIMULATED FEED</small>
                    </div>
                  )}
                  <span className="corner top-left" />
                  <span className="corner top-right" />
                  <span className="corner bottom-left" />
                  <span className="corner bottom-right" />
                  {state?.job.source === "synthetic_geometry" &&
                    state.preview_version > 0 && (
                      <span className="synthetic-tag">
                        SYNTHETIC NEGATIVE · NO ACTUAL PEOPLE
                      </span>
                    )}
                </div>
                <div className="monitor-bottom">
                  <span>
                    <ShieldCheck size={15} />
                    {active
                      ? "Session in memory only"
                      : "Local preview · memory only"}
                  </span>
                  <span>
                    {state?.job.capture_released === true
                      ? "Capture released"
                      : state?.job.capture_released === false
                        ? "Capture release not yet confirmed"
                        : "Capture not started"}
                  </span>
                  <button
                    onClick={() => setPreviewExpanded(!previewExpanded)}
                    aria-label={
                      previewExpanded
                        ? "Reduce monitor size"
                        : "Expand monitor size"
                    }
                    aria-pressed={previewExpanded}
                    title="Toggle monitor size"
                  >
                    <Expand size={17} />
                  </button>
                </div>
              </div>
              {state?.summary.bounded_scan && (
                <p className="partial-notice">
                  <CircleHelp size={15} />
                  Bounded / partial scan. These observations do not represent
                  every frame or an entire longer recording.
                </p>
              )}
              {state?.summary.complete_video && (
                <p className="completion-notice">
                  <Check size={15} />
                  Video decoder reached the end of the source. Counts describe
                  sampled frames.
                </p>
              )}
              {state?.job.detail && status !== "failed" && (
                <p className="job-detail" role="status">
                  {state.job.detail}
                </p>
              )}
              <div className="readout-strip">
                <div>
                  <span>PEAK FRAME COUNT</span>
                  <strong>
                    {number(summary?.peak_count)}
                    <small>detections</small>
                  </strong>
                </div>
                <div>
                  <span>MAX NATIVE SVM MARGIN</span>
                  <strong>
                    {number(summary?.maximum_svm_score, 3)}
                    <small>not a probability</small>
                  </strong>
                </div>
                <p>
                  <CircleHelp size={17} />
                  Counts are detections per sampled frame, never unique people.
                  A missing score means no accepted detection.
                </p>
              </div>
            </section>
            <aside className="console" aria-label="Detection controls">
              <div className="panel-heading">
                <div>
                  <span className="eyebrow">SESSION SETUP</span>
                  <h2>Control console</h2>
                </div>
                <span className="panel-number">01</span>
              </div>
              <fieldset disabled={active || busy}>
                <legend>Input source</legend>
                <div className="source-grid">
                  {sourceOptions.map(({ value, title, Icon }) => (
                    <button
                      type="button"
                      key={value}
                      className={
                        "source-button " + (source === value ? "chosen" : "")
                      }
                      aria-pressed={source === value}
                      onClick={() => {
                        setSource(value);
                        setConsent(false);
                        setFile(null);
                      }}
                    >
                      <Icon size={20} />
                      <span>{title}</span>
                      {source === value && <Check size={13} />}
                    </button>
                  ))}
                </div>
                {source === "synthetic_geometry" ? (
                  <div className="source-note">
                    <FlaskConical size={18} />
                    <p>
                      Six generated geometry frames. Runs the real HOG detector
                      on shapes with no actual people.{" "}
                      <strong>Not an accuracy evaluation.</strong>
                    </p>
                  </div>
                ) : source === "webcam" ? (
                  <>
                    <p className="source-note">
                      Camera on this server computer. Bounded to 10 seconds,
                      subject to driver availability.
                    </p>
                    <label className="field-label">
                      Camera index
                      <select
                        value={settings.camera_index}
                        onChange={(event) =>
                          setSettings({
                            ...settings,
                            camera_index: +event.target.value,
                          })
                        }
                      >
                        <option value={0}>0 · Default camera</option>
                        <option value={1}>1 · Secondary camera</option>
                        <option value={2}>2 · Additional camera</option>
                      </select>
                    </label>
                  </>
                ) : (
                  <label className="upload-zone">
                    <Upload size={22} />
                    <strong>
                      {file
                        ? file.name
                        : "Choose " +
                          (source === "consented_photo"
                            ? "an image"
                            : "a video")}
                    </strong>
                    <span>
                      {source === "consented_photo"
                        ? "PNG / JPEG · up to 8 MB · 12 MP"
                        : "MP4 / AVI / MOV / MKV · up to 50 MB"}
                    </span>
                    <input
                      key={source}
                      type="file"
                      aria-label={
                        source === "consented_photo"
                          ? "Choose image file"
                          : "Choose video file"
                      }
                      accept={
                        source === "consented_photo"
                          ? ".png,.jpg,.jpeg"
                          : ".mp4,.avi,.mov,.mkv"
                      }
                      onChange={(event) =>
                        setFile(event.target.files?.[0] || null)
                      }
                    />
                  </label>
                )}
                <div className="setting-heading">
                  <label htmlFor="score">Native SVM threshold</label>
                  <output htmlFor="score">
                    {settings.min_score.toFixed(1)}
                  </output>
                </div>
                <input
                  id="score"
                  type="range"
                  min="0"
                  max="3"
                  step=".1"
                  value={settings.min_score}
                  onChange={(event) =>
                    setSettings({ ...settings, min_score: +event.target.value })
                  }
                />
                <div className="range-labels">
                  <span>0.0 · more candidates</span>
                  <span>3.0 · stricter</span>
                </div>
                <label className="field-label" htmlFor="width">
                  Processing width <span>pixels</span>
                </label>
                <div
                  className="width-options"
                  role="group"
                  aria-label="Processing width in pixels"
                >
                  {[320, 480, 640].map((width) => (
                    <button
                      id={width === settings.max_width ? "width" : undefined}
                      key={width}
                      aria-pressed={settings.max_width === width}
                      className={settings.max_width === width ? "chosen" : ""}
                      onClick={() =>
                        setSettings({ ...settings, max_width: width })
                      }
                    >
                      {width}
                    </button>
                  ))}
                </div>
                <p className="hint">
                  Lower width reduces CPU work; small people may be missed.
                  Threshold changes apply to the next run.
                </p>
                {source === "uploaded_video" && (
                  <p className="bounded-note">
                    Every 3rd frame · up to 120 analyzed frames / 15 processing
                    seconds. Partial results are labelled.
                  </p>
                )}
                {source !== "synthetic_geometry" && (
                  <label className="consent">
                    <input
                      type="checkbox"
                      checked={consent}
                      onChange={(event) => setConsent(event.target.checked)}
                    />
                    <span>
                      {source === "webcam"
                        ? "Everyone visible has consented to this local scan. I will not use it for identity decisions."
                        : "I have consent or another appropriate lawful basis to process this file locally."}
                    </span>
                  </label>
                )}
              </fieldset>
              <div className="transport">
                <button
                  className="primary-button"
                  onClick={() => void launch()}
                  disabled={launchDisabled}
                >
                  {busy ? (
                    <LoaderCircle size={18} className="spinning" />
                  ) : (
                    <Play size={18} fill="currentColor" />
                  )}{" "}
                  {source === "synthetic_geometry"
                    ? "Run native geometry test"
                    : "Start detection"}
                  <ArrowUpRight size={17} />
                </button>
                <div className="transport-secondary">
                  <button
                    onClick={() =>
                      void perform(() =>
                        request(
                          "/api/job/" +
                            (status === "paused" ? "resume" : "pause"),
                          { method: "POST" },
                        ),
                      )
                    }
                    disabled={
                      !connected ||
                      busy ||
                      !["running", "paused"].includes(status)
                    }
                  >
                    {status === "paused" ? (
                      <Play size={16} />
                    ) : (
                      <Pause size={16} />
                    )}
                    {status === "paused" ? "Resume" : "Pause"}
                  </button>
                  <button
                    onClick={() =>
                      void perform(() =>
                        request("/api/job/stop", { method: "POST" }),
                      )
                    }
                    disabled={
                      !connected || busy || !active || status === "stopping"
                    }
                  >
                    <Square size={14} />
                    Stop
                  </button>
                </div>
              </div>
              <div className="privacy">
                <LockKeyhole size={16} />
                <p>
                  Local by design.
                  <span>
                    No cloud video API. Private uploads stay outside the source
                    folder. Preview and history remain in session memory.
                  </span>
                </p>
              </div>
            </aside>
          </div>
          <section className="evidence-panel" id="evidence">
            <div className="evidence-header">
              <div
                className="tabs"
                role="tablist"
                aria-label="Session evidence"
              >
                {(
                  [
                    {
                      id: "activity",
                      label: "Detection activity",
                      Icon: Activity,
                    },
                    {
                      id: "history",
                      label: "Session history",
                      Icon: HistoryIcon,
                    },
                    { id: "method", label: "Model & limits", Icon: Layers3 },
                  ] as const
                ).map((item) => (
                  <button
                    key={item.id}
                    id={"tab-" + item.id}
                    role="tab"
                    aria-selected={tab === item.id}
                    aria-controls="evidence-content"
                    onClick={() => setTab(item.id)}
                    onKeyDown={(event) => {
                      if (
                        event.key === "ArrowRight" ||
                        event.key === "ArrowLeft"
                      ) {
                        event.preventDefault();
                        const ids = ["activity", "history", "method"] as const;
                        const next =
                          ids[
                            (ids.indexOf(tab) +
                              (event.key === "ArrowRight" ? 1 : 2)) %
                              3
                          ];
                        setTab(next);
                        document.getElementById("tab-" + next)?.focus();
                      }
                    }}
                  >
                    <item.Icon size={17} />
                    {item.label}
                  </button>
                ))}
              </div>
              <span className="retention">
                RAM ONLY / LAST 500 OBSERVATIONS
              </span>
            </div>
            <div
              id="evidence-content"
              role="tabpanel"
              aria-labelledby={"tab-" + tab}
            >
              {tab === "activity" && (
                <div className="activity-layout">
                  <div className="activity-chart">
                    <div className="chart-title">
                      <h2>Frame-level detection count</h2>
                      <span>
                        {chartRows.length
                          ? chartRows.length + " recent observations"
                          : "No observations yet"}
                      </span>
                    </div>
                    {chartRows.length ? (
                      <>
                        <svg
                          viewBox="0 0 680 112"
                          role="img"
                          aria-label={
                            "Actual detections per frame, latest " +
                            chartRows.length +
                            " observations. Peak " +
                            Math.max(
                              0,
                              ...chartRows.map((row) => row.people_in_frame),
                            )
                          }
                        >
                          <line
                            x1="20"
                            y1="22"
                            x2="660"
                            y2="22"
                            className="grid-line"
                          />
                          <line
                            x1="20"
                            y1="56"
                            x2="660"
                            y2="56"
                            className="grid-line"
                          />
                          <line
                            x1="20"
                            y1="90"
                            x2="660"
                            y2="90"
                            className="grid-line"
                          />
                          <path d={chartPath} className="activity-line" />
                          {chartRows.map((row, index) => (
                            <circle
                              key={index}
                              cx={
                                20 +
                                (index * 640) /
                                  Math.max(1, chartRows.length - 1)
                              }
                              cy={90 - (row.people_in_frame * 68) / maxCount}
                              r="3"
                            >
                              <title>
                                {sourceLabel[row.source]} · frame{" "}
                                {row.frame_index}: {row.people_in_frame}{" "}
                                detections
                              </title>
                            </circle>
                          ))}
                        </svg>
                        <div className="chart-axis">
                          <span>Frame {chartRows[0].frame_index}</span>
                          <span>
                            Actual detector observations · no unique tracking
                          </span>
                          <span>
                            Frame {chartRows[chartRows.length - 1].frame_index}
                          </span>
                        </div>
                      </>
                    ) : (
                      <div className="empty-chart">
                        <Activity size={24} />
                        <p>Your next observation starts here.</p>
                        <span>
                          Activity appears only after actual model inference.
                        </span>
                      </div>
                    )}
                  </div>
                  <div className="latest-observation">
                    <span className="eyebrow">LATEST OBSERVATION</span>
                    {rows.length ? (
                      <>
                        <strong>
                          {sourceLabel[rows[rows.length - 1].source]}
                        </strong>
                        <p>
                          Frame {rows[rows.length - 1].frame_index} ·{" "}
                          {rows[rows.length - 1].people_in_frame} detections
                        </p>
                        <time>
                          {new Date(
                            rows[rows.length - 1].observed_at_utc,
                          ).toLocaleString()}
                        </time>
                        <span className="evidence-tag">MEASURED / LOCAL</span>
                      </>
                    ) : (
                      <>
                        <strong>Nothing recorded</strong>
                        <p>Select a source to collect processing evidence.</p>
                        <span className="evidence-tag">AWAITING INFERENCE</span>
                      </>
                    )}
                  </div>
                </div>
              )}
              {tab === "history" && (
                <div className="history-content">
                  <div className="history-tools">
                    <label>
                      Source
                      <select
                        value={filter}
                        onChange={(event) => {
                          setFilter(event.target.value);
                          setPage(1);
                        }}
                      >
                        <option value="">All sources</option>
                        {Object.entries(sourceLabel).map(([value, label]) => (
                          <option key={value} value={value}>
                            {label}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      From date
                      <input
                        type="date"
                        value={startDate}
                        onChange={(event) => {
                          setStartDate(event.target.value);
                          setPage(1);
                        }}
                      />
                    </label>
                    <label>
                      Through date
                      <input
                        type="date"
                        min={startDate || undefined}
                        value={endDate}
                        onChange={(event) => {
                          setEndDate(event.target.value);
                          setPage(1);
                        }}
                      />
                    </label>
                    <div className="export-links">
                      {["csv", "json"].map((format) => (
                        <a
                          key={format}
                          aria-disabled={!history.total || !connected}
                          className={
                            !history.total || !connected ? "disabled" : ""
                          }
                          href={
                            history.total && connected
                              ? "/api/export." + format + "?" + query
                              : undefined
                          }
                          download
                        >
                          <ArrowDownToLine size={16} />
                          {format.toUpperCase()}
                        </a>
                      ))}
                    </div>
                  </div>
                  <p className="hint">
                    Exports use the selected source and date filters. They
                    contain observations and model evidence, never images or
                    identities.
                  </p>
                  <div className="table-scroll">
                    <table>
                      <caption className="sr-only">
                        Actual session frame observations
                      </caption>
                      <thead>
                        <tr>
                          <th>Observed at (local)</th>
                          <th>Source</th>
                          <th>Frame</th>
                          <th>Count / frame</th>
                          <th>FPS</th>
                          <th>Latency (ms)</th>
                          <th>SVM margin</th>
                        </tr>
                      </thead>
                      <tbody>
                        {history.items.map((row, index) => (
                          <tr key={row.observed_at_utc + index}>
                            <td>
                              {new Date(row.observed_at_utc).toLocaleString()}
                            </td>
                            <td>{sourceLabel[row.source]}</td>
                            <td>{row.frame_index}</td>
                            <td>{row.people_in_frame}</td>
                            <td>{number(row.processing_fps, 1)}</td>
                            <td>{number(row.processing_seconds * 1000, 1)}</td>
                            <td>{number(row.maximum_svm_score, 3)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    {!history.items.length && (
                      <p className="empty-table">
                        No observations match these filters. Run detection to
                        begin a session.
                      </p>
                    )}
                  </div>
                  <div className="history-footer">
                    <span>
                      {history.total} matching observations · retains at most{" "}
                      {history.retained_limit}
                    </span>
                    <div className="pagination">
                      <button
                        aria-label="Previous history page"
                        disabled={page <= 1}
                        onClick={() => setPage(page - 1)}
                      >
                        <ChevronLeft size={17} />
                      </button>
                      <span>
                        {page} / {Math.max(1, history.pages)}
                      </span>
                      <button
                        aria-label="Next history page"
                        disabled={page >= history.pages}
                        onClick={() => setPage(page + 1)}
                      >
                        <ChevronRight size={17} />
                      </button>
                    </div>
                    <button
                      className="clear-button"
                      ref={clearTrigger}
                      onClick={() => setClearOpen(true)}
                      disabled={!connected || busy}
                    >
                      <Trash2 size={16} />
                      Clear session
                    </button>
                  </div>
                </div>
              )}
              {tab === "method" && (
                <div className="method-grid">
                  <div>
                    <span className="eyebrow">NATIVE MODEL</span>
                    <h2>Classical vision. Clear limits.</h2>
                    <p>
                      OpenCV’s bundled pretrained HOG / linear SVM detects
                      upright pedestrians on the CPU. No identity recognition or
                      unique-person tracking is performed.
                    </p>
                    <p>
                      Native SVM decision margins are not calibrated confidence
                      percentages. A 0.3 threshold is a tunable heuristic, not a
                      validated operating point.
                    </p>
                  </div>
                  <div>
                    <h3>Read the scene with care</h3>
                    <p>
                      Seated, small, occluded and unusual poses can be missed.
                      False positives are possible. Lower processing widths can
                      miss distant people. Do not use this alone for
                      safety-critical occupancy or access decisions.
                    </p>
                    <p>
                      Geometry tests contain no actual people and establish no
                      detection accuracy. Webcam access depends on local
                      hardware and privacy permissions.
                    </p>
                  </div>
                  <div>
                    <h3>Runtime evidence</h3>
                    {state?.model ? (
                      <dl>
                        {Object.entries(state.model).map(([key, value]) => (
                          <div key={key}>
                            <dt>{key.replaceAll("_", " ")}</dt>
                            <dd>{String(value)}</dd>
                          </div>
                        ))}
                      </dl>
                    ) : (
                      <p>
                        Model metadata becomes available when the native
                        detector initializes. No model result has been inferred.
                      </p>
                    )}
                    <p>
                      Bounded video analysis samples every third frame. Longer
                      recordings may be only partially analyzed.
                    </p>
                  </div>
                </div>
              )}
            </div>
          </section>
          <footer>
            <span>
              <ScanLine size={15} />
              VECTOR VISION <b>/</b> Human Detection System
            </span>
            <span>
              Actual processing. Honest limitations.
              <span className="footer-chip">LOCAL / CPU</span>
            </span>
          </footer>
        </main>
      </div>
      <dialog
        ref={dialog}
        onCancel={() => {
          setClearOpen(false);
          clearTrigger.current?.focus();
        }}
        onClose={() => {
          setClearOpen(false);
          clearTrigger.current?.focus();
        }}
        aria-labelledby="clear-title"
      >
        <div className="dialog-body">
          <Trash2 size={27} />
          <h2 id="clear-title">Clear this session?</h2>
          <p>
            This stops any active job and clears in-memory previews and
            observation history. Download a report first if you want to keep
            these results.
          </p>
          {error && (
            <p className="dialog-error" role="alert">
              {error}
            </p>
          )}
          <div>
            <button onClick={closeClear}>Keep session</button>
            <button
              className="primary-button"
              onClick={() =>
                void perform(async () => {
                  await request("/api/session", { method: "DELETE" });
                  setHistory(emptyHistory);
                  closeClear();
                })
              }
              disabled={busy}
            >
              {busy ? "Clearing…" : "Clear session"}
            </button>
          </div>
        </div>
      </dialog>
    </div>
  );
}
function Metric({
  label,
  value,
  unit,
  Icon,
  accent = false,
}: {
  label: string;
  value: string;
  unit: string;
  Icon: typeof Activity;
  accent?: boolean;
}) {
  return (
    <div className={"metric " + (accent ? "accent-metric" : "")}>
      <div>
        <span>{label}</span>
        <Icon size={16} />
      </div>
      <strong>{value}</strong>
      <small>{unit}</small>
    </div>
  );
}
