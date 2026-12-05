import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { NOC_COLORS } from "../../tokens";
import { OrionHoneycombMap, hexCellVisible, hexValueText, type HexCellData } from "../OrionHoneycombMap";
import type { OrionMark } from "../interaction";

afterEach(cleanup);

const cells: HexCellData[] = [
  { col: 1, row: 1, intensity: 95, status: "ok", service: "Busy but fine" },
  { col: 2, row: 1, intensity: 0, status: "crit", service: "Paused and quiet" },
  { col: 3, row: 1, intensity: 50, status: "active", service: "Working" },
  { col: 4, row: 1, intensity: 70, service: "No status" },
];

const fill = (service: string) =>
  screen.getByRole("gridcell", { name: new RegExp(`^${service} `) }).querySelector("polygon")?.getAttribute("fill");

const shown = () =>
  screen.getAllByRole("gridcell").map((c) => c.getAttribute("aria-label") ?? "").filter((l) => !l.startsWith("Cell [")).map((l) => l.replace(/ \d+%$/, ""));

describe("OrionHoneycombMap status tones (#382)", () => {
  it("a cell's status decides its colour, whatever the intensity", () => {
    render(<OrionHoneycombMap cells={cells} />);
    expect(fill("Busy but fine")).toBe(NOC_COLORS.cyan);
    expect(fill("Paused and quiet")).toBe(NOC_COLORS.crit);
    expect(fill("Working")).toBe(NOC_COLORS.purple);
    // Intensity still colours a status-less cell.
    expect(fill("No status")).toBe(NOC_COLORS.warn);
  });

  it("Active and Alert filter on status, and on intensity only without one", () => {
    render(<OrionHoneycombMap cells={cells} />);
    fireEvent.click(screen.getByRole("button", { name: "alert" }));
    expect(shown()).toEqual(["Paused and quiet", "No status"]);
    fireEvent.click(screen.getByRole("button", { name: "active" }));
    expect(shown()).toEqual(["Paused and quiet", "Working", "No status"]);
    fireEvent.click(screen.getByRole("button", { name: "all" }));
    expect(shown()).toEqual(["Busy but fine", "Paused and quiet", "Working", "No status"]);
  });

  it("empty slots stay hidden under Active and Alert", () => {
    expect(hexCellVisible("all", undefined)).toBe(true);
    expect(hexCellVisible("active", undefined)).toBe(false);
    expect(hexCellVisible("alert", { col: 0, row: 0, intensity: 0, status: "warn" })).toBe(true);
    expect(hexCellVisible("alert", { col: 0, row: 0, intensity: 99, status: "idle" })).toBe(false);
  });
});

describe("OrionHoneycombMap value text (#382)", () => {
  const mark = (over: Partial<OrionMark>): OrionMark => ({ kind: "agent", id: "a", label: "Recency", value: 40, unit: "%", bucket: "last 24h", provenance: "measured", ...over });

  it("an unknown mark reads as an em dash, a floor as its display, a plain cell as its intensity", () => {
    expect(hexValueText({ col: 0, row: 0, intensity: 70 })).toBe("70%");
    expect(hexValueText({ col: 0, row: 0, intensity: 40, mark: mark({}) })).toBe("40%");
    expect(hexValueText({ col: 0, row: 0, intensity: 0, mark: mark({ value: null, provenance: "unknown" }) })).toBe("\u2014");
    expect(hexValueText({ col: 0, row: 0, intensity: 40, mark: mark({ provenance: "estimated", display: "\u2265 40%" }) })).toBe("\u2265 40%");
  });

  it("the aria-label carries the same text", () => {
    render(<OrionHoneycombMap cells={[{ col: 1, row: 1, intensity: 0, service: "Unknown agent", mark: mark({ value: null, provenance: "unknown" }) }]} />);
    expect(screen.getByRole("gridcell", { name: "Unknown agent \u2014" })).toBeTruthy();
  });
});
