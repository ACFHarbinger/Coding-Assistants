use super::keymap::handle_key;
pub use super::keymap::is_ascii_terminal;
use super::state::AppState;
use super::ui::draw_ui;
use crate::control::{Control, HttpControl};
use crate::model::HubReadModel;
use crate::options::TuiOptions;
use crate::terminal::{init_terminal, restore_terminal};
use anyhow::{bail, Result};
use crossterm::event::{self, Event};
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

/// Main entrypoint for running the `ca tui` application loop against the CA
/// control named by `CA_CONTROL_URL` / `CA_CONTROL_TOKEN`.
pub fn run(options: TuiOptions) -> Result<()> {
    run_with_control(options, Arc::new(HttpControl::from_env()))
}

/// Run the application loop against a given control.
pub fn run_with_control(options: TuiOptions, control: Arc<dyn Control>) -> Result<()> {
    if options.set_as_default_workspace_settings && options.workspace.is_none() {
        bail!(
            "--set-as-default-workspace-settings requires an explicit --workspace <path> selector"
        );
    }
    if options.set_as_default_session_settings && options.session.is_none() {
        bail!("--set-as-default-session-settings requires an explicit --session <id> selector");
    }

    persist_requested_defaults(&options, control.as_ref())?;
    let (mut app, _) = prepare_app(&options, control);
    let mut terminal = init_terminal()?;

    let loop_result = run_loop(&mut terminal, &mut app);

    // Always restore terminal regardless of exit outcome
    restore_terminal(terminal)?;

    loop_result
}

/// Build the start-up state without a terminal: resolve the data directory,
/// workspace and session, and take the first read. The flag is true when the
/// first read failed (the app then starts empty and says so).
pub fn prepare_app(options: &TuiOptions, control: Arc<dyn Control>) -> (AppState, bool) {
    let home_dir = options
        .home
        .clone()
        .or_else(|| control.data_dir().ok().map(PathBuf::from))
        .unwrap_or_else(default_home_dir);

    let ws_str_opt = options.workspace.as_ref().map(|p| p.display().to_string());
    let effective = control
        .effective_settings(ws_str_opt.as_deref())
        .unwrap_or_default();

    let workspace_path = options
        .workspace
        .clone()
        .or_else(|| effective.default_workspace.as_ref().map(PathBuf::from))
        .or_else(|| std::env::current_dir().ok());

    let session_id = options
        .session
        .clone()
        .or_else(|| effective.default_session.clone())
        .or_else(|| Some("general".to_string()));

    let initial_read = HubReadModel::load(
        control.as_ref(),
        workspace_path.as_deref(),
        session_id.as_deref(),
    );
    let (read_model, initial_read_failed) = match initial_read {
        Ok(model) => (model, false),
        Err(_) => (HubReadModel::empty(effective.clone()), true),
    };

    let mut app = AppState::new(options, control, home_dir, &effective, read_model);
    if initial_read_failed {
        app.status_message = String::from("Hub data is temporarily unavailable; press r to retry.");
    }
    (app, initial_read_failed)
}

fn default_home_dir() -> PathBuf {
    if let Ok(ca_home) = std::env::var("CA_HOME") {
        PathBuf::from(ca_home)
    } else {
        let home = std::env::var("HOME").unwrap_or_else(|_| ".".to_string());
        PathBuf::from(home).join(".coding-assistants")
    }
}

/// Persist only the explicit `--set-as-default-…-settings` requests. Plain
/// `--workspace` and `--session` selectors remain invocation-only. Control
/// writes `settings.toml` and its audit row; this runs before the terminal
/// opens, so it is testable on its own.
pub fn persist_requested_defaults(options: &TuiOptions, control: &dyn Control) -> Result<()> {
    let workspace = options
        .workspace
        .as_ref()
        .map(|path| path.display().to_string());

    if options.set_as_default_workspace_settings {
        let workspace = workspace.as_deref().ok_or_else(|| {
            anyhow::anyhow!("--set-as-default-workspace-settings requires --workspace")
        })?;
        control.set_default_workspace(Some(workspace))?;
    }

    if options.set_as_default_session_settings {
        let session = options.session.as_deref().ok_or_else(|| {
            anyhow::anyhow!("--set-as-default-session-settings requires --session")
        })?;
        control.set_default_session(workspace.as_deref(), Some(session))?;
    }
    Ok(())
}

fn run_loop(terminal: &mut crate::terminal::TuiTerminal, app: &mut AppState) -> Result<()> {
    while !app.should_quit {
        // Drain any output from background harness processes
        app.harnesses.drain_all();

        terminal.draw(|frame| draw_ui(frame, app))?;

        if event::poll(Duration::from_millis(100))? {
            match event::read()? {
                Event::Key(key) => {
                    handle_key(app, key);
                }
                Event::Resize(cols, rows) => {
                    for pane in &app.harnesses.panes {
                        pane.resize(rows, cols);
                    }
                }
                _ => {}
            }
        }

        // T7: Periodic check (~1s) for concurrent modifications to settings.toml
        if app.tick.is_multiple_of(10)
            && !app.conflict.is_conflict_active
            && app.conflict.is_stale(&app.home_dir)
        {
            app.conflict.record_conflict(
                "settings.toml was modified by another instance or desktop. Press [r] to Refresh & retry.".to_string(),
            );
        }

        // Advances the idle splash's animated gradient sweep and spinner
        // glyph once per loop iteration (~every 100ms, bounded by the
        // event::poll timeout above), independent of whether an event fired.
        app.tick = app.tick.wrapping_add(1);
    }
    Ok(())
}
