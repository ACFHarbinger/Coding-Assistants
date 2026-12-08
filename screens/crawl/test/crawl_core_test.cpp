// Qt-free ctest for the Crawl screen core (#230).

#include <cstdlib>
#include <iostream>
#include <string>

#include "../crawl_model.hpp"
#include "dashboard/core/json/json_lite.hpp"
#include "../../common/query_chips.hpp"
#include "../../common/query_desk.hpp"

using namespace rp::dashboard::crawl;
using rp::dashboard::json_lite::Value;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main() {
  // split_tags
  const auto tags = split_tags("a, b  c,d");
  expect(tags.size() == 4 && tags[0] == "a" && tags[3] == "d", "split_tags");
  expect(split_tags("").empty(), "split_tags empty");

  // query round-trip
  TagQueryDraft q = empty_query_draft();
  q.include = {"1girl", "solo"};
  q.exclude = {"lowres"};
  q.rating = "s";
  const Value j = query_to_json(q);
  TagQueryDraft back;
  expect(query_from_json(j, back), "query round-trip");
  expect(back.include.size() == 2 && back.exclude.size() == 1, "query lists");
  expect(back.rating && *back.rating == "s", "query rating");
  expect(!back.min_site_score, "unset min_site_score stays null");
  const Value empty = query_to_json(empty_query_draft());
  expect(empty.find("rating")->is_null() && empty.find("include")->is_array(), "empty draft shape");

  // enqueue payload: dry-run -> confirm=false; live -> confirm=true
  const Value dry = build_enqueue_payload("danbooru", q, true);
  expect(dry.string_or("kind") == "crawl", "kind");
  expect(dry.find("confirm")->bool_val == false, "dry-run confirm false");
  const auto* payload = dry.find("payload");
  expect(payload && payload->bool_or("dry_run") == true, "payload dry_run");
  expect(payload->find("query")->find("include")->arr_val.size() == 2, "payload query");
  const Value live = build_enqueue_payload("danbooru", q, false);
  expect(live.find("confirm")->bool_val == true, "live confirm true");

  // session role
  Value session;
  expect(rp::dashboard::json_lite::parse(R"({"role": "partner"})", session), "parse session");
  expect(parse_session_role(session) == DashboardRole::Partner, "partner role");
  expect(parse_session_role(session, DashboardRole::Overseer) == DashboardRole::Partner, "partner kept");
  Value empty_session;
  expect(rp::dashboard::json_lite::parse("{}", empty_session), "parse empty session");
  expect(parse_session_role(empty_session) == DashboardRole::Overseer, "default overseer");

  // Locked chips (#59): permanent badges and locked flags cannot be removed,
  // even when a payload sets removable=true. Partners are read-only.
  using rp::dashboard::query_chips::ChipView;
  namespace chips = rp::dashboard::query_chips;
  auto make = [](const char* tag, const char* badge, bool locked, bool removable) {
    ChipView chip;
    chip.tag = tag;
    chip.badge = badge;
    chip.locked = locked;
    chip.removable = removable;
    chip.reason = "hover reason";
    return chip;
  };
  const ChipView age = make("age-rule", "age", false, true);
  const ChipView style = make("style-rule", "style-artist", true, false);
  const ChipView cast = make("cast-rule", "character", false, false);
  const ChipView locked_job = make("held-rule", "job", true, true);
  const ChipView job = make("job-rule", "job", false, true);
  expect(chips::chip_is_permanent(age) && !chips::chip_remove_allowed(age, false),
         "age badge sticks despite removable flag");
  expect(chips::chip_is_permanent(style) && !chips::chip_remove_allowed(style, false),
         "style-artist badge sticks");
  expect(chips::chip_is_permanent(cast) && !chips::chip_remove_allowed(cast, false),
         "character badge sticks");
  expect(chips::chip_is_permanent(locked_job) && !chips::chip_remove_allowed(locked_job, false),
         "locked job chip sticks");
  expect(!chips::chip_is_permanent(job) && chips::chip_remove_allowed(job, false),
         "overseer can remove a job chip");
  expect(!chips::chip_remove_allowed(job, true), "partner cannot remove a job chip");

  std::vector<ChipView> preview = {job, age, style, cast, locked_job};
  std::vector<std::string> local = {"job-rule", "local-rule"};
  const auto merged = chips::merge_exclude_chips(preview, local);
  expect(merged.size() == 6, "merge count");
  expect(merged[0].tag == "age-rule" && merged[1].tag == "style-rule" &&
             merged[2].tag == "cast-rule" && merged[3].tag == "held-rule",
         "permanent chips stay first");
  expect(merged[4].tag == "job-rule" && merged[4].removable, "preview job chip follows");
  expect(merged[5].tag == "local-rule" && merged[5].badge == "job", "local exclude appended once");

  std::vector<std::string> exclude_tags = {"job-rule", "age-rule"};
  expect(!chips::try_remove_transient(exclude_tags, age, false), "refuse age removal");
  expect(exclude_tags.size() == 2 && exclude_tags[1] == "age-rule", "age tag unchanged");
  expect(!chips::try_remove_transient(exclude_tags, job, true), "partner removal refused");
  expect(exclude_tags.size() == 2, "partner left the list");
  expect(chips::try_remove_transient(exclude_tags, job, false), "overseer removal");
  expect(exclude_tags.size() == 1 && exclude_tags[0] == "age-rule", "only the job tag dropped");
  expect(!chips::try_remove_transient(exclude_tags, job, false), "missing tag is a no-op");

  ChipView blank;
  blank.badge = "job";
  blank.removable = true;
  expect(chips::merge_exclude_chips({blank}, {}).empty(), "empty tag is dropped");

  // #59 desk readouts. A non-positive interval and a pass rate outside 0..1
  // stay unknown instead of printing a nonsense budget or percent.
  namespace desk = rp::dashboard::query_desk;
  const auto sources = desk::source_status_from_json(
      R"({"sources":{"danbooru":{"interval_s":1,"paid_tier":false,"paid_tier_notes":"free tier"},
          "gelbooru":{"interval_s":0.5,"rate":"ignored when interval is set","paid_tier":true},
          "pixiv":{"rate":"conservative, 1 request/s","paid_tier":false},
          "bad":{"interval_s":0,"paid_tier":"yes"}}})",
      "danbooru");
  expect(sources.rate_known &&
             sources.rate_line == "Rate budget: 1 request at a time, at least 1 s apart",
         "integer interval rate budget");
  expect(!sources.paid_enabled && sources.paid_line == "Paid tier: off" &&
             sources.paid_notes == "free tier",
         "paid tier off keeps the note");
  const auto half = desk::source_status_from_json(
      R"({"sources":{"gelbooru":{"interval_s":0.5,"paid_tier":true}}})", "gelbooru");
  expect(half.rate_line == "Rate budget: 1 request at a time, at least 0.5 s apart",
         "half-second interval");
  expect(half.paid_enabled && half.paid_line == "Paid tier: on", "paid tier on");
  const auto noted = desk::source_status_from_json(
      R"({"sources":{"pixiv":{"rate":"conservative, 1 request/s"}}})", "pixiv");
  expect(noted.rate_line == "Rate budget: conservative, 1 request/s" && !noted.paid_known,
         "rate note used when interval is absent");
  const auto bad = desk::source_status_from_json(
      R"({"sources":{"bad":{"interval_s":0,"paid_tier":"yes"}}})", "bad");
  expect(!bad.rate_known && bad.rate_line == "Rate budget: unknown", "non-positive interval rejected");
  expect(!bad.paid_known && bad.paid_line == "Paid tier: unknown", "non-bool paid tier rejected");
  const auto missing = desk::source_status_from_json(R"({"sources":{}})", "danbooru");
  expect(!missing.rate_known && !missing.paid_known, "missing source stays unknown");

  const auto metrics = desk::preview_metrics_from_json(
      R"({"stats":{"filter_pass_rate":0.8},"character_hits":[{"tag":"cast-a","count":4},
         {"tag":"","count":3},{"tag":"cast-b","count":-1},{"tag":"cast-c","count":0}],
         "samples":[{"image_id":"img1","sha256_prefix":"abcd"},{"image_id":""},
                    {"image_id":"img2","sha256_prefix":""}]})");
  expect(metrics.pass_known && metrics.pass_line == "Pass rate: 80%", "pass rate percent");
  expect(metrics.character_line == "Character hits: cast-a 4, cast-c 0",
         "character hits drop empty and negative rows");
  expect(metrics.samples_line == "Preview samples: img1 abcd, img2", "preview samples");
  const auto wild = desk::preview_metrics_from_json(R"({"filter_pass_rate":1.5})");
  expect(!wild.pass_known && wild.pass_line == "Pass rate: —", "pass rate above 1 rejected");
  const auto full = desk::preview_metrics_from_json(R"({"filter_pass_rate":1})");
  expect(full.pass_line == "Pass rate: 100%", "pass rate 100");
  const auto zero = desk::preview_metrics_from_json(R"({"filter_pass_rate":0})");
  expect(zero.pass_line == "Pass rate: 0%", "pass rate 0");

  const auto counted = desk::count_character_hits(
      {"cast-a", "cast-b"}, {{"cast-a", "cast-a", "other"}, {"cast-b"}, {}});
  expect(counted.size() == 2 && counted[0].count == 1 && counted[1].count == 1,
         "a repeated tag on one image is one hit");

  std::string many = R"({"samples":[)";
  for (int i = 0; i < 10; ++i) {
    if (i) many += ",";
    many += "{\"image_id\":\"s" + std::to_string(i) + "\"}";
  }
  many += "]}";
  expect(desk::preview_metrics_from_json(many).samples_line.find("s7") != std::string::npos &&
             desk::preview_metrics_from_json(many).samples_line.find("s8") == std::string::npos,
         "preview samples cap at 8");

  const auto down = desk::graph_neighbourhood_from_json(R"({"ready":false,"edges":[]})");
  expect(!down.ready && down.line == "Graph neighbourhood: not ready", "graph not ready");
  const auto junk = desk::graph_neighbourhood_from_json("not json");
  expect(!junk.ready && junk.line == "Graph neighbourhood: not ready", "graph junk stays not ready");
  const auto empty_graph = desk::graph_neighbourhood_from_json(
      R"({"ready":true,"root_id":"img1","edges":[{"rel":"","dst_id":"x"},{"dst_id":"y"}]})");
  expect(empty_graph.ready && empty_graph.edges.empty() &&
             empty_graph.line == "Graph neighbourhood: none",
         "ready graph with no usable edges");
  const auto linked = desk::graph_neighbourhood_from_json(
      R"({"ready":true,"root_id":"img1","edges":[
           {"rel":"same_post","dst_type":"image","dst_id":"img2"},
           {"rel":"tag","dst_id":"cast-a"}]})");
  expect(linked.ready && linked.root_id == "img1" && linked.edges.size() == 2 &&
             linked.line == "Graph neighbourhood: same_post image:img2, tag node:cast-a",
         "graph edges render");

  std::cout << "crawl_core_test OK\n";
  return 0;
}
