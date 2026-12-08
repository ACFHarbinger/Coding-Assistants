// Qt-free unit tests for the native dashboard Review screen core (#219).
// Mirrors the decision logic ported from dashboard/src/screens/Review.tsx (main).
#include "screens/review/review_model.hpp"

#include <cassert>
#include <iostream>
#include <string>
#include <vector>

using namespace rp::dashboard::review;

namespace {

void test_libraries() {
  const std::vector<std::string> expect = {"packs", "concepts", "ui", "clips", "models", "art_models", "outfits"};
  const auto& order = all_libraries();
  assert(order.size() == expect.size());
  for (size_t i = 0; i < expect.size(); ++i) {
    assert(library_id(order[i]) == expect[i]);
    assert(parse_library(expect[i]) == order[i]);
  }
  assert(!parse_library("nope").has_value());
  assert(is_pack_root(Library::Packs));
  assert(!is_pack_root(Library::Concepts));
  assert(is_shared_root(Library::Outfits));
  assert(!is_shared_root(Library::Clips));
  assert(library_label(Library::Concepts) == "Stills (game/art/concepts)");
  // default_library_for_type ports the web type-tab jumps
  assert(default_library_for_type(TypeFilter::Video, Library::Packs) == Library::Clips);
  assert(default_library_for_type(TypeFilter::Model, Library::ArtModels) == Library::ArtModels);
  assert(default_library_for_type(TypeFilter::Model, Library::Concepts) == Library::Models);
  assert(default_library_for_type(TypeFilter::Image, Library::Clips) == Library::Packs);
  assert(default_library_for_type(TypeFilter::Image, Library::Concepts) == Library::Concepts);
  assert(default_library_for_type(TypeFilter::All, Library::Ui) == Library::Ui);
}

void test_kinds() {
  assert(kind_from_name("a.mp4") == Kind::Video);
  assert(kind_from_name("b.OGV") == Kind::Video);
  assert(kind_from_name("c.webm") == Kind::Video);
  assert(kind_from_name("d.glb") == Kind::Model);
  assert(kind_from_name("e.png") == Kind::Image);
  assert(kind_from_name("noext") == Kind::Image);
}

void test_json_round_trip() {
  const std::string text = R"({"a": [1, 2.5, true, null, "x\ny"], "b": {"c": "é"}, "d": []})";
  JsonValue v;
  assert(json_parse(text, v));
  assert(v.is_object() && v.has("a") && v.has("b") && v.has("d"));
  assert(v.at("a").is_array() && v.at("a").array.size() == 5);
  assert(v.at("a").array[0].as_int() == 1);
  assert(v.at("a").array[1].as_number() == 2.5);
  assert(v.at("a").array[2].as_bool());
  assert(v.at("a").array[3].is_null());
  assert(v.at("a").array[4].as_string() == "x\ny");
  assert(v.at("b").at("c").as_string() == "é");
  JsonValue again;
  assert(json_parse(json_stringify(v), again));
  assert(json_stringify(again) == json_stringify(v));
  // invalid documents fail
  JsonValue bad;
  assert(!json_parse("{\"a\": }", bad));
  assert(!json_parse("[1, 2", bad));
  assert(!json_parse("nul", bad));
  // nesting cap guards against stack exhaustion
  std::string deep(500, '[');
  JsonValue deep_v;
  assert(!json_parse(deep, deep_v));
}

void test_listing_merge() {
  MediaListing a;
  a.root = "concepts";
  a.path = "";
  a.dirs = {"batch-1", "shared"};
  MediaListing b;
  b.root = "concepts";
  b.dirs = {"batch-2", "shared"};
  b.truncated = true;
  MediaFile f;
  f.name = "b.png";
  b.files.push_back(f);
  MediaListing merged = merge_listings({a, b});
  assert((merged.dirs == std::vector<std::string>{"batch-1", "shared", "batch-2"}));
  assert(merged.files.size() == 1);
  assert(merged.truncated);
  // first listing wins root/path
  assert(merged.root == "concepts");
}

void test_verdict_index() {
  const std::string array_body = R"({"verdicts": [
    {"path": "a.png", "verdict": "keep", "note": "n", "watched_all": true, "ts": 7, "score": 3},
    {"path": "b.png", "worktree": "kimi", "verdict": "reject", "note": "", "watched_all": false, "ts": 8, "score": null}
  ]})";
  JsonValue payload;
  assert(json_parse(array_body, payload));
  VerdictIndex index = index_verdicts(payload);
  assert(index.count("a.png") == 1);
  assert(index.at("a.png").verdict == "keep");
  assert(index.at("a.png").watched_all);
  assert(index.at("a.png").has_score && index.at("a.png").score == 3);
  assert(index.count("kimi::b.png") == 1);
  assert(!index.at("kimi::b.png").has_score);
  // bare-map shape also works
  const std::string map_body = R"({"c.png": {"verdict": "maybe", "note": "", "watched_all": false, "ts": 1}})";
  JsonValue map_payload;
  assert(json_parse(map_body, map_payload));
  VerdictIndex map_index = index_verdicts(map_payload);
  assert(map_index.count("c.png") == 1 && map_index.at("c.png").verdict == "maybe");
}

void test_grid_items_and_filter() {
  GridItem img;
  img.library = Library::Concepts;
  img.name = "charlotte_v2.png";
  img.kind = Kind::Image;
  img.rel = "charlotte_v2.png";
  GridItem clip;
  clip.library = Library::Clips;
  clip.name = "idle.mp4";
  clip.kind = Kind::Video;
  clip.rel = "idle.mp4";
  clip.seen = true;
  GridItem pack;
  pack.library = Library::Packs;
  pack.name = "pack1.png";
  pack.rel = "pack1.png";

  VerdictIndex verdicts;
  Verdict v;
  v.verdict = "keep";
  verdicts["charlotte_v2.png"] = v;

  assert(is_reviewed(img, verdicts));
  assert(!is_new_item(img, verdicts));
  assert(!is_reviewed(clip, verdicts));
  assert(!is_new_item(clip, verdicts));  // seen -> not new
  clip.seen = false;
  assert(is_new_item(clip, verdicts));
  assert(!is_new_item(pack, verdicts));  // packs are never "new"
  assert(is_reviewed(pack, verdicts));   // packs count as reviewed

  const std::vector<GridItem> items = {img, clip, pack};
  ItemFilter all;
  assert(filter_items(items, all, verdicts).size() == 3);
  ItemFilter videos;
  videos.type = TypeFilter::Video;
  assert(filter_items(items, videos, verdicts).size() == 1);
  ItemFilter query;
  query.query = "CHARLOTTE";
  assert(filter_items(items, query, verdicts).size() == 1);
  ItemFilter unreviewed;
  unreviewed.unreviewed_only = true;
  const auto left = filter_items(items, unreviewed, verdicts);
  assert(left.size() == 1 && left[0].name == "idle.mp4");  // pack + reviewed image excluded
}

void test_linked_paths() {
  LinkedPath p = parse_linked_path("/concepts/batch-01/hero.png", Library::Packs);
  assert(p.library == Library::Concepts);  // packs fallback still resolves prefixes
  assert(p.rel == "batch-01/hero.png");
  assert(p.dir == "batch-01");
  assert(p.name == "hero.png");
  LinkedPath root = parse_linked_path("clips", Library::Concepts);
  assert(root.library == Library::Clips);
  assert(root.rel.empty());
  LinkedPath plain = parse_linked_path("batch/x.png", Library::Ui);
  assert(plain.library == Library::Ui);
  assert(plain.dir == "batch");
  GridItem item;
  item.library = Library::Ui;
  item.name = "x.png";
  item.rel = "batch/x.png";
  assert(is_linked_item(item, {plain}));
  assert(!is_linked_item(item, {}));
}

void test_folder_tree() {
  assert((breadcrumbs("a/b/c") == std::vector<std::string>{"a", "b", "c"}));
  assert(breadcrumbs("").empty());
  assert(parent_dir("a/b") == "a");
  assert(parent_dir("a").empty());
  assert(join_dir("a", "b") == "a/b");
  assert(join_dir("", "b") == "b");
  assert(sanitize_dir("/a//b/./../c/") == "a/b/c");
  // expansion policy: auto-expand only when the folder has no files of its own
  assert(!should_auto_expand(false, 2, 3));
  assert(should_auto_expand(false, 0, 3));
  assert(should_auto_expand(true, 2, 3));
  assert(!should_auto_expand(true, 2, 0));
  MediaFile sub;
  sub.name = "deep.png";
  const auto prefixed = prefix_subfolder_files({sub}, "batch-01/nested");
  assert(prefixed[0].name == "batch-01/nested/deep.png");
  assert(!expansion_cap_reached(499));
  assert(expansion_cap_reached(500));
}

void test_mark_notice() {
  MarkDirResult result;
  result.folders = 2;
  result.files = 12;
  result.marked = 3;
  assert(format_mark_notice(result, true) == "Marked 3 new of 12 files as read in 2 folders");
  assert(format_mark_notice(result, false) == "Marked 3 new of 12 files as read");
  result.folders = 1;
  assert(format_mark_notice(result, true) == "Marked 3 new of 12 files as read in 1 folder");
}

void test_url_builders() {
  assert(url_encode("a b&c=d") == "a%20b%26c%3Dd");
  assert(url_encode("uni_~.-") == "uni_~.-");
  assert(media_list_url(Library::Concepts, "batch 1", std::nullopt) ==
         "/media/list?root=concepts&dir=batch%201");
  assert(media_list_url(Library::Concepts, "", "kimi") == "/media/list?root=concepts&worktree=kimi");
  assert(media_verdicts_url(Library::Clips, "takes", "kimi") ==
         "/media/verdicts?root=clips&dir=takes&worktree=kimi");
  assert(media_file_url(Library::Ui, "icons/a b.svg", std::nullopt) == "/media/file?root=ui&path=icons%2Fa%20b.svg");
  assert(gallery_image_url("p/hero.png", "kimi", 4) == "/gallery/image?path=p%2Fhero.png&worktree=kimi&v=4");
  assert(gallery_url("", std::nullopt) == "/gallery");
  assert(media_info_url(Library::Models, "m.glb", std::nullopt) == "/media/info?root=models&path=m.glb");
  JsonValue seen;
  assert(json_parse(seen_request_json(Library::Concepts, "a.png", std::nullopt), seen));
  assert(seen.at("root").as_string() == "concepts");
  assert(seen.at("path").as_string() == "a.png");
  assert(!seen.at("worktree").is_string());
  JsonValue seen_dir;
  assert(json_parse(seen_dir_request_json(Library::Clips, "takes", "kimi", false), seen_dir));
  assert(seen_dir.at("root").as_string() == "clips");
  assert(seen_dir.at("dir").as_string() == "takes");
  assert(seen_dir.at("worktree").as_string() == "kimi");
  assert(seen_dir.at("recursive").as_bool() == false);
  JsonValue verdict;
  assert(json_parse(verdict_request_json(Library::Concepts, "a.png", "keep", "nice", true, std::nullopt, 4), verdict));
  assert(!verdict.has("score") || verdict.at("score").as_int() == 4);
  JsonValue no_score;
  assert(json_parse(verdict_request_json(Library::Concepts, "a.png", "reject", "", false, std::nullopt, std::nullopt),
                    no_score));
  assert(!no_score.has("score"));
}

void test_parse_review_nav() {
  ReviewNav nav = parse_review_nav("#/review?library=concepts&type=image&dir=a/b&unreviewed=1");
  assert(nav.route == "review");
  assert(nav.library == Library::Concepts);
  assert(nav.type == TypeFilter::Image);
  assert(nav.dir == "a/b");
  assert(nav.unreviewed_only);
  ReviewNav multi = parse_review_nav("review?paths=a.png,b.png&worktrees=kimi,grok&worktree=cursor");
  assert((multi.paths == std::vector<std::string>{"a.png", "b.png"}));
  assert((multi.worktrees == std::vector<std::string>{"cursor", "kimi", "grok"}));  // getAll("worktree") first, like dashboardHash
  ReviewNav sanitized = parse_review_nav("#/review?dir=..%2Fsecret/./x");
  assert(sanitized.dir == "secret/x");
  ReviewNav unknown = parse_review_nav("#/review?library=nope&type=nope&unreviewed=yes");
  assert(!unknown.library.has_value());
  assert(!unknown.type.has_value());
  assert(unknown.unreviewed_only);
  ReviewNav empty = parse_review_nav("");
  assert(empty.route.empty() && !empty.has_any_param);
}

void test_keyboard_flow() {
  assert(review_action_for_key("Left", true) == ReviewAction::Prev);
  assert(review_action_for_key("Right", true) == ReviewAction::Next);
  assert(!review_action_for_key("Left", false).has_value());  // grid navigation is widget-side
  assert(review_action_for_key("Escape", true) == ReviewAction::Close);
  assert(review_action_for_key("Escape", false) == ReviewAction::Close);
  assert(review_action_for_key("f", true) == ReviewAction::ToggleZoom);
  assert(review_action_for_key("+", true) == ReviewAction::ZoomIn);
  assert(review_action_for_key("=", true) == ReviewAction::ZoomIn);
  assert(review_action_for_key("-", true) == ReviewAction::ZoomOut);
  assert(review_action_for_key("0", false) == ReviewAction::ZoomFit);
  assert(!review_action_for_key("x", true).has_value());
  // F5 reloads the set; it is not a verdict and must not gain a ReviewAction.
  assert(!review_action_for_key("F5", true).has_value());
  assert(!review_action_for_key("F5", false).has_value());
  assert(review_action_for_key("k", true) == ReviewAction::Keep);
  assert(review_action_for_key("m", true) == ReviewAction::Maybe);
  assert(review_action_for_key("r", true) == ReviewAction::Reject);
  assert(!review_action_for_key("k", false).has_value());
  assert(!review_action_for_key("j", true).has_value());
}

void test_position_and_hint() {
  assert(format_review_position(0, 0) == "0 of 0");
  assert(format_review_position(0, 12) == "0 of 12");
  assert(format_review_position(3, 12) == "3 of 12");
  assert(format_review_position(99, 12) == "12 of 12");
  assert(format_review_position(-1, 4) == "0 of 4");
  std::vector<GridItem> items(12);
  for (int i = 0; i < 12; ++i) {
    items[static_cast<size_t>(i)].library = Library::Concepts;
    items[static_cast<size_t>(i)].name = "shot-" + std::to_string(i) + ".png";
  }
  items[0].worktree = "kimi";
  assert(review_selection_index(items, "") == 0);
  assert(review_selection_index(items, "missing") == 0);
  assert(review_selection_index(items, item_key(items[0])) == 1);
  assert(review_selection_index(items, item_key(items[2])) == 3);
  assert(format_review_position(review_selection_index(items, item_key(items[2])),
                                static_cast<int>(items.size())) == "3 of 12");
  const std::string hint = review_keyboard_hint();
  assert(hint.find("Left/Right") != std::string::npos);
  assert(hint.find("K keep") != std::string::npos);
  assert(hint.find("M maybe") != std::string::npos);
  assert(hint.find("R reject") != std::string::npos);
  assert(hint.find("F zoom") != std::string::npos);
  assert(hint.find("+/- zoom") != std::string::npos);
  assert(hint.find("0 fit") != std::string::npos);
  assert(hint.find("Esc close") != std::string::npos);
  assert(hint.find("F5 reload") != std::string::npos);
  assert(hint.find("J ") == std::string::npos);
  assert(hint.find("X ") == std::string::npos);
}

void test_display_helpers() {
  assert(size_text(1500000) == "1.5 MB");
  assert(size_text(42000) == "42 kB");
  assert(size_text(0) == "1 kB");
  assert(extract_seed("hero_seed_1234.png") == "1234");
  assert(extract_seed("hero-seed-42.png") == "42");
  assert(extract_seed("hero.png") == std::nullopt);
  assert(clamp_thumb(10) == kThumbMin);
  assert(clamp_thumb(900) == kThumbMax);
  assert(clamp_thumb(185) == 185);
  GridItem item;
  item.library = Library::Clips;
  item.name = "idle.mp4";
  item.kind = Kind::Video;
  item.size = 42000;
  VerdictIndex verdicts;
  Verdict v;
  v.verdict = "maybe";
  v.watched_all = true;
  verdicts["idle.mp4"] = v;
  const std::string caption = thumbnail_caption(item, verdicts);
  assert(caption.find("idle.mp4") != std::string::npos);
  assert(caption.find("video · 42 kB") != std::string::npos);
  assert(caption.find("maybe · watched") != std::string::npos);
}

void test_struct_parsers() {
  std::string error;
  auto listing = media_listing_from_json(
      R"({"root":"concepts","path":"","dirs":["batch-1"],"files":[{"name":"a.png","kind":"image","size":10,"mtime":5,"has_record":true,"reviewed":true,"seen":false}],"truncated":false})",
      &error);
  assert(listing.has_value());
  assert(listing->dirs.size() == 1);
  assert(listing->files[0].has_record && listing->files[0].reviewed);
  assert(!media_listing_from_json("[1,2]", &error).has_value() && !error.empty());

  auto packs = pack_listing_from_json(
      R"({"path":"","dirs":["p1"],"images":[{"name":"a.png","worktree":"kimi"},"b.png"],"truncated":true})");
  assert(packs.has_value());
  assert(packs->images[0].worktree == "kimi");
  assert(!packs->images[1].worktree.has_value());
  assert(packs->truncated);

  const auto roots = roots_from_json(R"({"roots":[{"id":"concepts","present":true},{"id":"clips","present":false}]})");
  assert(roots.size() == 2 && roots[0].first == "concepts" && roots[0].second && !roots[1].second);

  const UnreviewedCount unreviewed = unreviewed_from_json(R"({"total":7,"by_root":{"concepts":3,"clips":4}})");
  assert(unreviewed.total == 7 && unreviewed.by_root.at("clips") == 4);

  const MarkDirResult marked = mark_dir_result_from_json(R"({"root":"concepts","dir":"b","folders":2,"files":9,"marked":4})");
  assert(marked.marked == 4 && marked.folders == 2 && marked.files == 9);

  long long size = 0;
  JsonValue record;
  assert(media_info_from_json(R"({"size":17,"record":{"fps":16}})", size, record));
  assert(size == 17 && record.at("fps").as_int() == 16);
  assert(media_info_from_json(R"({"size":17,"record":null})", size, record) && record.is_null());

  JsonValue badge_payload;
  assert(json_parse(
      R"({"files":[{"name":"a.png","path":"a.png","tier":"T2","tier_source":"auto","school_flag":true,"warnings":["w"],"manual_fields":["m"]}]})",
      badge_payload));
  const auto badges = index_meta_badges(badge_payload);
  assert(badges.count("a.png") == 1);
  assert(badges.at("a.png").tier == "T2");
  assert(badges.at("a.png").school_flag);
  assert(badges.at("a.png").manual_fields.size() == 1);
}

}  // namespace

void test_verdict_filter() {
  VerdictIndex verdicts;
  std::vector<GridItem> items(4);
  for (size_t i = 0; i < items.size(); ++i) {
    items[i].library = Library::Concepts;
    items[i].name = std::string(1, static_cast<char>('a' + i)) + ".png";
    items[i].rel = items[i].name;
  }
  Verdict keep;
  keep.verdict = "keep";
  Verdict maybe;
  maybe.verdict = "maybe";
  verdicts["b.png"] = keep;
  verdicts["c.png"] = maybe;

  ItemFilter filter;
  filter.verdict = VerdictFilter::Keep;
  assert(filter_items(items, filter, verdicts).size() == 1);
  filter.verdict = VerdictFilter::Reject;
  assert(filter_items(items, filter, verdicts).empty());
  filter.verdict = VerdictFilter::Unrated;
  assert(filter_items(items, filter, verdicts).size() == 2);
  filter.verdict = VerdictFilter::All;
  assert(filter_items(items, filter, verdicts).size() == 4);

  assert(verdict_filter_id(VerdictFilter::Unrated) == "unrated");
  assert(parse_verdict_filter("reject") == VerdictFilter::Reject);
  assert(!parse_verdict_filter("bogus").has_value());
  assert(verdict_filter_label(VerdictFilter::All).find("verdict") != std::string::npos);
  assert(verdict_of(items[0], verdicts) == nullptr);
  assert(verdict_of(items[1], verdicts) != nullptr);
}

void test_tag_filter() {
  std::vector<GridItem> items(2);
  items[0].library = Library::Concepts;
  items[0].name = "a.png";
  items[0].rel = "a.png";
  items[1].library = Library::Concepts;
  items[1].name = "b.png";
  items[1].rel = "b.png";
  ItemMetaText meta;
  meta["a.png"] = {"blue eyes", "long hair"};
  meta["b.png"] = {"smile"};

  ItemFilter filter;
  filter.tag_query = "BLUE";
  const auto hits = filter_items(items, filter, {}, meta);
  assert(hits.size() == 1 && hits[0].name == "a.png");
  filter.tag_query = "smile";
  assert(filter_items(items, filter, {}, meta).size() == 1);
  filter.tag_query = "absent";
  assert(filter_items(items, filter, {}, meta).empty());
  // Without a meta index every item drops out of the filtered set.
  assert(filter_items(items, filter, {}).empty());
}

void test_thumb_helpers() {
  assert(fnv1a64_hex("") == "cbf29ce484222325");
  assert(fnv1a64_hex("abc") == "e71fa2190541574b");
  const std::string key = thumb_cache_key("concepts", "a/b.png", 42, 185);
  assert(key == "concepts|a/b.png|42|185");
  assert(thumb_cache_filename(key).size() == 20);
  assert(thumb_cache_filename(key).substr(16) == ".png");
  assert(thumb_cache_key("concepts", "a/b.png", 43, 185) != key);
}

void test_resolve_media_roots() {
  const std::map<std::string, std::string> env = {{"HOME", "/home/u"},
                                                  {"ROGUE_PLAY_MEDIA_CONCEPTS", "/data/concepts"}};
  const auto roots = resolve_media_roots("/repo", env);
  assert(roots.at("concepts") == "/data/concepts");
  assert(roots.at("clips") == "/repo/temp/renders/clips");
  assert(roots.at("art_models") == "/repo/game/art/models");
  assert(roots.at("packs") == "/repo/game/build/art_samples");
  assert(roots.at("outfits") == "/home/u/.rp-staging/outfit-mining/fullpass");
  const auto bare = resolve_media_roots("/repo", {});
  assert(bare.at("concepts") == "/repo/game/art/concepts");
  assert(bare.at("outfits").empty());
}

void test_meta_text_index() {
  const std::vector<std::string> lines = {
      "not json",
      "{}",
      R"({"root":"concepts","path":"a.png","overrides":{"tags":["smile"],"series":"E2E"}})",
      R"({"root":"concepts","path":"a.png","overrides":{"tags":["frown"]}})",
      R"({"root":"clips","path":"sub/v.mp4","worktree":"wt1","overrides":{"characters":["Hero"]}})",
      R"({"root":"concepts","path":"a.png","overrides":"not-an-object"})",
  };
  const ItemMetaText index = index_meta_text_lines(lines);
  assert(index.size() == 2);
  const auto a = index.find("a.png");
  assert(a != index.end() && a->second.size() == 1);  // newest row wins wholesale
  assert(a->second[0] == "frown");
  assert(index.find("wt1::sub/v.mp4") != index.end());
}

int main() {
  test_libraries();
  test_kinds();
  test_json_round_trip();
  test_listing_merge();
  test_verdict_index();
  test_grid_items_and_filter();
  test_linked_paths();
  test_folder_tree();
  test_mark_notice();
  test_url_builders();
  test_parse_review_nav();
  test_keyboard_flow();
  test_position_and_hint();
  test_display_helpers();
  test_struct_parsers();
  test_verdict_filter();
  test_tag_filter();
  test_thumb_helpers();
  test_resolve_media_roots();
  test_meta_text_index();
  std::cout << "review_core tests OK\n";
  return 0;
}
