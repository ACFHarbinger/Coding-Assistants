import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { writeFileSync } from "node:fs";
import { it, vi } from "vitest";
import { DashboardOrionTopology } from "../components/panels/dashboard/DashboardOrionTopology";

vi.mock("../lib/tauri", () => ({
  invoke: (cmd: string) => Promise.resolve(cmd === "hub_get_activity_view" ? [ITEM] : []),
  isTauriRuntime: () => true,
}));
const ago = (m: number) => new Date(Date.now() - m * 60_000).toISOString();
const ITEM = {
  id: "t1", kind: "task", title: "Wire charts", status: "running", started_at: ago(60), updated_at: ago(5), agents: ["claude", "codex"],
  commands: [
    { cmdline: ["npm", "test"], raw: "npm test", observed_at: ago(5), attribution: "claude", source: "audit" },
    { cmdline: ["npm", "run", "build"], raw: "npm run build", observed_at: ago(9), attribution: "claude", source: "audit" },
    { cmdline: ["cargo", "build"], raw: "cargo build", observed_at: ago(6), attribution: "codex", source: "audit" },
    { cmdline: ["ls"], raw: "ls", observed_at: ago(7), attribution: null, source: "capture" },
  ],
  files: [
    { path: "src/a.ts", operation: "file.write", observed_at: ago(8), status: "allowed" },
    { path: "src/b.ts", operation: "file.write", observed_at: ago(18), status: "allowed" },
  ],
  message_count: 3, capture_count: 0,
};
const OUT = "/tmp/claude-1000/-home-pkhunter-Repositories-Repo-Coding-Assistants/93ddbb34-ac1e-4445-82d5-e5acae4bdc7d/scratchpad/hubviz383-d47-9/";
const dump = (name: string) => writeFileSync(OUT + name, `<!DOCTYPE html><html><body style="background:#090e1a;color:#f8fafc;font-family:sans-serif;width:860px;margin:16px">${document.body.innerHTML}</body></html>`);

it("dumps", async () => {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const msgs = [] as any[];
  for (let i = 0; i < 9; i++) msgs.push({ id: `a${i}`, from_agent: "human", to_agent: "claude", kind: "message", status: "done", created_at: ago(10 + i), body: `ask ${i}`, task_id: i < 3 ? "t1" : null });
  for (let i = 0; i < 4; i++) msgs.push({ id: `b${i}`, from_agent: "human", to_agent: "codex", kind: "message", status: "done", created_at: ago(30 + i), body: `review ${i}`, task_id: "t1" });
  msgs.push({ id: "g1", from_agent: "human", to_agent: "claude", kind: "message", status: "pending", created_at: ago(20), body: "/goal [GOAL] ship ribbons" });
  msgs.push({ id: "g2", from_agent: "human", to_agent: "gemini", kind: "message", status: "pending", created_at: ago(40), body: "/goal [GOAL] research" });
  msgs.push({ id: "k1", from_agent: "human", to_agent: "kimi", kind: "message", status: "done", created_at: ago(50), body: "hello kimi" });
  msgs.push({ id: "c1", from_agent: "claude", to_agent: "codex", kind: "handoff", status: "pending", created_at: ago(15), body: "take over", task_id: "t1" });
  const wakes = [
    { id: "w1", target_agent: "claude", status: "delivered", created_at: ago(11), reason: "tagged send: wire", message_id: "a1" },
    { id: "w2", target_agent: "codex", status: "pending", created_at: ago(25), reason: "task t1 stage 1", message_id: null },
    { id: "w3", target_agent: "codex", status: "pending", created_at: ago(31), reason: "tagged send", message_id: "b1" },
  ];
  render(<DashboardOrionTopology
    agents={[{ id: "claude", display_name: "Claude" }, { id: "codex", display_name: "Codex" }, { id: "kimi", display_name: "Kimi" }, { id: "gemini", display_name: "Gemini" }, { id: "grok", display_name: "Grok" }]}
    metrics={[]} budgets={[]} tasks={[{ id: "t1", title: "Wire charts", status: "running", updated_at: ago(5) }]} messages={msgs} wakes={wakes} />);
  fireEvent.click(screen.getByRole("button", { name: "Ribbon Flow" }));
  dump("fan.html");
  fireEvent.mouseEnter(screen.getAllByTestId("ribbon")[0]);
  dump("fan-hover.html");
  fireEvent.mouseLeave(screen.getAllByTestId("ribbon")[0]);
  fireEvent.click(screen.getByRole("button", { name: "Bowtie" }));
  await waitFor(() => {
    if (!screen.getAllByTestId("ribbon").some((r) => r.getAttribute("data-ribbon-side") === "right")) throw new Error("wait");
  });
  dump("bowtie.html");
  const right = screen.getAllByTestId("ribbon").filter((r) => r.getAttribute("data-ribbon-side") === "right");
  fireEvent.mouseEnter(right[0]);
  dump("bowtie-hover.html");
});
