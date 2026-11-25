#include "desk/core/nav_registry.hpp"

#include <algorithm>
#include <cctype>

namespace rp::desk {

namespace {

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  std::transform(out.begin(), out.end(), out.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  return out;
}

}  // namespace

std::vector<std::string> default_nav_groups() {
  return {
      "Command & Telemetry",
      "Art Review",
      "Creation & Pipeline",
      "Dataset & Models",
  };
}

std::vector<ScreenDescriptor> default_screen_descriptors() {
  return {
      {"overview", "Overview", "Command & Telemetry",
       "Pipeline health, review queue counters, and quick jumps"},
      {"stats", "Stats", "Command & Telemetry",
       "Local telemetry report: runs, win rate, cards, bands, encounters, ingest"},
      {"economy", "Economy", "Command & Telemetry",
       "Monetization ledger: gross/cost/net, SKU bars, manual entries"},
      {"report", "Report", "Command & Telemetry",
       "Weekly report: telemetry + ledger markdown and pinned-workflow check"},
      {"blind", "Blind", "Art Review",
       "Blind A/B stitch comparison: pair picks, review drafts, reveal CSV"},
      {"editor", "Editor", "Art Review",
       "Crop/rotate review-job or curation-set PNGs with aspect presets"},
      {"crawl", "Crawl", "Dataset & Models",
       "Enqueue source crawls with a tag query; dry-run default, live needs owner"},
      {"review", "Review", "Art Review",
       "Stills, clips and 3D assets: packs, concepts, subfolders, and verdicts"},
      {"inspect", "Inspect", "Art Review",
       "Compare two images: swipe, blink, difference heatmap, edges, and metrics"},
      {"tasks", "Tasks", "Art Review",
       "Owner task queue: pending, in progress, done, and rejected"},
      {"jobs", "Job Queue", "Art Review",
       "Pipeline jobs, status, progress, and cancellation"},
      {"extract", "Extract", "Dataset & Models",
       "Native libmpv video/folder extraction, frame step, range, snapshots, and export"},
      {"stitch", "Stitch", "Dataset & Models",
       "Merge layouts, ASP & OpenCV panoramas, Match Graph, and Adjustments"},
      {"stitch-workspace", "Stitch Workspace", "Dataset & Models",
       "Inspect ASP match graph and refine per-frame poses"},
      {"search", "Search", "Dataset & Models",
       "Catalog SQL search and frame/stitch lookup"},
      {"dataset", "Dataset", "Dataset & Models",
       "Catalog stats histograms and dataset gate pass rate"},
  };
}

std::string resolve_screen_alias(std::string_view screen_id) {
  const std::string lower = to_lower(screen_id);
  if (lower.empty() || lower == "home") return "overview";
  if (lower == "gallery" || lower == "media") return "review";
  if (lower == "queue") return "jobs";
  return lower;
}

std::vector<ScreenDescriptor> filter_screens(const std::vector<ScreenDescriptor>& items,
                                             std::string_view query) {
  const std::string q = to_lower(query);
  if (q.empty()) return items;
  std::vector<ScreenDescriptor> out;
  for (const auto& item : items) {
    if (to_lower(item.label).find(q) != std::string::npos ||
        to_lower(item.group).find(q) != std::string::npos ||
        to_lower(item.summary).find(q) != std::string::npos ||
        to_lower(item.id).find(q) != std::string::npos) {
      out.push_back(item);
    }
  }
  return out;
}

}  // namespace rp::desk
