//! Harness names and their CLI executables, for the TUI's own PTY panes.
//! Mirrors `hub::HarnessId` (`as_str`, `executable`) so the launcher list and
//! pane titles stay the same without linking the hub.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum HarnessId {
    Grok,
    Chat,
    Claude,
    Gemini,
    OpenCode,
    DeepSeek,
    Vibe,
    Muse,
    Cursor,
    Qwen,
    Kimi,
    Hermes,
}

impl HarnessId {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Grok => "grok",
            Self::Chat => "chat",
            Self::Claude => "claude",
            Self::Gemini => "gemini",
            Self::OpenCode => "opencode",
            Self::DeepSeek => "deepseek",
            Self::Vibe => "vibe",
            Self::Muse => "muse",
            Self::Cursor => "cursor",
            Self::Qwen => "qwen",
            Self::Kimi => "kimi",
            Self::Hermes => "hermes",
        }
    }

    /// The program name looked up on `PATH` for an owned pane.
    pub fn executable(self) -> &'static str {
        match self {
            Self::Grok => "grok",
            Self::Chat => "codex",
            Self::Claude => "claude",
            Self::Gemini => "agy",
            Self::OpenCode => "opencode",
            Self::DeepSeek => "dsh",
            Self::Vibe => "vibe",
            Self::Muse => "muse",
            Self::Cursor => "agent",
            Self::Qwen => "qwen",
            Self::Kimi => "kimi",
            Self::Hermes => "hermes",
        }
    }

    /// Official DeepSeek `dsh` is a local web app; the TUI cannot embed it.
    pub fn is_web_app(self) -> bool {
        matches!(self, Self::DeepSeek)
    }
}
