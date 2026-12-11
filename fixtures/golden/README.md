# Golden fixtures

Recorded from the Rust code for the Python/C++ port (docs/planning/dashboard-migration.md, §7 and lane P1). Each `<area>/` folder is written by Rust tests that call `hub::golden::check_or_record`. Re-record with `CA_GOLDEN_RECORD=1 cargo test`; without that variable the same tests check that Rust still matches these files.
