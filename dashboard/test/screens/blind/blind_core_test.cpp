// Qt-free ctest for the Blind screen core (#230).

#include <cstdlib>
#include <iostream>
#include <string>

#include "screens/blind/blind_model.hpp"
#include "screens/blind/best_of_four_model.hpp"
#include "core/json/json_lite.hpp"

using namespace rp::dashboard::blind;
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
  expect(choice_label(parse_choice("left")) == "Left", "choice label");
  expect(choice_value(parse_choice("cannot_tell")) == "cannot_tell", "choice value");
  expect(parse_choice("bogus") == Choice::CannotTell, "choice fallback");

  Value root;
  expect(rp::dashboard::json_lite::parse(R"({"packs": ["overseer-pack-v2", "other"]})", root), "packs parse");
  std::vector<std::string> packs;
  expect(parse_pack_list(root, packs) && packs.size() == 2 && packs[0] == "overseer-pack-v2", "pack list");

  expect(rp::dashboard::json_lite::parse(R"({
    "pack": "overseer-pack-v2", "pairs": ["p1", "p2"],
    "reviewers": [{"name": "afonso", "submitted": true}],
    "revealed": false, "choices": ["left", "right"]
  })", root), "info parse");
  PackInfo info;
  expect(parse_pack_info(root, info) && info.pairs.size() == 2, "pack info");
  expect(info.reviewers.size() == 1 && info.reviewers[0].submitted, "reviewers");

  expect(rp::dashboard::json_lite::parse(R"({
    "exists": true, "submitted": false, "criteria": ["seam", "ghost"],
    "picks": {"p1": {"choice": "left", "note": "n", "criteria": {"seam": "right"}}}
  })", root), "review parse");
  ReviewDraft review;
  expect(parse_review(root, review) && review.exists && !review.submitted, "review flags");
  expect(review.criteria.size() == 2, "review criteria");
  expect(review.picks.at("p1").choice == Choice::Left, "pick choice");
  expect(review.picks.at("p1").criteria.at("seam") == Choice::Right, "pick criteria");

  expect(rp::dashboard::json_lite::parse(R"({
    "pairs": [{"pair": "p1", "left_is": "asp", "variant": "v0", "seed": "s1"}],
    "counts": {"left": {"p1": 3}}, "reviewers": ["afonso"], "csv": "a,b\n", "note": "n"
  })", root), "reveal parse");
  Reveal reveal;
  expect(parse_reveal(root, reveal) && reveal.pairs.size() == 1, "reveal pairs");
  expect(reveal.counts.at("left").at("p1") == 3, "reveal counts");
  expect(reveal.csv == "a,b\n", "reveal csv");

  Pick p;
  p.choice = Choice::Right;
  p.note = "cleaner seams";
  p.criteria["seam"] = Choice::Right;
  const Value payload = build_review_payload("afonso", {"seam"}, {{"p1", p}}, true);
  expect(payload.string_or("reviewer") == "afonso", "payload reviewer");
  expect(payload.bool_or("submit") == true, "payload submit");
  const auto* picks = payload.find("picks");
  expect(picks && picks->find("p1")->string_or("choice") == "right", "payload pick");
  expect(picks->find("p1")->find("criteria")->string_or("seam") == "right", "payload criteria");

  expect(url_encode("a b&c") == "a%20b%26c", "url encode");
  expect(url_encode("ok-tag_1.0~") == "ok-tag_1.0~", "url encode safe");

  expect(rp::dashboard::json_lite::parse(R"({
    "sheet_id":"123e4567-e89b-12d3-a456-426614174000", "set_id":"set-a",
    "order":[1,2,3,4], "reject_reasons":["anatomy","detail"]
  })", root), "best-of-four sheet parse");
  FourSheet sheet;
  expect(parse_four_sheet(root, sheet) && sheet.sheet_id.size() == 36, "best-of-four ids");
  expect(sheet.order[3] == 4 && sheet.reject_reasons.size() == 2, "best-of-four controls");
  std::array<FourCandidate, 4> candidates;
  for (size_t i = 0; i < candidates.size(); ++i) {
    candidates[i] = {"run", "image.png", "recipe", static_cast<int64_t>(i + 1), 0.8};
  }
  const Value create = build_four_sheet_payload("set-a", candidates);
  expect(create.string_or("set_id") == "set-a", "best-of-four create set");
  const auto* rows = create.find("candidates");
  expect(rows && rows->is_array() && rows->arr_val.size() == 4, "best-of-four create candidates");
  expect(rows->arr_val[3].int_or("seed") == 4, "best-of-four create seed");
  expect(rows->arr_val[0].find("scores")->find("composite")->is_number(), "best-of-four score");
  Value next;
  FourNext queued;
  expect(rp::dashboard::json_lite::parse(R"({
    "sheet":{"sheet_id":"123e4567-e89b-12d3-a456-426614174000","set_id":"set-a",
             "order":[1,2,3,4],"reject_reasons":["anatomy"]},
    "progress":{"picked":3,"total":7}
  })", next), "next parse json");
  expect(parse_four_next(next, queued) && queued.has_sheet && queued.progress.picked == 3 &&
             queued.progress.total == 7, "next sheet and progress");
  expect(format_four_progress(queued.progress) == "Picked 3 / 7 sheets", "progress text");
  expect(rp::dashboard::json_lite::parse(R"({"sheet":null,"progress":{"picked":7,"total":7}})", next),
         "empty queue json");
  expect(parse_four_next(next, queued) && !queued.has_sheet && queued.progress.total == 7, "empty queue");
  expect(rp::dashboard::json_lite::parse(R"({"sheet":null,"progress":{"picked":9,"total":7}})", next) &&
             !parse_four_next(next, queued), "progress picked above total is rejected");
  expect(rp::dashboard::json_lite::parse(R"({"sheet":{"sheet_id":"x"},"progress":{"picked":0,"total":1}})", next) &&
             !parse_four_next(next, queued), "malformed sheet is rejected");
  expect(build_four_queue_payload(200).int_or("limit") == 200, "queue payload");
  std::string text;
  expect(rp::dashboard::json_lite::parse(
             R"({"created":12,"failed":0,"eligible_sets":12,"queue_picked":2,"queue_total":14})", next) &&
             format_four_queue_result(next, text) && text == "Added 12 sheets. Picked 2 / 14.", "queue result text");
  expect(rp::dashboard::json_lite::parse(
             R"({"created":0,"failed":0,"eligible_sets":0,"queue_picked":0,"queue_total":0})", next) &&
             format_four_queue_result(next, text) && text.find("T1-check") != std::string::npos,
         "queue result hints at T1 checks");
  const Value picked = build_four_pick_payload("sheet", "Cross", 0, "anatomy");
  expect(picked.string_or("reviewer") == "Cross" && picked.int_or("selected_slot") == 0,
         "best-of-four reject payload");
  expect(picked.string_or("reject_reason") == "anatomy", "best-of-four reject reason");

  std::cout << "blind_core_test OK\n";
  return 0;
}
