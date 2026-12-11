//! `crates/tui` — Ratatui TUI client library for Coding-Assistants (U7).
//!
//! The TUI is an HTTP client of CA control (plan Q4): it reads and writes hub
//! data and settings through [`control::Control`], never through the hub crate.

pub mod app;
pub mod control;
pub mod harness;
pub mod model;
pub mod options;
pub mod terminal;
pub mod theme;

pub use app::{run, run_with_control};
pub use control::{Control, ControlConfig, ControlError, HttpControl};
pub use harness::HarnessId;
pub use model::HubReadModel;
pub use options::TuiOptions;
pub use theme::{Theme, ThemeName};
