import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { open } from "@tauri-apps/plugin-dialog";
import McpExternalConfigSection from "../McpExternalConfigSection";
import { NATIVE_FILE_DIALOG_NOTE } from "../hiddenPath";
import * as tauriLib from "../../../../lib/tauri";

vi.mock("@tauri-apps/plugin-dialog", () => ({
  open: vi.fn(),
}));

const WORK_DIR = "/tmp/hidden-ws";

function renderSection(onMcpConfigChange = vi.fn(), mcpConfig = "") {
  render(
    <McpExternalConfigSection
      workDir={WORK_DIR}
      mcpConfig={mcpConfig}
      onMcpConfigChange={onMcpConfigChange}
    />
  );
  return onMcpConfigChange;
}

describe("McpExternalConfigSection hidden paths (#215-A)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(window, "alert").mockImplementation(() => {});
    vi.spyOn(tauriLib, "isTauriRuntime").mockReturnValue(true);
  });

  it("shows the typed path field because the portal cannot show dotfiles", () => {
    renderSection();
    expect(screen.getByLabelText("External config path")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Load External Config…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Browse…" })).toBeEnabled();
    expect(screen.getByText(NATIVE_FILE_DIALOG_NOTE)).toBeInTheDocument();
  });

  it("loads a typed path under .agent/ without the native dialog", async () => {
    const invokeSpy = vi.spyOn(tauriLib, "invoke").mockImplementation(async (cmd, args) => {
      if (cmd === "list_agent_config_files") return [];
      if (cmd === "read_file_absolute") {
        expect(args).toEqual({ path: `${WORK_DIR}/.agent/mcp_config.valid.json` });
        return '{"servers":[]}';
      }
      return null;
    });
    const onChange = renderSection();

    const input = screen.getByLabelText("External config path");
    fireEvent.change(input, { target: { value: ".agent/mcp_config.valid.json" } });
    fireEvent.click(screen.getByRole("button", { name: "Load External Config…" }));

    await waitFor(() => {
      expect(onChange).toHaveBeenCalledWith('{"servers":[]}');
    });
    expect(open).not.toHaveBeenCalled();
    expect(input).toHaveValue(".agent/mcp_config.valid.json");
    invokeSpy.mockRestore();
  });

  it("loads a hidden path when Enter is pressed in the path field", async () => {
    vi.spyOn(tauriLib, "invoke").mockImplementation(async (cmd) => {
      if (cmd === "list_agent_config_files") return [];
      if (cmd === "read_file_absolute") return '{"from":"enter"}';
      return null;
    });
    const onChange = renderSection();
    const input = screen.getByLabelText("External config path");
    fireEvent.change(input, { target: { value: "/tmp/ws/.agent/.secret.json" } });
    fireEvent.keyDown(input, { key: "Enter" });

    await waitFor(() => {
      expect(onChange).toHaveBeenCalledWith('{"from":"enter"}');
    });
    expect(tauriLib.invoke).toHaveBeenCalledWith("read_file_absolute", {
      path: "/tmp/ws/.agent/.secret.json",
    });
  });

  it("selects a listed hidden file under .agent/", async () => {
    vi.spyOn(tauriLib, "invoke").mockImplementation(async (cmd, args) => {
      if (cmd === "list_agent_config_files") {
        return [".agent/mcp_config.valid.json", ".agent/.secret.json", ".agent/mcp_config.json"];
      }
      if (cmd === "read_file_absolute") {
        expect(args).toEqual({ path: `${WORK_DIR}/.agent/.secret.json` });
        return '{"hidden":true}';
      }
      return null;
    });
    const onChange = renderSection();

    fireEvent.click(await screen.findByRole("button", { name: "Select .agent/.secret.json" }));
    expect(screen.getByRole("button", { name: "Select .agent/mcp_config.valid.json" })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: ".agent/mcp_config.json" })).toHaveLength(1);

    await waitFor(() => {
      expect(onChange).toHaveBeenCalledWith('{"hidden":true}');
    });
  });

  it("asks Browse to start in .agent and still loads a hidden path the dialog returns", async () => {
    vi.mocked(open).mockResolvedValue(`${WORK_DIR}/.agent/mcp_config.valid.json` as never);
    vi.spyOn(tauriLib, "invoke").mockImplementation(async (cmd) => {
      if (cmd === "list_agent_config_files") return [];
      if (cmd === "read_file_absolute") return '{"picked":true}';
      return null;
    });
    const onChange = renderSection();

    fireEvent.click(screen.getByRole("button", { name: "Browse…" }));

    await waitFor(() => {
      expect(onChange).toHaveBeenCalledWith('{"picked":true}');
    });
    expect(open).toHaveBeenCalledWith(
      expect.objectContaining({
        multiple: false,
        directory: false,
        defaultPath: `${WORK_DIR}/.agent`,
      })
    );
    expect(tauriLib.invoke).toHaveBeenCalledWith("read_file_absolute", {
      path: `${WORK_DIR}/.agent/mcp_config.valid.json`,
    });
    expect(screen.getByLabelText("External config path")).toHaveValue(
      `${WORK_DIR}/.agent/mcp_config.valid.json`
    );
  });

  it("does not read a file when the path field is empty", () => {
    const invokeSpy = vi.spyOn(tauriLib, "invoke").mockResolvedValue([]);
    renderSection();
    fireEvent.click(screen.getByRole("button", { name: "Load External Config…" }));
    expect(invokeSpy).not.toHaveBeenCalledWith("read_file_absolute", expect.anything());
  });
});
