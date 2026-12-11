// Unit tests for the blind-compare core (SyncedClipGroup + helpers in
// review_model.cpp). Mirrors Review.tsx: nextSharedTime, frameRate, the
// "Compare with" candidate list and the Play both / Step both targets.
#include "screens/review/review_model.hpp"

#include <cmath>
#include <iostream>
#include <string>

namespace {

int failures = 0;

void expect(bool condition, const std::string& name) {
  if (!condition) {
    std::cerr << "FAIL: " << name << "\n";
    failures++;
  }
}

bool near(double a, double b) { return std::fabs(a - b) < 1e-9; }

rp::dashboard::review::GridItem video(const std::string& name, const std::string& tree = "") {
  rp::dashboard::review::GridItem item;
  item.library = rp::dashboard::review::Library::Clips;
  item.name = name;
  item.kind = rp::dashboard::review::Kind::Video;
  item.rel = name;
  if (!tree.empty()) item.worktree = tree;
  return item;
}

}  // namespace

int main() {
  using namespace rp::dashboard::review;

  // clip_speeds matches the web SPEEDS row.
  expect(clip_speeds().size() == 5 && near(clip_speeds()[0], 0.1) && near(clip_speeds()[4], 2.0),
         "clip speeds");

  // frameRate: valid fps kept, invalid/missing -> 16.
  {
    JsonValue record = JsonValue::make_object();
    record.object["fps"] = JsonValue::make_number(24);
    expect(near(frame_rate_from_record(record), 24.0), "fps kept");
    record.object["fps"] = JsonValue::make_number(0);
    expect(near(frame_rate_from_record(record), 16.0), "fps 0 -> 16");
    record.object["fps"] = JsonValue::make_number(240);
    expect(near(frame_rate_from_record(record), 16.0), "fps >120 -> 16");
    expect(near(frame_rate_from_record(JsonValue()), 16.0), "no record -> 16");
  }

  // nextSharedTime: one frame at 24fps, clamped at both ends.
  expect(near(next_shared_time(1.0, 1, 24.0, 10.0), 1.0 + 1.0 / 24.0), "step forward");
  expect(near(next_shared_time(0.0, -1, 24.0, 10.0), 0.0), "clamp at zero");
  expect(near(next_shared_time(9.99, 1, 24.0, 10.0), 10.0), "clamp at duration");
  expect(near(next_shared_time(1.0, 1, 0.0, 10.0), 1.0), "fps 0 means no step");
  expect(near(next_shared_time(5.0, 1, 24.0, 0.0), 0.0), "no duration clamps to zero span");
  expect(near(next_shared_time(5.0, 1, 24.0, -3.0), 0.0), "negative duration clamps to zero span");

  // compare_candidates: videos only, open item excluded.
  {
    std::vector<GridItem> items;
    items.push_back(video("open.mp4"));
    items.push_back(video("other.webm"));
    items.push_back(video("third.ogv"));
    GridItem img;
    img.library = Library::Clips;
    img.name = "still.png";
    img.kind = Kind::Image;
    items.push_back(img);
    items.push_back(video("tree.mp4", "wt-a"));

    const std::string open_key = item_key(items[0]);
    std::vector<GridItem> candidates = compare_candidates(items, open_key);
    expect(candidates.size() == 3, "candidate count");
    expect(candidates[0].name == "other.webm", "first candidate");
    expect(candidates[2].worktree.has_value() && *candidates[2].worktree == "wt-a", "worktree candidate kept");
    // compare_target searches all items (web: filtered.find) — it resolves any
    // existing video key; the open item is excluded at the candidate level.
    expect(compare_target(items, open_key).has_value(), "target lookup finds existing key");
    expect(compare_target(items, "missing") == std::nullopt, "unknown key none");
    auto target = compare_target(items, item_key(candidates[2]));
    expect(target.has_value() && target->name == "tree.mp4", "target lookup by key");
  }

  // SyncedClipGroup: play both restarts at 0; step both uses per-player times
  // and durations with the shared fps.
  {
    SyncedClipGroup group;
    std::size_t a = group.add_player(10.0);  // open clip
    std::size_t b = group.add_player(5.0);   // compare clip
    expect(group.size() == 2, "group size");
    group.set_time(a, 2.0);
    group.set_time(b, 1.0);

    std::vector<double> play = group.play_both_targets();
    expect(play.size() == 2 && near(play[0], 0.0) && near(play[1], 0.0), "play both restarts");

    std::vector<double> step = group.step_both_targets(1, 24.0);
    expect(near(step[0], 2.0 + 1.0 / 24.0), "step A by one frame");
    expect(near(step[1], 1.0 + 1.0 / 24.0), "step B by the same delta");

    // Short clip clamps at its own duration while the long one keeps stepping.
    group.set_time(a, 9.99);
    group.set_time(b, 4.99);
    step = group.step_both_targets(1, 24.0);
    expect(near(step[0], 10.0), "A clamps at its duration");
    expect(near(step[1], 5.0), "B clamps at its own shorter duration");

    // Backward steps clamp at zero independently.
    group.set_time(a, 0.01);
    group.set_time(b, 2.0);
    step = group.step_both_targets(-1, 24.0);
    expect(near(step[0], 0.0), "A clamps at zero");
    expect(near(step[1], 2.0 - 1.0 / 24.0), "B steps back");

    // Duration updates (loaded metadata arrives late).
    group.set_duration(a, 20.0);
    group.set_time(a, 19.9);
    step = group.step_both_targets(1, 24.0);
    expect(near(step[0], 19.9 + 1.0 / 24.0), "updated duration used");

    group.clear();
    expect(group.size() == 0, "clear empties group");
  }

  if (failures > 0) {
    std::cerr << failures << " compare core test(s) failed\n";
    return 1;
  }
  std::cout << "compare core tests passed\n";
  return 0;
}
