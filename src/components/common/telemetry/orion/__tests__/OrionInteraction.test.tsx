import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  EM_DASH,
  OrionInteractionProvider,
  OrionMarkHud,
  formatMarkValue,
  orionMarkProps,
  useOrionInteraction,
  usePrefersReducedMotion,
  type OrionInteraction,
  type OrionMark,
} from "../interaction";
import { hubBucketIndex, hubWindowBuckets, inHubWindow, windowSince } from "../hubWindow";

afterEach(cleanup);

const mark: OrionMark = {
  kind: "agent",
  id: "claude",
  label: "Provider calls",
  value: 7,
  unit: "calls",
  bucket: "last 24h",
  provenance: "measured",
  agentId: "claude",
  target: { kind: "agent", id: "claude" },
};

function Mark({ m }: { m: OrionMark }) {
  const interaction = useOrionInteraction();
  return <button type="button" {...orionMarkProps(m, interaction)}>mark</button>;
}

function setup(m: OrionMark = mark) {
  const value: OrionInteraction = { agentFilter: null, setAgentFilter: vi.fn(), openMark: vi.fn() };
  render(<OrionInteractionProvider value={value}><Mark m={m} /></OrionInteractionProvider>);
  return value;
}

describe("Orion interaction contract", () => {
  it("left click opens and never filters", () => {
    const value = setup();
    fireEvent.click(screen.getByText("mark"));
    expect(value.openMark).toHaveBeenCalledWith(mark);
    expect(value.setAgentFilter).not.toHaveBeenCalled();
  });

  it("right click filters to the agent, suppresses the menu, and never opens", () => {
    const value = setup();
    const evt = new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2 });
    screen.getByText("mark").dispatchEvent(evt);
    expect(evt.defaultPrevented).toBe(true);
    expect(value.setAgentFilter).toHaveBeenCalledWith("claude");
    expect(value.openMark).not.toHaveBeenCalled();
  });

  it("keyboard: Enter opens, Shift+F10 filters", () => {
    const value = setup();
    fireEvent.keyDown(screen.getByText("mark"), { key: "Enter" });
    expect(value.openMark).toHaveBeenCalledTimes(1);
    fireEvent.keyDown(screen.getByText("mark"), { key: "F10", shiftKey: true });
    expect(value.setAgentFilter).toHaveBeenCalledWith("claude");
  });

  it("is inert without a provider but still tags provenance", () => {
    render(<Mark m={mark} />);
    const el = screen.getByText("mark");
    expect(el.getAttribute("data-provenance")).toBe("measured");
    fireEvent.click(el);
  });

  it("formats unknown as an em dash and leaves missing dollars blank", () => {
    expect(formatMarkValue(mark)).toBe("7 calls");
    expect(formatMarkValue({ ...mark, provenance: "unknown" })).toBe(EM_DASH);
    expect(formatMarkValue({ ...mark, value: null })).toBe(EM_DASH);
    expect(formatMarkValue({ ...mark, value: null, money: true })).toBe("");
    expect(formatMarkValue({ ...mark, value: 1.5, money: true })).toBe("$1.50");
  });

  it.each(["measured", "estimated", "unknown"] as const)("HUD shows %s provenance with value, unit, and bucket", (provenance) => {
    render(<OrionMarkHud mark={{ ...mark, provenance }} />);
    const hud = screen.getByTestId("orion-mark-hud");
    expect(hud.textContent).toContain(provenance);
    expect(hud.textContent).toContain("last 24h");
    expect(screen.getByTestId("orion-mark-value").textContent).toBe(provenance === "unknown" ? EM_DASH : "7 calls");
  });
});

describe("Hub window helpers", () => {
  const now = Date.parse("2026-12-02T12:00:00Z");

  it("computes since for presets and none for all", () => {
    expect(windowSince("1h", now)).toBe("2026-12-02T11:00:00.000Z");
    expect(windowSince("24h", now)).toBe("2026-12-01T12:00:00.000Z");
    expect(windowSince("all", now)).toBeNull();
    expect(inHubWindow("2026-12-02T11:30:00Z", "1h", now)).toBe(true);
    expect(inHubWindow("2026-12-02T10:30:00Z", "1h", now)).toBe(false);
    expect(inHubWindow(undefined, "all", now)).toBe(false);
  });

  it("buckets timestamps across the window", () => {
    const b = hubWindowBuckets("24h", now);
    expect(b.labels).toHaveLength(24);
    expect(hubBucketIndex(b, "2026-12-01T12:30:00Z")).toBe(0);
    expect(hubBucketIndex(b, "2026-12-02T11:59:00Z")).toBe(23);
    expect(hubBucketIndex(b, "2026-11-30T00:00:00Z")).toBe(-1);
  });
});

describe("usePrefersReducedMotion", () => {
  function Probe() {
    return <span>{usePrefersReducedMotion() ? "reduced" : "full"}</span>;
  }

  it("reads the media query and defaults to full motion without matchMedia", () => {
    const g = globalThis as { matchMedia?: unknown };
    const original = g.matchMedia;
    g.matchMedia = undefined;
    render(<Probe />);
    expect(screen.getByText("full")).toBeTruthy();
    cleanup();
    g.matchMedia = (q: string) => ({ matches: q.includes("reduce"), addEventListener: () => {}, removeEventListener: () => {} });
    render(<Probe />);
    expect(screen.getByText("reduced")).toBeTruthy();
    g.matchMedia = original;
  });
});
