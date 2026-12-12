# Golden fixtures

Recorded from the Rust code for the Python/C++ port (docs/planning/dashboard-migration.md, §7 and lane P1). Each `<area>/` folder is written by Rust tests that call `hub::golden::check_or_record`. Those recorders and the Rust code were deleted in lane R2 (last at commit `fd1d01ee`, where `CA_GOLDEN_RECORD=1 cargo test` re-records them), so these files are fixed inputs now.
