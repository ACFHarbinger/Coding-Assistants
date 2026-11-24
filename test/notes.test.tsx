import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { NoteReader } from "../src/components/NoteReader";
import { parseInline, parseMarkdown, safeHref } from "../src/markdown";
import type { Task } from "../src/taskTypes";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("markdown parser", () => {
  it("parses headings, lists, tables, code and ask blocks", () => {
    const blocks = parseMarkdown(
      [
        "# Title",
        "",
        "Para one",
        "continues.",
        "",
        "- a",
        "- b",
        "",
        "| x | y |",
        "| - | - |",
        "| 1 | 2 |",
        "",
        "```js",
        "let a = 1;",
        "```",
        "",
        '```ask',
        '[{"id":"q1","type":"text","prompt":"p"},{"id":"q2","type":"text","prompt":"p"}]',
        "```",
      ].join("\n"),
    );
    expect(blocks.map((b) => b.t)).toEqual(["h", "p", "ul", "table", "code", "ask"]);
    expect(blocks[1]).toEqual({ t: "p", text: "Para one continues." });
    expect(blocks[5]).toEqual({ t: "ask", ids: ["q1", "q2"] });
  });

  it("only links in-app routes and https", () => {
    expect(safeHref("#/tasks")).toBe("#/tasks");
    expect(safeHref("https://example.com/x")).toBe("https://example.com/x");
    expect(safeHref("javascript:alert(1)")).toBeNull();
    expect(safeHref("http://example.com")).toBeNull();
    const nodes = parseInline("[bad](javascript:alert(1)) and **bold** and `code`");
    expect(nodes.some((n) => n.t === "link")).toBe(false);
    expect(nodes.some((n) => n.t === "strong")).toBe(true);
    expect(nodes.some((n) => n.t === "code")).toBe(true);
  });
});

const note: Task = {
  id: "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  title: "Plan",
  description: "d",
  where: "",
  link: "",
  created_by: "claude",
  created_at: "2026-11-24T00:00:00Z",
  status: "pending",
  history: [],
  items: [],
  read_at: null,
  doc: {
    markdown: [
      "# Plan",
      "",
      "Read this.",
      "",
      "```ask",
      '{"id":"route","type":"single","prompt":"Which route?","options":["Warp","End still"],"other":true}',
      "```",
      "",
      "```ask",
      '{"id":"chars","type":"multi","prompt":"Which characters?","options":["strike","block"],"other":true}',
      "```",
      "",
      "```ask",
      '{"id":"why","type":"text","prompt":"Why?","required":false}',
      "```",
    ].join("\n"),
    questions: [
      { id: "route", type: "single", prompt: "Which route?", required: true, options: ["Warp", "End still"], other: true },
      { id: "chars", type: "multi", prompt: "Which characters?", required: true, options: ["strike", "block"], other: true },
      { id: "why", type: "text", prompt: "Why?", required: false },
    ],
  },
  answers: { values: {}, saved_at: null, submitted_at: null },
};

describe("NoteReader", () => {
  it("renders the note with its questions and submits only when required ones are answered", async () => {
    const calls: Array<{ url: string; body: { answers: Record<string, unknown>; submit: boolean } }> = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      calls.push({ url: String(input), body: JSON.parse(String((init as RequestInit).body)) });
      return new Response(JSON.stringify({ ...note, answers: { values: {}, saved_at: "t", submitted_at: "t" } }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    });
    const done = vi.fn();
    render(<NoteReader task={note} onSubmitted={done} />);
    expect(screen.getByText("Read this.")).toBeTruthy();
    const submit = screen.getByRole("button", { name: "Submit answers" }) as HTMLButtonElement;
    expect(submit.disabled).toBe(true);

    // Single choice: one radio at a time, plus a free-text "other".
    fireEvent.click(screen.getByLabelText("Warp"));
    fireEvent.click(screen.getByLabelText("Something else", { selector: 'input[type="radio"]' }));
    fireEvent.change(screen.getByLabelText("Which route? other answer"), { target: { value: "both" } });
    // Multi choice: select several.
    fireEvent.click(screen.getByLabelText("strike"));
    fireEvent.click(screen.getByLabelText("block"));
    expect(submit.disabled).toBe(false);

    fireEvent.click(submit);
    await waitFor(() => expect(done).toHaveBeenCalled());
    const last = calls[calls.length - 1];
    expect(last.url).toContain(`/tasks/${note.id}/answers`);
    expect(last.body.submit).toBe(true);
    expect(last.body.answers.route).toEqual({ choice: "__other__", other: "both" });
    expect(last.body.answers.chars).toEqual({ choices: ["strike", "block"], other: "" });
  });

  it("locks a submitted note until Edit answers is pressed", () => {
    const submitted: Task = {
      ...note,
      answers: {
        values: { route: { choice: "Warp", other: "" }, chars: { choices: ["block"], other: "" } },
        saved_at: "t",
        submitted_at: "t",
      },
    };
    render(<NoteReader task={submitted} onSubmitted={() => undefined} />);
    expect((screen.getByLabelText("Warp") as HTMLInputElement).matches(":disabled")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Edit answers" }));
    expect((screen.getByLabelText("Warp") as HTMLInputElement).matches(":disabled")).toBe(false);
  });

  it("copies a plain-text summary of the answers", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    const partial: Task = {
      ...note,
      answers: { values: { route: { choice: "Warp", other: "" }, chars: { choices: ["block"], other: "cloak" } }, saved_at: null, submitted_at: null },
    };
    render(<NoteReader task={partial} onSubmitted={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: "Copy answers" }));
    await waitFor(() => expect(screen.getByText("Copied")).toBeTruthy());
    expect(writeText).toHaveBeenCalledWith(
      "[route] Which route?\n  -> Warp\n[chars] Which characters?\n  -> block; other: cloak\n[why] Why?\n  -> (no answer)",
    );
  });

  it("falls back to execCommand when the clipboard API fails", async () => {
    Object.defineProperty(navigator, "clipboard", { value: { writeText: vi.fn().mockRejectedValue(new Error("no")) }, configurable: true });
    const exec = vi.fn().mockReturnValue(true);
    Object.defineProperty(document, "execCommand", { value: exec, configurable: true });
    render(<NoteReader task={note} onSubmitted={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: "Copy answers" }));
    await waitFor(() => expect(screen.getByText("Copied")).toBeTruthy());
    expect(exec).toHaveBeenCalledWith("copy");
  });
});
