// Qt-free ctest for the Blind screen core (#230).

#include <cstdlib>
#include <iostream>
#include <string>

#include "../blind_model.hpp"
#include "../json_lite.hpp"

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

  std::cout << "blind_core_test OK\n";
  return 0;
}
