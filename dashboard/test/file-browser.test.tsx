import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import FileBrowser, { breadcrumbs, formatSize } from "../src/components/FileBrowser";

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}

const LISTINGS: Record<string, unknown> = {
  "/home/u": { path: "/home/u", parent: "/home", dirs: [{ name: "Videos" }], files: [], truncated: false },
  "/home/u/Videos": {
    path: "/home/u/Videos", parent: "/home/u", dirs: [{ name: "Show" }],
    files: [
      { name: "a.png", size: 2048, mtime: 1, kind: "image" },
      { name: "b.png", size: 5 * 1024 * 1024, mtime: 1, kind: "image" },
    ],
    truncated: false,
  },
  "/home/u/Videos/Show": { path: "/home/u/Videos/Show", parent: "/home/u/Videos", dirs: [], files: [], truncated: false },
};

function mockFs() {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL) => {
    const url = new URL(String(input));
    if (url.pathname === "/fs/roots") return json({ roots: [{ label: "Home", path: "/home/u" }, { label: "Videos", path: "/home/u/Videos" }] });
    if (url.pathname === "/fs/list") {
      const hit = LISTINGS[url.searchParams.get("path") ?? ""];
      return hit ? json(hit) : json({ error: "path not found" }, 404);
    }
    return json({}, 404);
  });
}

describe("FileBrowser", () => {
  beforeEach(() => sessionStorage.clear());
  afterEach(() => { cleanup(); vi.restoreAllMocks(); });

  it("renders roots and the first root's contents, then navigates by double click and breadcrumb", async () => {
    const spy = mockFs();
    render(<FileBrowser purpose="t" mode="file" kinds="image" onPick={() => undefined} onClose={() => undefined} />);
    expect(await screen.findByRole("button", { name: "Videos" })).toBeTruthy();
    expect(await screen.findByLabelText("Folder Videos")).toBeTruthy();
    fireEvent.doubleClick(screen.getByLabelText("Folder Videos"));
    expect(await screen.findByText("a.png")).toBeTruthy();
    expect(screen.getByText("2.0 KB")).toBeTruthy();
    expect(screen.getByText("5.0 MB")).toBeTruthy();
    expect(String(spy.mock.calls.find((c) => String(c[0]).includes("Videos"))?.[0])).toContain("kinds=image");
    fireEvent.click(screen.getByRole("button", { name: "u" }));
    await screen.findByLabelText("Folder Videos");
    expect(sessionStorage.getItem("rp.filebrowser.t")).toBe("/home/u");
  });

  it("opens a folder with Enter and picks a single file", async () => {
    mockFs();
    const onPick = vi.fn();
    render(<FileBrowser purpose="t" mode="file" kinds="image" onPick={onPick} onClose={() => undefined} />);
    fireEvent.keyDown(await screen.findByLabelText("Folder Videos"), { key: "Enter" });
    fireEvent.click(await screen.findByText("b.png"));
    fireEvent.click(screen.getByRole("button", { name: "Select" }));
    expect(onPick).toHaveBeenCalledWith(["/home/u/Videos/b.png"]);
  });

  it("multi-selects files", async () => {
    mockFs();
    const onPick = vi.fn();
    sessionStorage.setItem("rp.filebrowser.m", "/home/u/Videos");
    render(<FileBrowser purpose="m" mode="files" kinds="image" onPick={onPick} onClose={() => undefined} />);
    fireEvent.click(await screen.findByLabelText("Select a.png"));
    fireEvent.click(screen.getByLabelText("Select b.png"));
    fireEvent.click(screen.getByRole("button", { name: /Add 2 selected/ }));
    expect(onPick).toHaveBeenCalledWith(["/home/u/Videos/a.png", "/home/u/Videos/b.png"]);
  });

  it("folder mode picks the current folder and shows no files", async () => {
    mockFs();
    const onPick = vi.fn();
    render(<FileBrowser purpose="f" mode="folder" onPick={onPick} onClose={() => undefined} />);
    fireEvent.doubleClick(await screen.findByLabelText("Folder Videos"));
    await screen.findByLabelText("Folder Show");
    expect(screen.queryByText("a.png")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Use this folder" }));
    expect(onPick).toHaveBeenCalledWith(["/home/u/Videos"]);
  });

  it("falls back to the first root when the remembered folder is gone, and Escape closes", async () => {
    mockFs();
    const onClose = vi.fn();
    sessionStorage.setItem("rp.filebrowser.g", "/gone");
    render(<FileBrowser purpose="g" mode="file" onPick={() => undefined} onClose={onClose} />);
    expect(await screen.findByLabelText("Folder Videos")).toBeTruthy();
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    expect(onClose).toHaveBeenCalled();
    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
  });

  it("helpers", () => {
    expect(formatSize(12)).toBe("12 B");
    expect(breadcrumbs("/a/b").map((c) => c.path)).toEqual(["/", "/a", "/a/b"]);
  });
});
