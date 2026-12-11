#include "screens/media/media_core_model.hpp"

#include <cassert>
#include <iostream>
#include <string>

using namespace rp::dashboard::media;
using rp::dashboard::json_util::json_parse;

int main() {
    // 6 known roots + external outfits allowlist
    assert(all_media_root_ids().size() == 6);
    assert(is_known_media_root("concepts"));
    assert(is_known_media_root("outfits"));
    assert(!is_known_media_root("unknown"));
    assert(is_external_media_root("outfits"));
    assert(!is_external_media_root("concepts"));

    // Path sanitization matching control/src/dashboard/review/media.py
    assert(sanitize_media_path("concepts", "mob-1/pose (2).png").has_value());
    assert(!sanitize_media_path("concepts", "../secret").has_value());
    assert(!sanitize_media_path("concepts", ".hidden/a.png").has_value());
    assert(sanitize_media_path("outfits", "curated/set1").has_value());
    assert(sanitize_media_path("outfits", "batches/b1").has_value());
    assert(!sanitize_media_path("outfits", "raw/private").has_value());

    // Extension classification
    assert(classify_media_extension("idle.mp4") == MediaKind::Video);
    assert(classify_media_extension("sheet.PNG") == MediaKind::Image);
    assert(classify_media_extension("dagger.glb") == MediaKind::Model);
    assert(classify_media_extension("notes.txt") == MediaKind::Other);

    // URL & payload builders
    assert(media_list_url("concepts", "mob-1", "art-lab") ==
           "/media/list?root=concepts&dir=mob-1&worktree=art-lab");
    assert(media_file_url("clips", "a/b.mp4") == "/media/file?root=clips&path=a%2Fb.mp4");
    assert(is_valid_verdict_value("keep") && is_valid_verdict_value("MAYBE") && !is_valid_verdict_value("nope"));

    const JsonValue vp = build_media_verdict_payload("concepts", "mob-1/a.png", "keep", "clean hands", 9, true, "art-lab");
    assert(vp.find("score")->as_int() == 4);  // clamped 0..4
    assert(vp.find("worktree")->as_string() == "art-lab");

    // Listing, verdicts, unreviewed, and filter parsing
    JsonValue list_v;
    assert(json_parse(R"({
      "root": "concepts",
      "path": "mob-1",
      "dirs": ["v2"],
      "files": [
        {"name": "a.png", "kind": "image", "size": 100, "mtime": 10, "has_record": true, "reviewed": false, "seen": false, "worktree": "art-lab"},
        {"name": "b.png", "kind": "image", "size": 200, "mtime": 20, "has_record": false, "reviewed": true, "seen": true, "worktree": "art-lab"},
        {"name": "clip.mp4", "kind": "video", "size": 300, "mtime": 30, "has_record": false, "reviewed": false, "seen": false}
      ],
      "truncated": false
    })", list_v));

    const auto listing = parse_media_listing(list_v);
    assert(listing.files.size() == 3);
    assert(listing.files[0].scoped_key() == "art-lab::mob-1/a.png");
    assert(listing.files[2].scoped_key() == "mob-1/clip.mp4");

    assert(filter_media_files(listing.files, MediaKind::Image, true, "").size() == 1);
    assert(filter_media_files(listing.files, std::nullopt, false, "clip").size() == 1);
    assert(format_showing_count(1, 3, "files") == "Showing 1 of 3 files");
    assert(format_showing_count(0, 0, "files") == "Showing 0 of 0 files");
    assert(media_empty_sentence(0, false) ==
           "This folder has no files. Open another folder, or press Refresh.");
    assert(media_empty_sentence(3, true) ==
           "No files match this filter. Clear the filter to see the rest of the folder.");
    assert(media_empty_sentence(3, false).empty());
    assert(media_path_label("concepts", "") == "concepts /");
    assert(media_path_label("concepts", "mob-1") == "concepts / mob-1");
    const std::string path_elided = elide_media_path("concepts", "a/b/c/d/e/final_pose", 28);
    assert(path_elided.find("concepts") == 0);
    assert(path_elided.find("final_pose") != std::string::npos);
    assert(path_elided.find("/c/") == std::string::npos);
    assert(path_elided.find("…") != std::string::npos);

    JsonValue unrev_v;
    assert(json_parse(R"({"counts":{"concepts":3,"clips":1}})", unrev_v));
    const auto counts = parse_media_unreviewed(unrev_v);
    assert(counts.at("concepts") == 3 && counts.at("clips") == 1);

    JsonValue sd_v;
    assert(json_parse(R"({"files":4,"folders":2,"marked":3})", sd_v));
    const auto sd = parse_media_seen_dir(sd_v);
    assert(sd.files == 4 && sd.folders == 2 && sd.marked == 3);

    std::cout << "media_core_tests: ALL PASSED\n";
    return 0;
}
