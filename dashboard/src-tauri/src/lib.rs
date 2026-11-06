/// Loopback control API. The shell does not open any other host.
const CONTROL_URL: &str = "http://127.0.0.1:8877";

#[tauri::command]
fn control_url() -> &'static str {
    CONTROL_URL
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![control_url])
        .run(tauri::generate_context!())
        .expect("error while running the Rogue Play desk");
}
