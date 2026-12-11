//! `ca-tui`: the binary Python `ca tui` runs (`$CA_TUI_BIN`, else `ca-tui` on `PATH`).
//! Until lane R2 the Rust `ca` linked this crate and called `tui::run` itself.

use std::process::ExitCode;

fn main() -> ExitCode {
    match tui::TuiOptions::from_args(std::env::args_os().skip(1)) {
        Ok(Some(options)) => match tui::run(options) {
            Ok(()) => ExitCode::SUCCESS,
            Err(err) => {
                eprintln!("Error: {err:#}");
                ExitCode::FAILURE
            }
        },
        Ok(None) => {
            print!("{}", tui::options::USAGE);
            ExitCode::SUCCESS
        }
        Err(message) => {
            eprintln!("error: {message}\n\n{}", tui::options::USAGE);
            ExitCode::from(2)
        }
    }
}
