import { describe, expect, it } from "vitest";
import {
  NATIVE_FILE_DIALOG_LIMITS,
  agentConfigDefaultPath,
  pathHasHiddenSegment,
  resolveExternalConfigPath,
} from "../hiddenPath";

describe("hidden config paths (#215-A)", () => {
  it("records that the native portal cannot show dotfiles or take a theme", () => {
    expect(NATIVE_FILE_DIALOG_LIMITS.canShowHiddenFiles).toBe(false);
    expect(NATIVE_FILE_DIALOG_LIMITS.canRequestDesktopTheme).toBe(false);
  });

  it("treats .agent and other dot segments as hidden", () => {
    expect(pathHasHiddenSegment(".agent/mcp_config.valid.json")).toBe(true);
    expect(pathHasHiddenSegment("/ws/.agent/mcp_config.valid.json")).toBe(true);
    expect(pathHasHiddenSegment("/home/user/.hidden-repo")).toBe(true);
    expect(pathHasHiddenSegment(".agent/.secret.json")).toBe(true);
    expect(pathHasHiddenSegment("/ws/mcp_config.json")).toBe(false);
    expect(pathHasHiddenSegment(".")).toBe(false);
    expect(pathHasHiddenSegment("..")).toBe(false);
    expect(pathHasHiddenSegment("")).toBe(false);
    expect(pathHasHiddenSegment("foo/../visible.json")).toBe(false);
  });

  it("joins workspace-relative hidden paths and leaves absolute paths alone", () => {
    expect(resolveExternalConfigPath(".agent/mcp_config.valid.json", "/ws")).toBe(
      "/ws/.agent/mcp_config.valid.json"
    );
    expect(resolveExternalConfigPath(".agent/mcp_config.valid.json", "/ws/")).toBe(
      "/ws/.agent/mcp_config.valid.json"
    );
    expect(resolveExternalConfigPath("/tmp/ws/.agent/mcp_config.valid.json", "/other")).toBe(
      "/tmp/ws/.agent/mcp_config.valid.json"
    );
    expect(resolveExternalConfigPath("~/.agent/mcp_config.valid.json", "/ws")).toBe(
      "~/.agent/mcp_config.valid.json"
    );
    expect(resolveExternalConfigPath("C:\\repo\\.agent\\mcp.json", "/ws")).toBe(
      "C:\\repo\\.agent\\mcp.json"
    );
    expect(resolveExternalConfigPath("  .agent/mcp.json  ", "/ws")).toBe("/ws/.agent/mcp.json");
    expect(resolveExternalConfigPath("", "/ws")).toBe("");
    expect(resolveExternalConfigPath(".agent/mcp.json", "  ")).toBe(".agent/mcp.json");
  });

  it("points the native dialog at the workspace .agent directory", () => {
    expect(agentConfigDefaultPath("/ws")).toBe("/ws/.agent");
    expect(agentConfigDefaultPath("/ws/")).toBe("/ws/.agent");
    expect(agentConfigDefaultPath("  ")).toBeUndefined();
  });
});
