//! In-app listing of config files under a workspace `.agent/` directory.
//!
//! The Linux file dialog is an xdg-desktop-portal FileChooser. That interface
//! has no option to reveal dotfiles and no option to request a color scheme,
//! so the desktop UI cannot ask the portal to show `.agent/` or to follow the
//! dark theme. This list is how the app offers those files without the portal.

use std::path::Path;

/// JSON files directly inside `{work_dir}/.agent`, including names that start
/// with `.`. Paths are workspace-relative (`.agent/mcp_config.valid.json`).
/// A missing `.agent/` directory is an empty list so the typed path still works.
pub fn list_agent_config_files(work_dir: &str) -> Result<Vec<String>, String> {
    let trimmed = work_dir.trim();
    if trimmed.is_empty() {
        return Err("Workspace path cannot be empty".to_string());
    }

    let work_path = Path::new(trimmed);
    if !work_path.is_absolute() {
        return Err("Workspace root must be an absolute path".to_string());
    }

    let agent_dir = work_path.join(".agent");
    if !agent_dir.exists() {
        return Ok(Vec::new());
    }
    if !agent_dir.is_dir() {
        return Err(".agent exists but is not a directory".to_string());
    }

    let entries = std::fs::read_dir(&agent_dir).map_err(|error| error.to_string())?;
    let mut out = Vec::new();
    for entry in entries {
        let entry = entry.map_err(|error| error.to_string())?;
        let file_name = entry.file_name();
        let Some(name) = file_name.to_str() else {
            continue;
        };
        if name == "." || name == ".." || !name.to_ascii_lowercase().ends_with(".json") {
            continue;
        }
        if !entry.path().is_file() {
            continue;
        }
        out.push(format!(".agent/{name}"));
    }
    out.sort();
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::list_agent_config_files;
    use std::fs;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn scratch_dir(label: &str) -> std::path::PathBuf {
        let stamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("time")
            .as_nanos();
        std::env::temp_dir().join(format!("ca-hidden-path-{label}-{stamp}"))
    }

    #[test]
    fn lists_json_under_dot_agent_including_hidden_names() {
        let root = scratch_dir("list").join(".hidden-ws");
        fs::create_dir_all(root.join(".agent/prompts")).unwrap();
        fs::write(root.join(".agent/mcp_config.valid.json"), "{}").unwrap();
        fs::write(root.join(".agent/.secret.json"), "{}").unwrap();
        fs::write(root.join(".agent/notes.txt"), "not json").unwrap();
        fs::write(root.join(".agent/prompts/nested.json"), "{}").unwrap();
        fs::create_dir_all(root.join(".agent/folder.json")).unwrap();

        let listed = list_agent_config_files(root.to_str().unwrap());
        let _ = fs::remove_dir_all(root.parent().unwrap());

        assert_eq!(
            listed.unwrap(),
            vec![
                ".agent/.secret.json".to_string(),
                ".agent/mcp_config.valid.json".to_string(),
            ]
        );
    }

    #[test]
    fn missing_agent_dir_is_empty_and_bad_paths_error() {
        let root = scratch_dir("missing");
        fs::create_dir_all(&root).unwrap();
        let missing = list_agent_config_files(root.to_str().unwrap());
        let _ = fs::remove_dir_all(&root);

        assert_eq!(missing.unwrap(), Vec::<String>::new());
        assert!(list_agent_config_files("")
            .unwrap_err()
            .contains("cannot be empty"));
        assert!(list_agent_config_files("relative/ws")
            .unwrap_err()
            .contains("absolute"));
    }

    #[test]
    fn agent_path_that_is_a_file_errors() {
        let root = scratch_dir("file");
        fs::create_dir_all(&root).unwrap();
        fs::write(root.join(".agent"), "not a directory").unwrap();
        let error = list_agent_config_files(root.to_str().unwrap());
        let _ = fs::remove_dir_all(&root);
        assert!(error.unwrap_err().contains("not a directory"));
    }
}
