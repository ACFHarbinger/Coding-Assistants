/**
 * Home landing copy: one game ships, packaging is a single build.
 */
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

import HomeView from "../../../src/frameworks/react/views/HomeView";

afterEach(cleanup);

describe("home landing", () => {
  it("states that the game ships as one build with a content-tier tag", () => {
    render(
      <MemoryRouter>
        <HomeView />
      </MemoryRouter>,
    );

    const section = screen.getByRole("heading", {
      level: 2,
      name: "Packaging: One Game, One Build",
    });
    const copy = section.parentElement?.textContent ?? "";
    expect(copy).toMatch(/not a split SKU/i);
    expect(copy).toMatch(/content-tier tag/i);
  });
});
