/**
 * xdg-desktop-portal FileChooser, which backs Tauri `open()` on Linux, has no
 * D-Bus option to reveal dotfiles and no option to request a color scheme.
 * The portal process paints the dialog, so this app cannot make it show
 * `.agent/` or follow the desktop dark theme. Callers keep a typed path.
 */
export const NATIVE_FILE_DIALOG_LIMITS = {
  canShowHiddenFiles: false,
  canRequestDesktopTheme: false,
} as const;

export const NATIVE_FILE_DIALOG_NOTE =
  "The system file dialog hides names that start with a dot, including .agent/, and cannot be asked to match the desktop dark theme. Type the path to open it in the app.";

/** A segment is hidden when it is a dotfile name, not `.` or `..`. */
export function pathHasHiddenSegment(path: string): boolean {
  return path.replace(/\\/g, "/").split("/").some((segment) => {
    return segment !== "" && segment !== "." && segment !== ".." && segment.startsWith(".");
  });
}

/**
 * Absolute paths, `~`, and Windows drive paths stay as typed so the backend
 * can expand `~`. Anything else is joined onto the workspace root.
 */
export function resolveExternalConfigPath(input: string, workDir: string): string {
  const trimmed = input.trim();
  if (!trimmed) return "";
  const isAbsolute =
    trimmed.startsWith("/") ||
    trimmed.startsWith("~") ||
    /^[a-zA-Z]:[/\\]/.test(trimmed);
  if (isAbsolute || !workDir.trim()) return trimmed;
  const base = workDir.trim().replace(/\/+$/, "");
  const relative = trimmed.replace(/^\/+/, "");
  return `${base}/${relative}`;
}

/** Best-effort folder for the native dialog. The portal may still hide it. */
export function agentConfigDefaultPath(workDir: string): string | undefined {
  const trimmed = workDir.trim().replace(/\/+$/, "");
  if (!trimmed) return undefined;
  return `${trimmed}/.agent`;
}
