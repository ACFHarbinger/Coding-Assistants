#include "core/nav_registry.hpp"

#include <algorithm>
#include <cctype>

namespace rp::dashboard {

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
      "Agents",  // Coding-Assistants screens; they talk to the control server's /ca/ routes
  };
}

std::vector<ScreenDescriptor> default_screen_descriptors() {
  return {
      {"overview", "Overview", "Command & Telemetry",
       "Pipeline health, review queue counters, and quick jumps"},
      {"atlas", "Atlas", "Command & Telemetry",
       "Interactive lore world map, §7 relationship graph, and cited canon inspector"},
      {"cast", "Cast", "Command & Telemetry", "Character statistics"},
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
       "Enqueue source crawls with a tag query; dry-run default, live needs overseer"},
      {"review", "Review", "Art Review",
       "Stills, clips and 3D assets: packs, concepts, subfolders, and verdicts"},
      {"gallery", "Gallery", "Art Review",
       "Read-only pack gallery browser (game/build/art_samples; excludes PRIVATE/reviews)"},
      {"media", "Media", "Art Review",
       "Direct 6-root read-only media browser (clips, concepts, ui, models, art_models, outfits)"},
      {"inspect", "Inspect", "Art Review",
       "Compare two images: swipe, blink, difference heatmap, edges, and metrics"},
      {"tasks", "Tasks", "Art Review",
       "Overseer task queue: pending, in progress, done, and rejected"},
      {"jobs", "Job Queue", "Art Review",
       "Pipeline jobs, status, progress, and cancellation"},
      {"studio", "Studio", "Creation & Pipeline",
       "Asset prompt boards, human variants, optional local-model assist, and accept/queue"},
      {"curate", "Curate", "Creation & Pipeline",
       "Art sets inbox/kept/rejected triage, captions, ratings, promote, and catalog curation"},
      {"extract", "Extract", "Dataset & Models",
       "Native libmpv video/folder extraction, frame step, range, snapshots, and export"},
      {"stitch", "Stitch", "Dataset & Models",
       "Merge layouts, ASP & OpenCV panoramas, Match Graph, and Adjustments"},
      {"stitch-workspace", "Stitch Workspace", "Dataset & Models",
       "Inspect ASP match graph and refine per-frame poses"},
      {"library", "Library", "Dataset & Models",
       "Workflows, prompt recipes, style block, pinned custom nodes, and model ledger"},
      {"search", "Search", "Dataset & Models",
       "Catalog SQL search sharing the crawl query builder and compile preview"},
      {"drafts", "Drafts", "Creation & Pipeline",
       "Scratch prompts with optional local 9B wording assist"},
      {"presets", "Presets", "Creation & Pipeline",
       "Local LLM roles and dashboard working rules"},
      {"training", "Training", "Creation & Pipeline",
       "Pinned LoRA network plans and dataset preflight gate"},
      {"provenance", "Provenance", "Creation & Pipeline",
       "Immutable asset generation log and model hashes"},
      {"dataset", "Dataset", "Dataset & Models",
       "Catalog stats histograms and dataset gate pass rate"},
      {"server", "Server", "Command & Telemetry",
       "Start, stop and attach the control server: health, PID, uptime, live log"},
      {"ca-home", "Agents Home", "Agents",
       "Control health and the agent screens"},
  };
}

std::string resolve_screen_alias(std::string_view screen_id) {
  const std::string lower = to_lower(screen_id);
  if (lower.empty() || lower == "home") return "overview";
  if (lower == "gallery" || lower == "media") return "review";
  if (lower == "queue") return "jobs";
  if (lower == "agents") return "ca-home";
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

}  // namespace rp::dashboard
