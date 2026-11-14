/// Loopback control API. The shell does not open any other host.
const CONTROL_HOST: &str = "127.0.0.1";
const CONTROL_PORT: u16 = 8877;
const CONTROL_URL: &str = "http://127.0.0.1:8877";

use std::process::Child as Proc;
use std::sync::{Arc, Mutex};

/// Handle for the control API process when this shell spawned it. Empty if 8877 was already up.
type SpawnedControlApi = Arc<Mutex<Option<Proc>>>;

#[tauri::command]
fn control_url() -> &'static str {
    CONTROL_URL
}

fn repo_root() -> std::path::PathBuf {
    let root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..");
    std::fs::canonicalize(&root).unwrap_or(root)
}

fn control_api_accepting() -> bool {
    let addr = std::net::SocketAddr::from((std::net::Ipv4Addr::LOCALHOST, CONTROL_PORT));
    std::net::TcpStream::connect_timeout(&addr, std::time::Duration::from_millis(200)).is_ok()
}

fn spawn_control_api(repo: &std::path::Path) -> std::io::Result<Proc> {
    let port = CONTROL_PORT.to_string();
    std::process::Command::new("python3")
        .args(["-m", "src.main", "serve", "--host", CONTROL_HOST, "--port"])
        .arg(&port)
        .env("PYTHONPATH", repo.join("control"))
        .current_dir(repo)
        .spawn()
}

fn start_control_api(slot: &SpawnedControlApi) {
    if control_api_accepting() {
        return;
    }
    match spawn_control_api(&repo_root()) {
        Ok(proc) => {
            *slot.lock().unwrap_or_else(|err| err.into_inner()) = Some(proc);
            for _ in 0..30 {
                if control_api_accepting() {
                    break;
                }
                std::thread::sleep(std::time::Duration::from_millis(100));
            }
        }
        Err(err) => {
            eprintln!("control API failed to start: {err}");
        }
    }
}

fn stop_control_api(slot: &SpawnedControlApi) {
    let mut guard = slot.lock().unwrap_or_else(|err| err.into_inner());
    let Some(mut proc) = guard.take() else {
        return;
    };
    let _ = proc.kill();
    let _ = proc.wait();
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let spawned: SpawnedControlApi = Arc::new(Mutex::new(None));
    start_control_api(&spawned);
    let spawned_for_exit = Arc::clone(&spawned);

    let app = tauri::Builder::default()
        .manage(spawned)
        .invoke_handler(tauri::generate_handler![control_url])
        .build(tauri::generate_context!())
        .unwrap_or_else(|err| {
            stop_control_api(&spawned_for_exit);
            panic!("error while running the Rogue Play desk: {err}");
        });

    app.run(move |_app, event| {
        if matches!(
            event,
            tauri::RunEvent::ExitRequested { .. } | tauri::RunEvent::Exit
        ) {
            stop_control_api(&spawned_for_exit);
        }
    });
}
