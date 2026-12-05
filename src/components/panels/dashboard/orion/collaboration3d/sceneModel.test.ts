import { describe, expect, it } from "vitest";
import type { TopologyViewContext } from "../topologyTypes";
import { collaborationScene } from "./sceneModel";

function ctx(messages: TopologyViewContext["data"]["messages"]): TopologyViewContext {
  return {
    data: {
      agents: [
        { id: "claude", display_name: "Claude" },
        { id: "codex", display_name: "Codex" },
      ],
      metrics: [],
      budgets: [],
      tasks: [],
      messages,
      wakes: [{ id: "w1", target_agent: "codex", status: "pending", created_at: new Date().toISOString() }],
    },
    allData: {
      agents: [],
      metrics: [],
      budgets: [],
      tasks: [],
      messages: [],
      wakes: [],
    },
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

describe("collaboration scene adapter (#387)", () => {
  it("keeps one node per agent plus the Hub, and one link per pair rather than per message", () => {
    const now = new Date().toISOString();
    const scene = collaborationScene(ctx([
      { id: "m1", from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: now },
      { id: "m2", from_agent: "claude", to_agent: "codex", kind: "message", status: "done", created_at: now },
      { id: "g1", from_agent: "claude", to_agent: "codex", kind: "message", status: "pending", created_at: now, body: "/goal [GOAL] review" },
    ]));
    expect(scene.nodes.map((node) => node.id)).toEqual(["hub", "claude", "codex"]);
    expect(scene.links.map((link) => link.id).sort()).toEqual(["goal:claude->codex", "msg:claude->codex", "wake:codex"].sort());
    const claude = scene.nodes.find((node) => node.id === "claude");
    const hub = scene.nodes.find((node) => node.id === "hub");
    expect(hub?.position).toEqual([0, 0, 0]);
    expect(claude?.position[0]).not.toBe(0);
  });
});
