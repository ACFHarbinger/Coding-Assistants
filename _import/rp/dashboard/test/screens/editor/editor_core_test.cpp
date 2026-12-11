// Qt-free ctest for the Editor screen core (#230).

#include <cstdlib>
#include <iostream>
#include <string>

#include "screens/editor/editor_model.hpp"
#include "core/json/json_lite.hpp"

using namespace rp::dashboard::editor;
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
  Value root;
  expect(rp::dashboard::json_lite::parse(R"({"jobs": [
    {"id": "aaaa1111bbbb2222cccc3333dddd4444", "workflow": "card_art", "asset_id": "c1", "has_image": true},
    {"id": "eeee", "workflow": "other", "has_image": false}
  ]})", root), "jobs parse");
  std::vector<Job> jobs;
  expect(parse_jobs(root, jobs) && jobs.size() == 2, "parse jobs");
  const auto editable = editable_jobs(jobs);
  expect(editable.size() == 1 && editable[0].asset_id == "c1", "editable filter");

  expect(rp::dashboard::json_lite::parse(R"({"sets": [{"id": "s1", "name": "charlotte"}]})", root), "sets parse");
  std::vector<ArtSet> sets;
  expect(parse_sets(root, sets) && sets[0].name == "charlotte", "parse sets");

  expect(rp::dashboard::json_lite::parse(R"({"id": "s1", "name": "charlotte", "images": [
    {"name": "a.png", "bucket": "inbox", "width": 1024, "height": 1024}
  ]})", root), "set parse");
  ArtSetDetail d;
  expect(parse_set_detail(root, d) && d.images.size() == 1 && d.images[0].width == 1024, "set detail");

  // edit payload: full crop + rotate
  const Value p1 = build_edit_payload("10", "20", "300", "200", "90");
  expect(p1.int_or("x") == 10 && p1.int_or("w") == 300 && p1.int_or("rotate") == 90, "full payload");
  // empty crop fields -> no crop keys; empty rotate -> no rotate key
  const Value p2 = build_edit_payload("", "", "", "", "");
  expect(rp::dashboard::json_lite::dump(p2) == "{}", "empty payload");
  const Value p3 = build_edit_payload("", "", "300", "200", "");
  expect(p3.find("x") && p3.find("w") && p3.find("rotate") == nullptr, "crop without rotate");

  // aspect presets: 16:9 on 1024x1024 -> 1024x576 centered y=224
  const Crop c = aspect_preset(1024, 1024, 16, 9);
  expect(c.w == 1024 && c.h == 576 && c.x == 0 && c.y == 224, "16:9 preset");
  const Crop tall = aspect_preset(1024, 1024, 9, 16);
  expect(tall.w == 576 && tall.h == 1024 && tall.x == 224 && tall.y == 0, "9:16 preset");

  expect(job_image_path("abc") == "/jobs/abc/image", "job image path");
  expect(set_image_path("s1", "a b.png", "in box") == "/sets/s1/image?name=a%20b.png&bucket=in%20box",
         "set image path");

  std::cout << "editor_core_test OK\n";
  return 0;
}
