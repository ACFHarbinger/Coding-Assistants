/**
 * Timeline replay on the Work dashboard topology (#385): nothing moves until
 * Play or a drag; playing the default 24h window walks the constellation and
 * honeycomb through real Hub rows at about 8 updates a second; a hidden tab or
 * dashboard stops the loop; reduced motion turns Play off but still steps.
 */
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DashboardOrionTopology, type DashboardTopologyProps } from "../../DashboardOrionTopology";
import { MESSAGE_LIST_LIMIT, type TopologyMessage } from "../topologyTypes";

const invokeMock = vi.fn();
vi.mock("../../../../../lib/tauri", () => ({
  invoke: (...args: unknown[]) => invokeMock(...args),
  isTauriRuntime: () => true,
}));

const NOW = Date.parse("2026-12-02T12:00:00Z");
const MIN = 60_000;
const ago = (minutes: number) => new Date(NOW - minutes * MIN).toISOString();

beforeEach(() => {
  vi.useFakeTimers({ now: NOW });
  invokeMock.mockResolvedValue([]);
});

afterEach(() => {
  cleanup();
  invokeMock.mockReset();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  delete (document as { visibilityState?: string }).visibilityState;
});

/** Four in-window events (5h, 3h, 2h, 1h ago) and one row older than 24h. */
function workspace(messages?: TopologyMessage[]): DashboardTopologyProps {
  return {
    agents: [
      { id: "claude", display_name: "Claude" },
      { id: "codex", display_name: "Codex" },
      { id: "kimi", display_name: "Kimi" },
    ],
    metrics: [
      { agent_id: "claude", lines_written: 40, tokens_used: 1200, tokens_cached: 300, provider_calls: 7 },
      { agent_id: "codex", lines_written: 10, tokens_used: 800, tokens_cached: 0, provider_calls: 3 },
    ],
    budgets: [],
    tasks: [],
    messages: messages ?? [
      { id: "m3", from_agent: "claude", to_agent: "codex", kind: "message", status: "pending", created_at: ago(60) },
      { id: "m2", from_agent: "codex", to_agent: "kimi", kind: "handoff", status: "done", created_at: ago(180) },
      { id: "m1", from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: ago(300) },
      { id: "m0", from_agent: "claude", to_agent: "kimi", kind: "message", status: "done", created_at: ago(30 * 60) },
    ],
    wakes: [{ id: "w1", target_agent: "codex", status: "delivered", created_at: ago(120), reason: "review" }],
  };
}

/**
 * Advance fake time in slices no longer than one replay tick, each in its own act(), so React
 * commits every frame and its effect schedules the next timeout, as it does in a browser.
 */
function tick(ms: number) {
  for (let left = ms; left > 0; left -= 125) act(() => { vi.advanceTimersByTime(Math.min(125, left)); });
}
const edgeIds = () => [...document.querySelectorAll("line[data-mark-id]")].map((el) => el.getAttribute("data-mark-id")).sort();
const readout = () => screen.getByTestId("orion-replay-readout").textContent ?? "";
const slider = () => screen.getByRole("slider", { name: "Replay position" }) as HTMLInputElement;
const playButton = () => screen.queryByRole("button", { name: "Play replay" });
const hexNames = () => within(screen.getByTestId("dashboard-orion-topology")).getAllByRole("gridcell").map((c) => c.getAttribute("aria-label")).filter((n) => /^(Claude|Codex|Kimi) /.test(n ?? ""));

const arcs = () => screen.queryAllByTestId("hex-trajectory").map((a) => a.getAttribute("data-trajectory-id"));

function hud(el: Element): { value: string; text: string } {
  fireEvent.mouseEnter(el);
  const box = screen.getByTestId("orion-mark-hud");
  const result = { value: within(box).getByTestId("orion-mark-value").textContent ?? "", text: box.textContent ?? "" };
  fireEvent.mouseLeave(el);
  return result;
}

describe("replay scrubber (#385)", () => {
  it("is idle until Play: no timer, live charts, no as-of label", () => {
    render(<DashboardOrionTopology {...workspace()} />);
    expect(vi.getTimerCount()).toBe(0);
    expect(readout()).toContain("Live · press Play or drag to replay 4 loaded events in the last 24h");
    expect(edgeIds()).toEqual(["msg:claude->codex", "msg:codex->kimi", "wake:codex"]);
    const msg = hud(screen.getByRole("button", { name: "Messages: claude to codex" }));
    expect(msg.value).toBe("2 messages");
    expect(msg.text).not.toContain("as of");
    tick(5000);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("playing the 24h window moves the constellation through real events, in order, and ends on the live graph", () => {
    render(<DashboardOrionTopology {...workspace()} />);
    const live = edgeIds();
    fireEvent.click(playButton()!);
    expect(readout()).toContain("Window start");
    expect(edgeIds()).toEqual([]);
    expect(screen.getByRole("button", { name: "Claude (idle)" })).toBeTruthy();

    tick(500); // 4 ticks = one step
    expect(readout()).toMatch(/^Step 1 of 4 · as of .* · message from claude to codex$/);
    expect(edgeIds()).toEqual(["msg:claude->codex"]);
    const first = hud(screen.getByRole("button", { name: "Messages: claude to codex" }));
    expect(first.value).toBe("1 messages");
    expect(first.text).toContain("last 24h · as of");
    expect(first.text).toContain("measured");

    tick(250); // interpolated half-step: the cursor is between 5h and 3h ago
    expect(slider().value).toBe("1.5");
    expect(edgeIds()).toEqual(["msg:claude->codex"]);

    tick(250);
    expect(readout()).toContain("handoff from codex to kimi");
    expect(edgeIds()).toEqual(["msg:claude->codex", "msg:codex->kimi"]);
    tick(500);
    expect(edgeIds()).toEqual(["msg:claude->codex", "msg:codex->kimi", "wake:codex"]);
    tick(500);
    expect(edgeIds()).toEqual(live);
    expect(hud(screen.getByRole("button", { name: "Messages: claude to codex" })).value).toBe("2 messages");

    // The loop ends by itself at the last step and leaves no timer behind.
    expect(playButton()).toBeTruthy();
    expect(vi.getTimerCount()).toBe(0);
    // Replay reads only rows the dashboard already loaded.
    expect(invokeMock).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Back to live" }));
    expect(readout()).toContain("Live");
  });

  it("caps chart updates at about 8 per second while playing and while dragging", () => {
    render(<DashboardOrionTopology {...workspace()} />);
    fireEvent.click(playButton()!);
    tick(999);
    expect(slider().value).toBe("1.75"); // 7 updates in 999 ms
    tick(1);
    expect(slider().value).toBe("2"); // the 8th at 1000 ms
    fireEvent.click(screen.getByRole("button", { name: "Pause replay" }));
    expect(vi.getTimerCount()).toBe(0);

    // A drag commits at once, then at most once per 125 ms with the latest value.
    tick(200);
    fireEvent.change(slider(), { target: { value: "1" } });
    expect(readout()).toMatch(/^Step 1 of 4/);
    fireEvent.change(slider(), { target: { value: "2" } });
    fireEvent.change(slider(), { target: { value: "3" } });
    expect(readout()).toMatch(/^Step 1 of 4/);
    expect(edgeIds()).toEqual(["msg:claude->codex"]);
    tick(125);
    expect(readout()).toMatch(/^Step 3 of 4/);
    expect(edgeIds()).toEqual(["msg:claude->codex", "msg:codex->kimi", "wake:codex"]);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("pausing the tab stops the loop, and Play does nothing while it is hidden", () => {
    render(<DashboardOrionTopology {...workspace()} />);
    fireEvent.click(playButton()!);
    tick(250);
    Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "hidden" });
    act(() => { document.dispatchEvent(new Event("visibilitychange")); });
    expect(playButton()).toBeTruthy();
    expect(vi.getTimerCount()).toBe(0);
    const held = slider().value;
    tick(3000);
    expect(slider().value).toBe(held);
    fireEvent.click(playButton()!);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("a dashboard hidden by display:none (IntersectionObserver) pauses the loop", () => {
    const observers: Array<(entries: Array<{ isIntersecting: boolean }>) => void> = [];
    vi.stubGlobal("IntersectionObserver", class {
      constructor(cb: (entries: Array<{ isIntersecting: boolean }>) => void) { observers.push(cb); }
      observe() {}
      disconnect() {}
    });
    render(<DashboardOrionTopology {...workspace()} />);
    fireEvent.click(playButton()!);
    expect(observers).toHaveLength(1);
    tick(125);
    act(() => observers[0]([{ isIntersecting: false }]));
    expect(playButton()).toBeTruthy();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("reduced motion: Play is off, but stepping and dragging still change the moment, with no interpolation and no timer", () => {
    vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("reduce"), addEventListener: () => {}, removeEventListener: () => {} }));
    render(<DashboardOrionTopology {...workspace()} />);
    expect((playButton() as HTMLButtonElement).disabled).toBe(true);
    expect(slider().step).toBe("1");
    fireEvent.click(screen.getByRole("button", { name: "Previous step" }));
    expect(readout()).toMatch(/^Step 3 of 4/);
    expect(edgeIds()).toEqual(["msg:claude->codex", "msg:codex->kimi", "wake:codex"]);
    expect(hud(screen.getByRole("button", { name: "Messages: claude to codex" })).value).toBe("1 messages");
    fireEvent.change(slider(), { target: { value: "1.25" } });
    expect(slider().value).toBe("1");
    expect(edgeIds()).toEqual(["msg:claude->codex"]);
    fireEvent.click(screen.getByRole("button", { name: "Next step" }));
    expect(edgeIds()).toEqual(["msg:claude->codex", "msg:codex->kimi"]);
    expect(vi.getTimerCount()).toBe(0);
    expect(screen.getByTestId("orion-replay-scrubber").textContent).toContain("Reduced motion: Play is off");
  });

  it("turning reduced motion on mid-play stops the loop, and it does not resume when turned off again", () => {
    let reduce = false;
    const listeners: Array<() => void> = [];
    vi.stubGlobal("matchMedia", () => ({
      get matches() { return reduce; },
      addEventListener: (_: string, fn: () => void) => listeners.push(fn),
      removeEventListener: () => {},
    }));
    render(<DashboardOrionTopology {...workspace()} />);
    fireEvent.click(playButton()!);
    tick(250);
    const flip = (next: boolean) => act(() => { reduce = next; listeners.forEach((fn) => fn()); });
    flip(true);
    expect((playButton() as HTMLButtonElement).disabled).toBe(true);
    expect(vi.getTimerCount()).toBe(0);
    flip(false);
    tick(1000);
    expect(slider().value).toBe("0.5");
    expect(vi.getTimerCount()).toBe(0);
  });

  it("the honeycomb replays recency from the cursor and draws a handoff arc only once it happened", () => {
    render(<DashboardOrionTopology {...workspace()} />);
    fireEvent.click(screen.getByRole("button", { name: "Honeycomb Matrix" }));
    expect(hexNames()).toEqual(["Claude 96%", "Codex 96%", "Kimi 88%"]);
    fireEvent.click(playButton()!);
    expect(hexNames()).toEqual(["Claude 0%", "Codex 0%", "Kimi 0%"]);
    tick(500); // 5h ago: claude → codex
    expect(hexNames()).toEqual(["Claude 100%", "Codex 100%", "Kimi 0%"]);
    expect(arcs()).toEqual([]);
    tick(500); // 3h ago: the codex → kimi handoff
    expect(hexNames()).toEqual(["Claude 92%", "Codex 100%", "Kimi 100%"]);
    expect(arcs()).toEqual(["handoff:codex->kimi"]);
    const kimi = hud(screen.getByRole("gridcell", { name: "Kimi 100%" }));
    expect(kimi.text).toContain("last 24h · as of");
    expect(screen.getByTestId("orion-honeycomb-map").textContent).toContain("as of");
    tick(1000);
    expect(hexNames()).toEqual(["Claude 100%", "Codex 100%", "Kimi 92%"]);
  });

  it("a window change or a view that does not replay resets to live and stops the loop", () => {
    render(<DashboardOrionTopology {...workspace()} />);
    fireEvent.click(playButton()!);
    tick(500);
    fireEvent.click(within(screen.getByRole("group", { name: "Time window" })).getByRole("button", { name: "7d" }));
    expect(readout()).toContain("Live · press Play or drag to replay 5 loaded events in the last 7d");
    expect(vi.getTimerCount()).toBe(0);
    fireEvent.click(playButton()!);
    tick(125);
    fireEvent.click(screen.getByRole("button", { name: "Radar Comparison" }));
    expect(screen.queryByTestId("orion-replay-scrubber")).toBeNull();
    expect(vi.getTimerCount()).toBe(0);
    fireEvent.click(screen.getByRole("button", { name: "Constellation Graph" }));
    expect(readout()).toContain("Live");
  });

  it("left click during replay opens the D1 event as of the cursor", () => {
    render(<DashboardOrionTopology {...workspace()} />);
    fireEvent.click(playButton()!);
    tick(500);
    fireEvent.click(screen.getByRole("button", { name: "Codex (cyan)" }), { button: 0 });
    const drawer = screen.getByRole("region", { name: "Event detail drawer" });
    expect(drawer.textContent).toContain(new Date(NOW - 300 * MIN).toLocaleString());
    expect(drawer.textContent).not.toContain(new Date(NOW - 60 * MIN).toLocaleString());
    fireEvent.click(screen.getByRole("button", { name: "Close event details" }));
    // The step readout is a mark too: it opens the step's own event.
    fireEvent.click(screen.getByTestId("orion-replay-step"), { button: 0 });
    expect(screen.getByRole("region", { name: "Event detail drawer" }).textContent).toContain("message from claude to codex");
  });

  it("at the message cap in 24h, replayed counts stay floors and the scrubber says only loaded rows are walked", () => {
    const capped = Array.from({ length: MESSAGE_LIST_LIMIT }, (_, i): TopologyMessage => ({
      id: `c${i}`, from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: ago(i + 0.5),
    }));
    render(<DashboardOrionTopology {...workspace(capped)} />);
    const scrubber = screen.getByTestId("orion-replay-scrubber");
    expect(scrubber.textContent).toContain("Walks loaded rows only: older in-window messages are not loaded.");
    expect(scrubber.textContent).toContain("Steps are last 24h buckets");
    fireEvent.click(playButton()!);
    tick(500);
    const step = screen.getByTestId("orion-replay-step");
    expect(step.getAttribute("data-provenance")).toBe("estimated");
    expect(step.textContent).toMatch(/^≥ \d+ events/);
    const edge = hud(screen.getByRole("button", { name: "Messages: claude to codex" }));
    expect(edge.value).toMatch(/^≥ \d+ messages$/);
    expect(edge.text).toContain("estimated");
    fireEvent.click(screen.getByRole("button", { name: "Back to live" }));
    expect(hud(screen.getByRole("button", { name: "Messages: claude to codex" })).value).toBe("≥ 200 messages");
  });
});
