import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { request, number } from "./api";
import type { State } from "./api";
vi.mock("./api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api")>()),
  request: vi.fn(),
}));
const api = vi.mocked(request);
const fixture = (): State => ({
  csrf_token: "test",
  job: {
    id: null,
    status: "idle",
    source: null,
    frames: 0,
    settings: {
      min_score: 0.3,
      max_width: 640,
      max_frames: 120,
      max_seconds: 15,
      stride: 3,
      camera_index: 0,
    },
    capture_released: null,
  },
  summary: {
    analyzed_frames: 0,
    latest_count: null,
    peak_count: null,
    processing_fps: null,
    latency_ms: null,
    maximum_svm_score: null,
  },
  model: null,
  preview_version: 0,
  timeline: [],
});
let current: State;
beforeEach(() => {
  current = fixture();
  api.mockReset();
  api.mockImplementation(async (path) => {
    if (path.startsWith("/api/history"))
      return {
        items: [],
        total: 0,
        page: 1,
        page_size: 20,
        pages: 0,
        retained_limit: 500,
      } as never;
    return current as never;
  });
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", {
    configurable: true,
    value: function () {
      this.setAttribute("open", "");
    },
  });
  Object.defineProperty(HTMLDialogElement.prototype, "close", {
    configurable: true,
    value: function () {
      this.removeAttribute("open");
    },
  });
});
afterEach(cleanup);
async function ready() {
  render(<App />);
  await screen.findByText("Service connected");
}
describe("grounded local vision controls", () => {
  it("keeps unmeasured readings unavailable and never invents a feed", async () => {
    await ready();
    expect(screen.getByText("Awaiting a source")).toBeInTheDocument();
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(5);
    expect(screen.getByText("Nothing recorded")).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Pause" }),
    ).toBeDisabled();
    expect(
      screen.getByRole("button", { name: "Stop" }),
    ).toBeDisabled();
    expect(number(null)).toBe("—");
    expect(number(0)).toBe("0");
  });
  it("runs actual native synthetic endpoint with explicit score and pixel width", async () => {
    await ready();
    expect(
      screen.getByText(/Six generated geometry frames/),
    ).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Native SVM threshold"), {
      target: { value: "1.2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "320" }));
    fireEvent.click(
      screen.getByRole("button", { name: "Run native geometry test" }),
    );
    await waitFor(() =>
      expect(api).toHaveBeenCalledWith(
        "/api/jobs/synthetic",
        expect.objectContaining({ method: "POST" }),
      ),
    );
    const call = api.mock.calls.find(
      ([path]) => path === "/api/jobs/synthetic",
    );
    expect(JSON.parse(call![1]!.body as string)).toMatchObject({
      min_score: 1.2,
      max_width: 320,
    });
    expect(screen.getByText(/Not an accuracy evaluation/)).toBeInTheDocument();
  });
  it("requires both a consented image and file before native image processing", async () => {
    await ready();
    fireEvent.click(screen.getByRole("button", { name: "Image" }));
    const start = screen.getByRole("button", { name: "Start detection" });
    expect(start).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Choose image file"), {
      target: {
        files: [
          new File(["not-real-hardware"], "sample.png", { type: "image/png" }),
        ],
      },
    });
    expect(start).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox"));
    expect(start).toBeEnabled();
    fireEvent.click(start);
    await waitFor(() =>
      expect(
        api.mock.calls.some(([path]) =>
          path.startsWith("/api/jobs/image?consent=true"),
        ),
      ).toBe(true),
    );
    const call = api.mock.calls.find(([path]) =>
      path.startsWith("/api/jobs/image"),
    );
    expect(call![1]!.body).toBeInstanceOf(FormData);
  });
  it("shows zero detections with an unavailable margin, not fabricated confidence", async () => {
    current.job = {
      ...current.job,
      id: "real-negative",
      status: "completed",
      source: "synthetic_geometry",
      frames: 6,
      capture_released: true,
    };
    current.summary = {
      analyzed_frames: 6,
      latest_count: 0,
      peak_count: 0,
      processing_fps: 14.2,
      latency_ms: 70.4,
      maximum_svm_score: null,
    };
    current.timeline = [
      {
        observed_at_utc: "2026-12-12T00:00:00Z",
        source: "synthetic_geometry",
        frame_index: 0,
        source_time_seconds: null,
        people_in_frame: 0,
        processing_seconds: 0.07,
        processing_fps: 14.2,
        maximum_svm_score: null,
        score_threshold: 0.3,
        max_width: 640,
      },
    ];
    await ready();
    expect(screen.getByText("14.2")).toBeInTheDocument();
    expect(screen.getByText("70.4")).toBeInTheDocument();
    expect(screen.getAllByText("0").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText("not a probability")).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /Actual detections per frame.*Peak 0/ }),
    ).toBeInTheDocument();
    expect(screen.getByText("Capture released")).toBeInTheDocument();
  });
  it("routes pause, resume and stop through meaningful job controls", async () => {
    current.job = {
      ...current.job,
      id: "running-job",
      status: "running",
      source: "uploaded_video",
    };
    await ready();
    expect(
      screen.getByRole("button", { name: "Run native geometry test" }),
    ).toBeDisabled();
    current = { ...current, job: { ...current.job, status: "paused" } };
    fireEvent.click(screen.getByRole("button", { name: "Pause" }));
    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("/api/job/pause", { method: "POST" }),
    );
    await screen.findByRole("button", { name: "Resume" });
    current = { ...current, job: { ...current.job, status: "running" } };
    fireEvent.click(
      screen.getByRole("button", { name: "Resume" }),
    );
    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("/api/job/resume", { method: "POST" }),
    );
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "Stop" }),
      ).toBeEnabled(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Stop" }));
    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("/api/job/stop", { method: "POST" }),
    );
  });
  it("applies source filters to real history queries and disables empty exports", async () => {
    await ready();
    fireEvent.click(screen.getByRole("tab", { name: "Session history" }));
    await screen.findByText(/No observations match/);
    fireEvent.change(screen.getByLabelText("Source"), {
      target: { value: "webcam" },
    });
    await waitFor(() =>
      expect(
        api.mock.calls.some(([path]) =>
          path.includes("/api/history?source=webcam"),
        ),
      ).toBe(true),
    );
    expect(screen.getByText("CSV").closest("a")).toHaveAttribute(
      "aria-disabled",
      "true",
    );
  });
  it("surfaces actual server errors without creating synthetic detections", async () => {
    api.mockImplementation(async (path) => {
      if (path === "/api/jobs/synthetic")
        throw new Error("Native detector initialization failed");
      return current as never;
    });
    await ready();
    fireEvent.click(
      screen.getByRole("button", { name: "Run native geometry test" }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Native detector initialization failed",
    );
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });
});
