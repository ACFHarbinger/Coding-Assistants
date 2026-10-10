/**
 * dashboard.test.ts — placeholder-era dashboard tests
 *
 * Rogue Play has no run/CI/playtest data yet (month-one prototypes in
 * progress), so every dashboard view renders the shared PlaceholderView.
 * These tests assert that contract: each view renders its title and the
 * shared TBD note, and the PlaceholderView module itself resolves.
 */
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import type { ComponentType } from "react";

import PlaceholderView, {
  PLACEHOLDER_NOTE,
} from "../../../src/frameworks/react/views/PlaceholderView";
import DashboardView from "../../../src/frameworks/react/views/DashboardView";
import RunHistoryView from "../../../src/frameworks/react/views/RunHistoryView";
import CiStatusView from "../../../src/frameworks/react/views/CiStatusView";
import PlaytestNotesView from "../../../src/frameworks/react/views/PlaytestNotesView";
import LoreMapView from "../../../src/frameworks/react/views/LoreMapView";
import UnitVisualizerView from "../../../src/frameworks/react/views/UnitVisualizerView";
import DashboardRequirementsView from "../../../src/frameworks/react/views/DashboardRequirementsView";

const VIEWS: Array<[string, ComponentType]> = [
  ["Dashboard", DashboardView],
  ["Run History", RunHistoryView],
  ["CI Status", CiStatusView],
  ["Playtest Notes", PlaytestNotesView],
  ["Lore Map", LoreMapView],
  ["Card Visualizer", UnitVisualizerView],
  ["Dashboard Requirements", DashboardRequirementsView],
];

afterEach(cleanup);

describe("dashboard placeholder views", () => {
  it.each(VIEWS)("%s renders its title and the TBD note", (_name, View) => {
    render(<View />);
    expect(screen.getByRole("status").textContent).toBe(PLACEHOLDER_NOTE);
  });

  it("every view notes that Rogue Play data is not available yet", () => {
    for (const [, View] of VIEWS) {
      const { unmount } = render(<View />);
      expect(screen.getByText(/no Rogue Play data yet/i)).toBeTruthy();
      unmount();
    }
  });
});

describe("PlaceholderView", () => {
  it("renders the given title alongside the note", () => {
    render(<PlaceholderView title="Test Title" />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Test Title");
    expect(screen.getByRole("status").textContent).toBe(PLACEHOLDER_NOTE);
  });
});
