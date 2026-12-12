#pragma once

// Qt-free model for the Runs tab's insight views (round 11m): the lineage
// forest and leaderboard (both read GET /research/runs/lineage), the queue
// watcher (GET /research/runs/jobs, /research/comfy/queue, /research/gpu-lock),
// the sweep launcher (POST /research/runs/sweep) and the "Add to journal…"
// prefill built from a run's detail.

#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "research_model.hpp"

namespace rp::dashboard::research {

// ---------------------------------------------------------------------------
// Lineage + leaderboard
// ---------------------------------------------------------------------------

struct SplitScore {
  bool present = false;
  double value = 0.0;
  std::optional<double> delta;
  std::string delta_from;  // "summary" | "parent" | ""
};

struct LineageNode {
  std::string name;
  std::string agent;
  std::string change;
  std::string shots;
  std::string base;        // recorded base (summary / change.txt / config)
  std::string base_label;  // recorded base, or the journal row's Base cell
  std::string parent;      // empty = root
  std::string parent_via;  // "run" | "journal"
  int64_t mtime = 0;
  SplitScore dev;
  SplitScore eval;
  std::vector<int> seeds;
  bool seeds_known = false;
  std::string verdict;  // from the newest journal row citing the run; empty = none
  std::string verdict_text;
  std::string journal;
  std::string row_id;
  SigLabel sig = SigLabel::None;  // noise-floor verdict (significance.json)
  SigLabel sig_dev = SigLabel::None;
  SigLabel sig_eval = SigLabel::None;
  SlotInfo slot;
  std::string slot_warning;
  std::string base_rebased;
};

bool parse_lineage_json(std::string_view json, std::vector<LineageNode>& out,
                        std::string* error = nullptr);

// Agent of a node: the server's `agent`, else the `_agent_<x>_` prefix.
std::string lineage_agent(const LineageNode& node);

enum class SeedClass { Standard, Other, Unknown };
// Standard = scored on exactly seeds 101 and 202 (config workflow_defaults.seeds).
SeedClass seed_class(const LineageNode& node);
std::string seeds_text(const LineageNode& node);  // "101/202", "303/404", "?"

// Row colour for a verdict.
enum class VerdictTone { None, Keep, Drop, Candidate, Locked, Invalid, Pending, Superseded };
VerdictTone verdict_tone(std::string_view verdict);
const char* verdict_tone_hex(VerdictTone tone);  // "" for None

// Depth-first order of the forest: roots (name order), then each node's
// children (name order). Cycle-safe: a node is emitted once; nodes only
// reachable through a cycle become extra roots.
struct LineageRow {
  int node = 0;   // index into the nodes vector
  int depth = 0;  // 0 = root
  int children = 0;
};
std::vector<LineageRow> lineage_order(const std::vector<LineageNode>& nodes);

struct LeaderboardFilter {
  std::string agent;    // empty = any; "(other)" = no agent; else prefix match on the agent
  std::string verdict;  // empty = any; "(none)" = no journal verdict
  enum class Seeds { Any, StandardOnly, OtherOnly } seeds = Seeds::Any;
  std::string text;  // substring over name / change
  std::string sig;   // empty = any; "real" | "noise" | "mixed" | "(none)" = not analysed
};

enum class BoardColumn { Run = 0, Agent, Dev, DevDelta, Eval, EvalDelta, Seeds, Verdict, Sig, Slot, Count };
const char* board_column_label(BoardColumn column);

std::vector<LineageNode> leaderboard(const std::vector<LineageNode>& nodes,
                                     const LeaderboardFilter& filter);
// Stable sort; missing scores/deltas sort last in both directions.
void sort_leaderboard(std::vector<LineageNode>& rows, BoardColumn column, bool ascending);
std::vector<std::string> lineage_verdicts(const std::vector<LineageNode>& nodes);
std::vector<std::string> lineage_agents(const std::vector<LineageNode>& nodes);

// ---------------------------------------------------------------------------
// Queue watcher
// ---------------------------------------------------------------------------

struct ComfyQueueItem {
  std::string state;  // running | pending
  std::optional<int64_t> number;
  std::string prompt_id;
  int nodes = 0;
};

struct ComfyQueue {
  int running = 0;
  int pending = 0;
  std::vector<ComfyQueueItem> items;
};

bool parse_comfy_queue_json(std::string_view json, ComfyQueue& out, std::string* error = nullptr);
// "held", "free", or empty when the body is not understood.
std::string parse_gpu_lock_json(std::string_view json);

// Every slot of the GPU pool with its own lock (GET /research/gpu-lock `slots`).
struct SlotLock {
  SlotInfo slot;
  std::string lock;  // "held" | "free" | ""
};
struct GpuLockState {
  std::string lock;  // the first slot's lock (what older servers send alone)
  std::vector<SlotLock> pool;  // not "slots": that is a Qt macro
};
bool parse_gpu_lock_state_json(std::string_view json, GpuLockState& out);
// One-line summary for the ComfyUI row of the watcher.
std::string comfy_queue_text(const ComfyQueue& queue);

// ---------------------------------------------------------------------------
// Sweep launcher
// ---------------------------------------------------------------------------

constexpr int kSweepMax = 12;

// Splits "3.0, 3.5, 4.0" (commas or new lines), trimmed, empties dropped.
std::vector<std::string> split_sweep_values(std::string_view text);
// The jobs a sweep would queue: name `<name>_<i>` (1-based), edit = template
// with every {v} replaced.
std::vector<LaunchForm> expand_sweep(const LaunchForm& tmpl, const std::vector<std::string>& values);
// Empty when valid. `tmpl.edit` is the template (must contain {v}).
std::string validate_sweep(const LaunchForm& tmpl, const std::vector<std::string>& values,
                           const std::vector<std::string>& existing_runs = {});
std::string sweep_body_json(const LaunchForm& tmpl, const std::vector<std::string>& values);

// ---------------------------------------------------------------------------
// Journal row from a run
// ---------------------------------------------------------------------------

// Run name minus `_agent_<agent>_` (agent from the name when empty).
std::string run_short_id(std::string_view run_name, std::string_view agent = {});
// "0.7549 (+0.0001)" / "0.7549 (−0.0003)" (U+2212), "0.7549" with no base,
// empty when there is no score (the form then sends "—").
std::string journal_score_text(const std::optional<MetricPair>& pair);
// Journal shots: "all", or the comma list with ", " separators.
std::string journal_shots_text(std::string_view shots);
// Prefill for the Add result form: ID, Base (the journal ID of the base run
// when a row in `rows` cites it), Shots, Change (one line), DEV, EVAL, Run.
// Verdict stays empty for the user.
AddRowForm journal_row_from_run(const RunDetail& run, const std::vector<ExperimentRow>& rows = {});

}  // namespace rp::dashboard::research
