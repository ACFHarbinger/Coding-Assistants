#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    drop_snap_webkit_env();
    rogue_play_desk_lib::run();
}

fn snap_library_path(path: &str) -> bool {
    path.contains("/snap/") || path.contains("/snapd/")
}

fn without_snap_entries(value: &str) -> String {
    value
        .split(':')
        .filter(|part| !part.is_empty() && !snap_library_path(part))
        .collect::<Vec<_>>()
        .join(":")
}

fn drop_snap_webkit_env() {
    for key in [
        "GIO_MODULE_DIR",
        "GTK_EXE_PREFIX",
        "GTK_IM_MODULE_FILE",
        "GDK_PIXBUF_MODULE_FILE",
        "GDK_PIXBUF_MODULEDIR",
        "GSETTINGS_SCHEMA_DIR",
    ] {
        if std::env::var(key)
            .ok()
            .is_some_and(|value| snap_library_path(&value))
        {
            // SAFETY: called once from main, before GTK reads the environment.
            unsafe { std::env::remove_var(key) }
        }
    }
    for key in ["GTK_PATH", "LD_LIBRARY_PATH"] {
        let Ok(value) = std::env::var(key) else {
            continue;
        };
        let cleaned = without_snap_entries(&value);
        // SAFETY: called once from main, before GTK reads the environment.
        unsafe {
            if cleaned.is_empty() {
                std::env::remove_var(key);
            } else if cleaned != value {
                std::env::set_var(key, cleaned);
            }
        }
    }
    unsafe { std::env::remove_var("GTK_MODULES") }
}

#[cfg(test)]
mod tests {
    use super::without_snap_entries;

    #[test]
    fn drops_snap_library_entries() {
        assert_eq!(
            without_snap_entries("/snap/core20/current/lib:/usr/lib:/home/pk/snap/code/common"),
            "/usr/lib"
        );
    }
}
