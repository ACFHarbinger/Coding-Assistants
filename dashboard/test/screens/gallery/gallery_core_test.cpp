#include "screens/gallery/gallery_core_model.hpp"

#include <cassert>
#include <iostream>
#include <string>

using namespace rp::dashboard::gallery;
using rp::dashboard::json_util::json_parse;

int main() {
    // Hidden & traversal path guards matching control/src/dashboard/review/gallery.py
    assert(is_hidden_gallery_segment("PRIVATE"));
    assert(is_hidden_gallery_segment("reviews"));
    assert(!is_valid_gallery_segment("PRIVATE"));
    assert(!is_valid_gallery_segment("reviews"));
    assert(!is_valid_gallery_segment(".."));
    assert(!is_valid_gallery_segment(".hidden"));
    assert(is_valid_gallery_segment("pack_01"));

    assert(!sanitize_gallery_path("pack_01/PRIVATE/map.json").has_value());
    assert(!sanitize_gallery_path("pack_01/reviews/r1.json").has_value());
    assert(!sanitize_gallery_path("../escape").has_value());
    auto ok_path = sanitize_gallery_path("/pack_01//sheet_2/");
    assert(ok_path.has_value() && *ok_path == "pack_01/sheet_2");
    assert(parent_gallery_path(*ok_path) == "pack_01");

    const auto crumbs = gallery_breadcrumbs("pack_01/sheet_2");
    assert(crumbs.size() == 3 && crumbs[0].label == "Packs" && crumbs[2].path == "pack_01/sheet_2");

    assert(gallery_list_url("pack_01", "art-lab") == "/gallery?dir=pack_01&worktree=art-lab");
    assert(gallery_image_url("pack_01/img_2.png", "art-lab") ==
           "/gallery/image?path=pack_01%2Fimg_2.png&worktree=art-lab");

    // Parse & natural sort + viewer navigation
    JsonValue v;
    assert(json_parse(R"({
      "path": "pack_01",
      "dirs": ["sub_a", "PRIVATE", "reviews", "sub_b"],
      "images": [
        {"name": "sample_10.png", "worktree": "art-lab"},
        {"name": "sample_2.png", "worktree": "art-lab"},
        {"name": "hero_1.jpg", "worktree": "main"}
      ],
      "truncated": false
    })", v));

    const auto listing = parse_gallery_listing(v);
    assert(listing.dirs.size() == 2);  // PRIVATE & reviews stripped
    assert(listing.images.size() == 3);

    GalleryBrowserState browser;
    browser.apply_listing(listing);
    assert(browser.visible_images().size() == 3);
    assert(browser.visible_images()[0].name == "hero_1.jpg");
    assert(browser.visible_images()[1].name == "sample_2.png");
    assert(browser.visible_images()[2].name == "sample_10.png");

    browser.open_index(1);
    assert(browser.current_image()->name == "sample_2.png");
    browser.next_image();
    assert(browser.current_image()->name == "sample_10.png");
    browser.next_image();
    assert(browser.current_image()->name == "hero_1.jpg");
    browser.prev_image();
    assert(browser.current_image()->name == "sample_10.png");

    browser.set_query("sample");
    assert(browser.visible_images().size() == 2);
    assert(browser.image_total() == 3);
    assert(format_showing_count(browser.visible_images().size(), browser.image_total(), "images") ==
           "Showing 2 of 3 images");
    assert(format_showing_count(0, 0, "images") == "Showing 0 of 0 images");
    assert(gallery_empty_sentence(0, false) ==
           "This pack has no images. Open another folder, or press Refresh.");
    assert(gallery_empty_sentence(3, true) ==
           "No images match this filter. Clear the filter to see the rest of the pack.");
    assert(gallery_empty_sentence(3, false).empty());

    const auto short_crumbs = gallery_breadcrumbs("pack_01");
    assert(elide_breadcrumb_label(short_crumbs, 64) == "Packs / pack_01");
    const auto long_crumbs = gallery_breadcrumbs(
        "pack_01/sheet_02/sheet_03/sheet_04/sheet_05/sheet_06/final_art");
    const std::string elided = elide_breadcrumb_label(long_crumbs, 32);
    assert(elided.find("Packs") == 0);
    assert(elided.find("final_art") != std::string::npos);
    assert(elided.find("sheet_04") == std::string::npos);
    assert(elided.find("…") != std::string::npos);
    assert(elided.size() < 80);

    std::cout << "gallery_core_tests: ALL PASSED\n";
    return 0;
}
