import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { JobQueue } from "../src/screens/JobQueue";
import { Curate } from "../src/screens/Curate";
import { Editor } from "../src/screens/Editor";

describe("Job Queue, Curate, and Editor screens", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("filters Job Queue jobs by status and updates rating via star pips", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/jobs")) {
        return new Response(
          JSON.stringify({
            jobs: [
              {
                id: "job-001",
                workflow: "character_cel",
                asset_id: "character1.velvet",
                prompt: "velvet thorn",
                negative: "",
                seed: 2026110718,
                status: "pending",
                owner_rating: 3,
                notes: [],
                has_image: true,
                width: 1024,
                height: 1536,
              },
              {
                id: "job-002",
                workflow: "card_illustration",
                asset_id: "card.strike",
                prompt: "strike card",
                negative: "",
                seed: 42,
                status: "kept",
                owner_rating: 5,
                notes: [],
                has_image: false,
              },
            ],
          }),
          { status: 200 },
        );
      }
      if (url.includes("/workflows")) {
        return new Response(JSON.stringify({ workflows: ["character_cel", "card_illustration"] }), { status: 200 });
      }
      if (url.includes("/sets")) {
        return new Response(JSON.stringify({ sets: [] }), { status: 200 });
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<JobQueue />);
    await waitFor(() => {
      expect(screen.getByText(/character1\.velvet/)).toBeTruthy();
      expect(screen.getByText(/card\.strike/)).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: "Kept" }));
    expect(screen.queryByText(/character1\.velvet/)).toBeNull();
    expect(screen.getByText(/card\.strike/)).toBeTruthy();

    fireEvent.click(screen.getByText(/card\.strike/));
    const star4 = screen.getByTitle("Rate 4 of 5");
    fireEvent.click(star4);
    expect((screen.getByLabelText("Owner rating") as HTMLInputElement).value).toBe("4");
  });

  it("applies crop aspect presets in Editor", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify({ jobs: [], sets: [] }), { status: 200 })),
    );

    render(<Editor />);
    fireEvent.click(screen.getByRole("button", { name: "Card 3:4" }));
    expect((screen.getByLabelText("w") as HTMLInputElement).value).toBe("768");
    expect((screen.getByLabelText("h") as HTMLInputElement).value).toBe("1024");

    fireEvent.click(screen.getByRole("button", { name: "Clear crop" }));
    expect((screen.getByLabelText("w") as HTMLInputElement).value).toBe("");
  });

  it("renders Curate set list and bucket filter pills", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/sets")) {
        return new Response(
          JSON.stringify({
            sets: [{ id: "set-1", name: "card-art", counts: { inbox: 1, kept: 1, rejected: 0 } }],
          }),
          { status: 200 },
        );
      }
      if (url.endsWith("/sets/set-1")) {
        return new Response(
          JSON.stringify({
            id: "set-1",
            name: "card-art",
            images: [
              { name: "a.png", bucket: "inbox", sha256: "abcdef123456", width: 512, height: 512, caption: "hi", tags: ["cel"] },
              { name: "b.png", bucket: "kept", sha256: "999999123456", width: 512, height: 512, caption: "kept", tags: ["thorn"] },
            ],
          }),
          { status: 200 },
        );
      }
      if (url.endsWith("/warnings")) {
        return new Response(JSON.stringify({ warnings: [] }), { status: 200 });
      }
      if (url.endsWith("/diversity")) {
        return new Response(
          JSON.stringify({ buckets: { inbox: 1, kept: 1 }, tags: { cel: 1, thorn: 1 }, unique_sha: 2, images: 2 }),
          { status: 200 },
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<Curate />);
    await waitFor(() => {
      expect(screen.getByText(/card-art/)).toBeTruthy();
    });
    fireEvent.click(screen.getByText(/card-art/));
    await waitFor(() => {
      expect(screen.getByText(/inbox · a\.png/)).toBeTruthy();
      expect(screen.getByText(/kept · b\.png/)).toBeTruthy();
    });
  });
});
