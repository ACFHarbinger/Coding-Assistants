//! Write-bridge parser and apply tests.
//!
//! Split from `write_bridge.rs` for the 500-line source cap (#158).

use super::*;

fn action(response: &str) -> WriteAction {
    match parse(response) {
        ParseOutcome::Action(action) => action,
        other => panic!("expected an action, got {other:?}"),
    }
}

#[test]
fn bracket_write_takes_the_interior_and_ignores_the_closer() {
    let action = action("note\n[[WRITE: notes/hello.txt]]\nhello\nworld\n[[/WRITE]]\n");
    assert_eq!(
        action,
        WriteAction::Write {
            path: "notes/hello.txt".into(),
            body: "hello\nworld".into(),
        }
    );
}

#[test]
fn colon_write_requires_a_closer() {
    assert_eq!(
        parse("WRITE: filename.ext means overwrite\n"),
        ParseOutcome::None
    );
    assert_eq!(
        action("WRITE: notes/hello.txt\nhello\n[[/WRITE]]"),
        WriteAction::Write {
            path: "notes/hello.txt".into(),
            body: "hello".into(),
        }
    );
}

#[test]
fn unclosed_bracket_is_malformed_and_does_not_write() {
    match parse("[[WRITE: a.txt]]\nhello\n") {
        ParseOutcome::Malformed(error) => assert!(error.contains("[[/WRITE]]"), "{error}"),
        other => panic!("expected malformed, got {other:?}"),
    }
}

#[test]
fn edit_line_and_range_and_colon_form() {
    assert_eq!(
        action("[[EDIT: src/app.rs | line 3]]\nlet x = 1;\n[[/EDIT]]"),
        WriteAction::Edit {
            path: "src/app.rs".into(),
            start_line: 3,
            end_line: 3,
            body: "let x = 1;".into(),
        }
    );
    assert_eq!(
        action("[[EDIT: src/app.rs | lines 3-5]]\nreplacement\n[[/EDIT]]"),
        WriteAction::Edit {
            path: "src/app.rs".into(),
            start_line: 3,
            end_line: 5,
            body: "replacement".into(),
        }
    );
    assert_eq!(
        action("EDIT: src/app.rs [line 3]\nlet x = 1;\n[[/EDIT]]"),
        WriteAction::Edit {
            path: "src/app.rs".into(),
            start_line: 3,
            end_line: 3,
            body: "let x = 1;".into(),
        }
    );
}

#[test]
fn append_keeps_a_leading_blank_line() {
    assert_eq!(
        action("[[APPEND: a.txt]]\n\nx\n[[/APPEND]]"),
        WriteAction::Append {
            path: "a.txt".into(),
            body: "\nx".into(),
        }
    );
}

#[test]
fn first_block_wins() {
    let action =
        action("[[WRITE: first.txt]]\none\n[[/WRITE]]\n[[WRITE: second.txt]]\ntwo\n[[/WRITE]]");
    assert_eq!(
        action,
        WriteAction::Write {
            path: "first.txt".into(),
            body: "one".into(),
        }
    );
}

#[test]
fn bad_edit_spec_is_malformed() {
    match parse("[[EDIT: file | lines 5-2]]\nx\n[[/EDIT]]") {
        ParseOutcome::Malformed(error) => assert!(error.contains("line"), "{error}"),
        other => panic!("expected malformed, got {other:?}"),
    }
}

#[tokio::test]
async fn apply_writes_observes_and_refuses_escape() {
    let dir = tempfile::tempdir().unwrap();
    let tools = FileTools::new(dir.path().display().to_string());
    let wrote = apply(
        &tools,
        &WriteAction::Write {
            path: "out/hello.txt".into(),
            body: "hello".into(),
        },
    )
    .await;
    assert!(wrote.contains("Observed WRITE out/hello.txt"), "{wrote}");
    assert!(wrote.contains("1|hello"), "{wrote}");
    assert_eq!(
        std::fs::read_to_string(dir.path().join("out/hello.txt")).unwrap(),
        "hello\n"
    );

    tools
        .write_file("src.txt", "one\ntwo\nthree\n")
        .await
        .unwrap();
    let edited = apply(
        &tools,
        &WriteAction::Edit {
            path: "src.txt".into(),
            start_line: 2,
            end_line: 2,
            body: "TWO".into(),
        },
    )
    .await;
    assert!(edited.contains("2|TWO"), "{edited}");
    assert_eq!(
        std::fs::read_to_string(dir.path().join("src.txt")).unwrap(),
        "one\nTWO\nthree\n"
    );

    let refused = apply(
        &tools,
        &WriteAction::Write {
            path: "../escape.txt".into(),
            body: "nope".into(),
        },
    )
    .await;
    assert!(refused.contains("refused"), "{refused}");
    assert!(refused.contains("No file was changed"), "{refused}");
}
