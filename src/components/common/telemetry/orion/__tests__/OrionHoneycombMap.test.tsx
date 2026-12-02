import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { NOC_COLORS } from "../../tokens";
import { OrionHoneycombMap, hexCellVisible, type HexCellData } from "../OrionHoneycombMap";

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
