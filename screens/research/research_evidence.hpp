#pragma once

// Qt-free reading of what a run's numbers are worth (round 11n): the noise
// floor and paired significance (significance.json), the extra style
// diagnostics (score_extra_*.json), the GPU slot a run and its base rendered
// on, images an SFW check deleted, and the queue watcher's per-slot view.
// The journal sections "Noise floor and significance" and "Slot drift root
// cause and the warm-up" say what the numbers mean.

#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "research_insights.hpp"
#include "research_model.hpp"

namespace rp::dashboard::research {

// ---------------------------------------------------------------------------
// Noise floor: colouring and the chip
// ---------------------------------------------------------------------------

// A delta inside the noise floor is never a win or a loss: Neutral. A delta
// that clears it, or one that was never analysed, keeps its sign's tone.
DeltaTone noise_aware_tone(std::optional<double> delta, SigLabel split_label);
// Same, for a named metric (lower-is-better metrics invert).
DeltaTone noise_aware_metric_tone(std::string_view metric, std::optional<double> delta,
                                  SigLabel split_label);

std::string sig_chip_text(SigLabel label);  // "real" | "noise" | "mixed" | "–"
const char* sig_chip_hex(SigLabel label);   // "" for None
// What the chip means, naming the split when the two differ.
std::string sig_chip_tip(SigLabel sig, SigLabel dev, SigLabel eval);
// Filter values in display order: real, mixed, noise, (none).
const std::vector<std::string>& sig_filter_choices();

// ---------------------------------------------------------------------------
// Significance in plain language
// ---------------------------------------------------------------------------

// "dev2_bucket" -> "dev2".
std::string short_shot(std::string_view shot);
// "[−0.0035, +0.0458]"; empty when the interval is missing.
std::string ci_text(const SigMetric& metric, int decimals = 4);
// "one shot (dev2) carries 70% of this", or "… carries all of this (without
// it: −0.0010)" when dropping it flips the sign; empty when the flag is off.
std::string carries_text(const SigMetric& metric);
// One sentence for the whole run, e.g. "Within noise on DEV and EVAL: …".
std::string significance_headline(const Significance& sig);
// One line for a split's composite, e.g.
// "EVAL real: +0.0160 [95% CI −0.0035, +0.0458], floor ±0.0106 · shots ↑6 ↓2".
// The "one shot carries" sentence is appended when set. Empty when the split
// was not analysed.
std::string significance_split_line(const Significance& sig, std::string_view split);
// Headline, then the DEV and EVAL lines that exist.
std::vector<std::string> significance_lines(const Significance& sig);
// "Minimum detectable Δ (95%): DEV ±0.0060 · EVAL ±0.0068 · 4 of 16 images changed".
std::string significance_footer(const Significance& sig);

struct SigCell {
  bool present = false;
  std::string delta;  // "+0.0041"
  std::string ci;     // "[0.0000, +0.0104]"
  DeltaTone tone = DeltaTone::None;
};
struct SigRow {
  std::string metric;  // as in significance.json: composite, dino_cos, cel_low_z, …
  SigCell dev;
  SigCell eval;
};
// One row per metric (composite first), each delta with its interval.
std::vector<SigRow> significance_rows(const Significance& sig);

// ---------------------------------------------------------------------------
// Extra diagnostics
// ---------------------------------------------------------------------------

// "csd_cos" -> "CSD style", "edge_f1_pair" -> "Lineart edge F1 (pair)", …
std::string extra_metric_label(std::string_view name);
DeltaTone extra_delta_tone(std::optional<double> delta, bool lower_is_better);

struct ExtraCell {
  std::optional<double> base;
  std::optional<double> value;  // the pair's new value, else the run's mean
  std::optional<double> delta;  // value − base, when both are there
  DeltaTone tone = DeltaTone::None;
};
struct ExtraRow {
  std::string name;
  std::string label;
  bool lower_is_better = false;
  ExtraCell dev;
  ExtraCell eval;
};
// The diagnostics to show: CSD, DreamSim, Gram, face-crop DINO and lineart
// edge metrics first, then the rest by name. Metrics the main score table
// already shows (the composite and its four components) are left out.
std::vector<ExtraRow> extra_rows(const ExtraDiagnostics& extra);

// ---------------------------------------------------------------------------
// Slots
// ---------------------------------------------------------------------------

std::string slot_badge(const SlotInfo& slot);  // "slot 0"; empty when unknown
std::string slot_tip(const SlotInfo& slot);    // "slot 0 · <url> · cuda 0 · dynamic"
// Same ComfyUI instance (by URL) in the same render mode; unknown is never the same.
bool same_slot(const SlotInfo& a, const SlotInfo& b);

enum class SlotCompare {
  Unknown,   // the run or its base recorded no slot (runs older than the slot record)
  Same,      // run and base rendered on the same slot
  Rebased,   // other slot, but compared against a same-slot re-render of the base
  Mismatch,  // exp.py's slot warning, or two known slots that differ, and not rebased
};
SlotCompare slot_compare(const SlotInfo& slot, const SlotInfo& base_slot,
                         std::string_view slot_warning, std::string_view base_rebased);
SlotCompare slot_compare(const RunSummary& run);
SlotCompare slot_compare(const RunDetail& run);
SlotCompare slot_compare(const LineageNode& node);
// The visible warning for a Mismatch; empty otherwise.
std::string slot_warning_text(const RunDetail& run);
// A calm note for Rebased ("compared against a same-slot re-render …"); empty otherwise.
std::string slot_rebased_text(const RunDetail& run);
// "Base: <name>" plus how it was resolved ("through the journal").
std::string base_text(const RunDetail& run);

enum class SlotTone { Free, Job, Held, Unknown };
struct SlotStatus {
  SlotInfo slot;
  std::string lock;        // "held" | "free" | ""
  std::string job;         // the launcher job running on it, when there is one
  std::string job_status;
  SlotTone tone = SlotTone::Unknown;
  std::string text;        // "slot 0 (cuda 0): running _agent_x_y (scoring)"
};
// One row per slot of the pool, joined with the launcher's jobs. A server that
// only sends `lock` yields a single row for the one GPU lock.
std::vector<SlotStatus> slot_statuses(const GpuLockState& state, const std::vector<LaunchJob>& jobs);
// Jobs that are queued or waiting for a slot.
int jobs_waiting(const std::vector<LaunchJob>& jobs);
// "2 slots: 1 busy, 1 free · 3 jobs waiting for a slot".
std::string slot_summary_text(const std::vector<SlotStatus>& rows, const std::vector<LaunchJob>& jobs);

// ---------------------------------------------------------------------------
// Deleted images and score coverage
// ---------------------------------------------------------------------------

struct MissingImage {
  std::string file;
  bool in_note = false;  // an SFW note names it
};
// Images the run should hold but does not: gaps in its own shot × seed grid,
// base images of those seeds it has no copy of (when it has a full overlay),
// and every image an SFW note names that is not in the folder.
std::vector<MissingImage> missing_images(const RunDetail& run);
bool is_missing(const std::vector<MissingImage>& missing, std::string_view file);
// "1 image is missing from this run: dev3_gym_s202.png (named in the SFW note)".
std::string missing_images_text(const RunDetail& run);
// What the scores cover when that differs from the base or from the folder,
// e.g. "DEV and EVAL scores cover 15 images; the base's cover 16 …". Empty
// when there is nothing to say.
std::string coverage_text(const RunDetail& run);

// ---------------------------------------------------------------------------
// Poll gate
// ---------------------------------------------------------------------------

// Keeps a poller from stacking requests on a slow server without letting one
// lost reply stop it for good: a round that is still open after `max_skips`
// further ticks is abandoned and a new one starts.
struct PollGate {
  int pending = 0;
  int skipped = 0;
  int generation = 0;
  int abandoned = 0;

  // The generation to tag this round's replies with, or -1 to skip this tick.
  int begin(int requests, int max_skips);
  // A reply came in. True when it closes the current round; a reply of an
  // abandoned round is ignored.
  bool finish(int reply_generation);
};

}  // namespace rp::dashboard::research
