//! `ca tui` main application runner and Ratatui rendering engine.

mod ambient;
pub mod approvals;
pub mod composer;
pub mod conflict_ops;
pub mod danger_ops;
pub mod keymap;
pub mod memory_ops;
pub mod pane_ops;
pub mod recovery_ops;
pub mod runner;
pub mod session_ops;
pub mod settings_ops;
pub mod state;
pub mod ui;
pub mod views;
pub mod vt_parser;

pub use runner::{persist_requested_defaults, prepare_app, run, run_with_control};
pub use state::{AppState, TabIndex};
pub use ui::draw_ui;
