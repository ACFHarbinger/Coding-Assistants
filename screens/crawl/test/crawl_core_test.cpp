// Qt-free ctest for the Crawl screen core (#230).

#include <cstdlib>
#include <iostream>
#include <string>

#include "../crawl_model.hpp"
#include "../json_lite.hpp"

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

  std::cout << "crawl_core_test OK\n";
  return 0;
}
