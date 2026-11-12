/**
 * Home landing copy: explicit content is part of the Steam/PC base game.
 */
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

import HomeView from "../../../src/frameworks/react/views/HomeView";

afterEach(cleanup);

describe("home landing", () => {
  it("states that explicit content is in the base game, not a DLC", () => {
    render(
      <MemoryRouter>
        <HomeView />
      </MemoryRouter>,
    );

    const section = screen.getByRole("heading", {
      level: 2,
      name: "Adult Content in the Base Game",
    });
    const copy = section.parentElement?.textContent ?? "";
    expect(copy).toMatch(/part of the Steam\/PC base game and may affect play/i);
    expect(copy).toMatch(/not a separate Adults-Only DLC/i);
    expect(copy).toMatch(/consenting adult/i);
    expect(copy).toMatch(/no minor-coded traits/i);
    expect(copy).not.toMatch(/DLC only/i);
    expect(copy).not.toMatch(/two presentation tiers/i);
  });
});
