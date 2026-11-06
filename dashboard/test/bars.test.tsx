import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Bars } from "../src/components/Bars";

describe("Bars", () => {
  it("renders an svg for a positive row", () => {
    const { container } = render(<Bars rows={[{ label: "strike", value: 3 }]} />);
    expect(container.querySelector("svg")).not.toBeNull();
  });

  it("says there are no rows when the list is empty", () => {
    render(<Bars rows={[]} />);
    expect(screen.getByText("No rows yet.")).toBeTruthy();
  });
});
