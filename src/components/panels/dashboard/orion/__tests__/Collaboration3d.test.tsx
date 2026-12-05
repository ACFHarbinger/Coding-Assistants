/**
 * Host pause and 2D fallback for the one 3D collaboration view (#387).
 */
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OrionInteractionProvider, type OrionInteraction } from "../../../../common/telemetry/orion/interaction";
import { DashboardOrionTopology } from "../../DashboardOrionTopology";
import { Collaboration3dView } from "../collaboration3d/Collaboration3dView";
import type { WebglMount, WebglPick } from "../collaboration3d/mountWebglScene";
import type { CollaborationScene } from "../collaboration3d/sceneModel";
import type { TopologyViewContext } from "../topologyTypes";

const invokeMock = vi.fn();
vi.mock("../../../../../lib/tauri", () => ({
  invoke: (...args: unknown[]) => invokeMock(...args),
  isTauriRuntime: () => true,
}));

afterEach(() => {
  cleanup();
  invokeMock.mockReset();
  vi.restoreAllMocks();
  window.matchMedia = (query: string) => ({
    matches: false,
    media: query,
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
  }) as MediaQueryList;
  Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "visible" });
});

function ctx(): TopologyViewContext {
  const data = {
    agents: [
      { id: "claude", display_name: "Claude" },
      { id: "codex", display_name: "Codex" },
    ],
    metrics: [{ agent_id: "claude", lines_written: 1, tokens_used: 10, tokens_cached: 0, provider_calls: 2 }],
    budgets: [],
    tasks: [],
    messages: [{ id: "m1", from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: new Date().toISOString() }],
    wakes: [],
  };
  return {
    data,
    allData: data,
    windowPreset: "24h",
    now: Date.now(),
    agentFilter: null,
    activity: null,
    activityTruncated: false,
    scorecard: null,
    messagesPartial: false,
    wakesPartial: false,
    messagesCoverageStart: null,
    wakesCoverageStart: null,
  };
}

function fakeMount(pick: WebglPick | null = null) {
  const handle: WebglMount = {
    update: vi.fn(),
    setOrbitAngle: vi.fn(),
    resize: vi.fn(),
    render: vi.fn(),
    pick: vi.fn(() => pick),
    dispose: vi.fn(),
  };
  const mountScene = vi.fn((_canvas: HTMLCanvasElement, _model: CollaborationScene) => handle);
  return { handle, mountScene };
}

function renderView(options: { mountScene?: ReturnType<typeof fakeMount>["mountScene"]; interaction?: OrionInteraction; reduced?: boolean } = {}) {
  if (options.reduced) {
    window.matchMedia = (query: string) => ({
      matches: query.includes("prefers-reduced-motion"),
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
      onchange: null,
      addListener: () => {},
      removeListener: () => {},
    }) as MediaQueryList;
  }
  const interaction = options.interaction ?? { agentFilter: null, setAgentFilter: vi.fn(), openMark: vi.fn() };
  const view = (
    <OrionInteractionProvider value={interaction}>
      <Collaboration3dView ctx={ctx()} mountScene={options.mountScene} />
    </OrionInteractionProvider>
  );
  return { ...render(view), interaction };
}

describe("3D collaboration view (#387)", () => {
  it("falls back to the 2D constellation when WebGL cannot be created", () => {
    renderView();
    expect(screen.getByRole("status").textContent).toMatch(/WebGL is unavailable/);
    expect(screen.getByText("Live Workspace Constellation")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Cinematic orbit" })).toBeNull();
    expect(screen.queryByTestId("orion-collaboration-canvas")).toBeNull();
  });

  it("does not schedule an animation frame until cinematic orbit is turned on, and cancels it when turned off", () => {
    const raf = vi.spyOn(window, "requestAnimationFrame").mockImplementation(() => 42);
    const cancel = vi.spyOn(window, "cancelAnimationFrame").mockImplementation(() => {});
    const { mountScene, handle } = fakeMount();
    Object.defineProperty(window, "devicePixelRatio", { configurable: true, value: 3 });
    renderView({ mountScene });
    expect(screen.getByRole("button", { name: "Cinematic orbit" })).toHaveAttribute("aria-pressed", "false");
    expect(raf).not.toHaveBeenCalled();
    expect(handle.resize).toHaveBeenCalledWith(640, 420, 1);
    expect(handle.render).toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Cinematic orbit" }));
    expect(screen.getByRole("button", { name: "Cinematic orbit" })).toHaveAttribute("aria-pressed", "true");
    expect(raf).toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Cinematic orbit" }));
    expect(cancel).toHaveBeenCalledWith(42);
    expect(screen.getByRole("button", { name: "Cinematic orbit" })).toHaveAttribute("aria-pressed", "false");
    raf.mockRestore();
    cancel.mockRestore();
  });

  it("does not run the orbit loop under reduced motion or while the document is hidden", () => {
    const raf = vi.spyOn(window, "requestAnimationFrame").mockImplementation(() => 7);
    const cancel = vi.spyOn(window, "cancelAnimationFrame").mockImplementation(() => {});
    const { mountScene } = fakeMount();
    renderView({ mountScene, reduced: true });
    fireEvent.click(screen.getByRole("button", { name: "Cinematic orbit" }));
    expect(raf).not.toHaveBeenCalled();
    cleanup();
    raf.mockClear();

    window.matchMedia = () => ({
      matches: false,
      media: "",
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
      onchange: null,
      addListener: () => {},
      removeListener: () => {},
    }) as MediaQueryList;
    const again = fakeMount();
    renderView({ mountScene: again.mountScene });
    fireEvent.click(screen.getByRole("button", { name: "Cinematic orbit" }));
    expect(raf).toHaveBeenCalled();
    let hidden = false;
    Object.defineProperty(document, "visibilityState", { configurable: true, get: () => (hidden ? "hidden" : "visible") });
    hidden = true;
    act(() => { document.dispatchEvent(new Event("visibilitychange")); });
    expect(cancel).toHaveBeenCalled();
    raf.mockRestore();
    cancel.mockRestore();
  });

  it("falls back when the canvas reports context loss", () => {
    const { mountScene } = fakeMount();
    renderView({ mountScene });
    const canvas = screen.getByTestId("orion-collaboration-canvas");
    act(() => { canvas.dispatchEvent(new Event("webglcontextlost", { cancelable: true })); });
    expect(screen.getByRole("status").textContent).toMatch(/WebGL context was lost/);
    expect(screen.getByText("Live Workspace Constellation")).toBeTruthy();
  });

  it("opens the timeline on left click and filters on right click, including canvas picks", () => {
    const { mountScene, handle } = fakeMount({ kind: "node", id: "claude" });
    const interaction: OrionInteraction = { agentFilter: null, setAgentFilter: vi.fn(), openMark: vi.fn() };
    renderView({ mountScene, interaction });
    const claude = document.querySelector('[data-mark-id="claude"]') as HTMLElement;
    fireEvent.click(claude);
    expect(interaction.openMark).toHaveBeenCalledWith(expect.objectContaining({ agentId: "claude", kind: "agent" }));
    fireEvent.contextMenu(claude);
    expect(interaction.setAgentFilter).toHaveBeenCalledWith("claude");

    fireEvent.click(screen.getByTestId("orion-collaboration-canvas"));
    expect(handle.pick).toHaveBeenCalled();
    expect(interaction.openMark).toHaveBeenCalledTimes(2);
    fireEvent.contextMenu(screen.getByTestId("orion-collaboration-canvas"));
    expect(interaction.setAgentFilter).toHaveBeenCalledTimes(2);
  });

  it("is on the dashboard switcher and falls back without drawing sample names", async () => {
    render(
      <DashboardOrionTopology
        agents={[
          { id: "claude", display_name: "Claude" },
          { id: "codex", display_name: "Codex" },
        ]}
        metrics={[]}
        budgets={[]}
        tasks={[]}
        messages={[]}
        wakes={[]}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "3D Collaboration" }));
    expect(await screen.findByText(/WebGL is unavailable/)).toBeTruthy();
    expect(screen.getByText("Live Workspace Constellation")).toBeTruthy();
    expect(screen.getByTestId("dashboard-orion-topology").textContent).not.toMatch(/Orion Sample|Marketing/);
    expect(screen.getByText("Claude")).toBeTruthy();
  });
});
