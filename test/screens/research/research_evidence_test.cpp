// Qt-free tests for the Research screen's evidence model (round 11n): noise
// labels and the colouring rule, significance in plain language, the extra
// diagnostics, slots (badge, mismatch warning, per-slot queue view), launch
// flags, seeds taken from a run's images, deleted images and score coverage,
// and the poll gate. The *_v2 / run_* / gpu_lock_slots / jobs_slots fixtures
// were produced by the control server on a scratch copy of a few real run
// folders (root, reference frame names, prompts and ports rewritten).

#include <cmath>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "screens/research/research_evidence.hpp"
#include "screens/research/research_insights.hpp"
#include "screens/research/research_model.hpp"

#ifndef RP_RESEARCH_FIXTURE_DIR
#error "RP_RESEARCH_FIXTURE_DIR must point at dashboard/test/screens/research/fixtures"
#endif

using namespace rp::dashboard::research;

namespace {

int g_failures = 0;
int g_checks = 0;

void check(bool cond, const std::string& msg) {
  ++g_checks;
  if (!cond) {
    ++g_failures;
    std::cerr << "FAIL: " << msg << "\n";
  }
}

bool near(std::optional<double> v, double want) { return v && std::fabs(*v - want) < 1e-9; }
bool contains(const std::string& hay, const std::string& needle) { return hay.find(needle) != std::string::npos; }

std::string fixture(const std::string& name) {
  std::ifstream in(std::string(RP_RESEARCH_FIXTURE_DIR) + "/" + name, std::ios::binary);
  std::stringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

RunDetail detail(const std::string& name) {
  RunDetail d;
  std::string err;
  check(parse_run_detail_json(fixture(name), d, &err), name + " parses: " + err);
  return d;
}

const RunSummary* find_run(const std::vector<RunSummary>& runs, const std::string& name) {
  for (const auto& r : runs) {
    if (r.name == name) return &r;
  }
  return nullptr;
}

const std::string kMinus = "\xe2\x88\x92";  // U+2212

// --- item 1: noise labels, chips, filters, colouring ---------------------------

void test_run_list_labels_and_filter() {
  std::vector<RunSummary> runs;
  check(parse_runs_json(fixture("runs_v2.json"), runs), "runs_v2 parses");
  check(runs.size() == 10, "ten runs");
  const auto* c3 = find_run(runs, "_agent_claude_c3_d4a_d5a");
  const auto* cfg30 = find_run(runs, "_agent_claude_g_cfg30");
  const auto* steps = find_run(runs, "_agent_claude_g_steps36");
  const auto* warn = find_run(runs, "_agent_lab3_slotdemo_warn");
  check(c3 && cfg30 && steps && warn, "fixture runs present");
  if (!c3 || !cfg30 || !steps || !warn) return;
  check(c3->sig == SigLabel::Noise && c3->sig_dev == SigLabel::Noise && c3->sig_eval == SigLabel::Noise, "c3 noise");
  check(cfg30->sig == SigLabel::Mixed && cfg30->sig_dev == SigLabel::Noise && cfg30->sig_eval == SigLabel::Real,
        "g_cfg30 mixed: noise on DEV, real on EVAL");
  check(steps->sig == SigLabel::Real, "g_steps36 real");
  check(warn->sig == SigLabel::None && warn->sig_dev == SigLabel::None, "no significance.json -> None");

  RunFilter f;
  f.sig = "noise";
  check(filter_runs(runs, f).size() == 3, "filter noise");
  f.sig = "real";
  check(filter_runs(runs, f).size() == 2, "filter real");
  f.sig = "mixed";
  check(filter_runs(runs, f).size() == 2, "filter mixed");
  f.sig = "(none)";
  check(filter_runs(runs, f).size() == 3, "filter not analysed");
  f.sig = "mixed";
  f.text = "cfg30";
  check(filter_runs(runs, f).size() == 1, "sig filter combines with text");
  check(sig_matches(SigLabel::Real, "") && !sig_matches(SigLabel::None, "real") &&
            sig_matches(SigLabel::None, "(none)") && !sig_matches(SigLabel::Noise, "(none)"),
        "sig_matches");
  check(sig_filter_choices().size() == 4, "four filter choices");

  // An older server sends none of the new keys: everything stays unknown.
  std::vector<RunSummary> old;
  check(parse_runs_json(fixture("runs.json"), old) && old.size() == 5, "old runs fixture still parses");
  check(old[0].sig == SigLabel::None && !old[0].slot.known && old[0].slot_warning.empty(), "old rows: no labels");
}

void test_noise_aware_colouring() {
  // The rule: a delta inside the noise floor is never a win or a loss.
  check(noise_aware_tone(0.02, SigLabel::Noise) == DeltaTone::Neutral, "positive delta in noise: neutral");
  check(noise_aware_tone(-0.02, SigLabel::Noise) == DeltaTone::Neutral, "negative delta in noise: neutral");
  check(noise_aware_tone(0.02, SigLabel::Real) == DeltaTone::Positive, "real gain: positive");
  check(noise_aware_tone(-0.02, SigLabel::Real) == DeltaTone::Negative, "real loss: negative");
  check(noise_aware_tone(0.02, SigLabel::None) == DeltaTone::Positive, "not analysed keeps its sign");
  check(noise_aware_tone(std::nullopt, SigLabel::Noise) == DeltaTone::None, "no delta: none");
  check(noise_aware_metric_tone("cel_low_z", -0.1, SigLabel::Real) == DeltaTone::Positive, "lower-is-better drop");
  check(noise_aware_metric_tone("cel_low_zdist", -0.1, SigLabel::Noise) == DeltaTone::Neutral,
        "lower-is-better in noise: neutral");
  check(noise_aware_metric_tone("dino_cos", -0.1, SigLabel::Real) == DeltaTone::Negative, "component loss");

  // On the fixture: g_cfg30's EVAL gain is real and coloured, its DEV delta is not.
  std::vector<RunSummary> runs;
  parse_runs_json(fixture("runs_v2.json"), runs);
  const auto* cfg30 = find_run(runs, "_agent_claude_g_cfg30");
  const auto* c3 = find_run(runs, "_agent_claude_c3_d4a_d5a");
  if (!cfg30 || !c3) return;
  check(noise_aware_tone(cfg30->dev.delta, cfg30->sig_dev) == DeltaTone::Neutral, "g_cfg30 DEV not coloured");
  check(noise_aware_tone(cfg30->eval.delta, cfg30->sig_eval) == DeltaTone::Positive, "g_cfg30 EVAL green");
  check(c3->dev.delta && *c3->dev.delta > 0 &&
            noise_aware_tone(c3->dev.delta, c3->sig_dev) == DeltaTone::Neutral,
        "c3's positive DEV delta is within noise: not green");

  check(sig_chip_text(SigLabel::Real) == "real" && sig_chip_text(SigLabel::Noise) == "noise" &&
            sig_chip_text(SigLabel::Mixed) == "mixed" && sig_chip_text(SigLabel::None) == "–",
        "chip text");
  check(std::string(sig_chip_hex(SigLabel::None)).empty() && *sig_chip_hex(SigLabel::Real) == '#', "chip colours");
  check(sig_chip_tip(SigLabel::Mixed, SigLabel::Noise, SigLabel::Real) ==
            "Mixed: real on EVAL, within noise on DEV.",
        "mixed tip names the splits");
  check(contains(sig_chip_tip(SigLabel::None, SigLabel::None, SigLabel::None), "significance.json"),
        "none tip says why");
}

void test_lineage_labels_and_board_filter() {
  std::vector<LineageNode> nodes;
  check(parse_lineage_json(fixture("lineage_v2.json"), nodes) && nodes.size() == 10, "lineage_v2 parses");
  const LineageNode* cfg30 = nullptr;
  const LineageNode* warn = nullptr;
  const LineageNode* ctl = nullptr;
  for (const auto& n : nodes) {
    if (n.name == "_agent_claude_g_cfg30") cfg30 = &n;
    if (n.name == "_agent_lab3_slotdemo_warn") warn = &n;
    if (n.name == "_agent_lab3_slotdemo_ctl") ctl = &n;
  }
  check(cfg30 && warn && ctl, "nodes present");
  if (!cfg30 || !warn || !ctl) return;
  check(cfg30->sig == SigLabel::Mixed && cfg30->sig_eval == SigLabel::Real && cfg30->sig_dev == SigLabel::Noise,
        "node labels");
  check(warn->slot.known && near(warn->slot.index ? std::optional<double>(*warn->slot.index) : std::nullopt, 0),
        "node slot");
  check(slot_compare(*warn) == SlotCompare::Mismatch, "node with a slot warning");
  check(slot_compare(*ctl) == SlotCompare::Rebased, "rebased node");
  check(slot_compare(*cfg30) == SlotCompare::Unknown, "node without a slot");

  LeaderboardFilter f;
  f.sig = "real";
  check(leaderboard(nodes, f).size() == 2, "board filter real");
  f.sig = "(none)";
  check(leaderboard(nodes, f).size() == 3, "board filter not analysed");
  f = {};
  auto rows = leaderboard(nodes, f);
  sort_leaderboard(rows, BoardColumn::Sig, true);
  check(rows.front().sig == SigLabel::Mixed && rows.back().sig == SigLabel::None, "sort by noise label, none last");
  sort_leaderboard(rows, BoardColumn::Slot, true);
  check(rows.front().slot.known && !rows.back().slot.known, "sort by slot, unknown last");
  check(std::string(board_column_label(BoardColumn::Sig)) == "Noise" &&
            std::string(board_column_label(BoardColumn::Slot)) == "Slot",
        "new board columns");
}

void test_significance_text() {
  const RunDetail cfg30 = detail("run_g_cfg30_mixed.json");
  const Significance& s = cfg30.significance;
  check(s.present && s.sig == SigLabel::Mixed, "significance parsed");
  check(s.dev.label == SigLabel::Noise && s.eval.label == SigLabel::Real, "split labels");
  check(s.eval.metrics.size() == 5 && s.eval.metrics.front().first == "composite", "composite first, 5 metrics");
  const SigMetric* c = s.eval.metric("composite");
  check(c && near(c->delta, 0.01994) && near(c->ci_lo, -0.00347) && near(c->ci_hi, 0.04578), "delta and CI");
  check(c && c->shots_improved == 6 && c->shots_worsened == 2 && c->one_shot_carries && c->top_shot == "dev3_gym",
        "shots and the top shot");
  check(near(s.eval.floor95, 0.01667) || (s.eval.floor95 && *s.eval.floor95 > 0.015 && *s.eval.floor95 < 0.018),
        "minimum detectable delta (floor95)");

  check(short_shot("dev2_bucket") == "dev2" && short_shot("closeup") == "closeup", "short shot");
  check(c && ci_text(*c) == "[" + kMinus + "0.0035, +0.0458]", "CI text: " + (c ? ci_text(*c) : ""));
  check(c && carries_text(*c) == "one shot (dev3) carries 57% of this", "carries: " + (c ? carries_text(*c) : ""));

  const std::string eval_line = significance_split_line(s, "eval");
  check(eval_line.rfind("EVAL real: +0.0199 [95% CI " + kMinus + "0.0035, +0.0458], floor ±0.01", 0) == 0,
        "EVAL line: " + eval_line);
  check(contains(eval_line, "shots ↑6 ↓2") && contains(eval_line, "one shot (dev3) carries 57% of this"),
        "EVAL line has shots and the one-shot sentence");
  const std::string dev_line = significance_split_line(s, "dev");
  check(dev_line.rfind("DEV within noise: " + kMinus + "0.0003 [95% CI ", 0) == 0, "DEV line: " + dev_line);
  check(significance_headline(s) == "Real on EVAL, within noise on DEV.", "headline: " + significance_headline(s));
  const auto lines = significance_lines(s);
  check(lines.size() == 3 && lines[1] == dev_line && lines[2] == eval_line, "three lines");
  const std::string foot = significance_footer(s);
  check(contains(foot, "Minimum detectable Δ (95%): DEV ±0.01") && contains(foot, "16 of 16 images changed") &&
            contains(foot, "against _agent_claude_c3_d4a_d5a"),
        "footer: " + foot);

  // Rows: each delta with its interval; a split inside the floor is not coloured.
  const auto rows = significance_rows(s);
  check(rows.size() == 5 && rows[0].metric == "composite", "five rows");
  check(rows[0].dev.present && rows[0].dev.tone == DeltaTone::Neutral, "DEV composite in noise: neutral");
  check(rows[0].eval.tone == DeltaTone::Positive && rows[0].eval.delta == "+0.0199" &&
            rows[0].eval.ci == "[" + kMinus + "0.0035, +0.0458]",
        "EVAL composite real: green, delta + CI");
  for (const auto& r : rows) {
    check(r.dev.tone == DeltaTone::Neutral || r.dev.tone == DeltaTone::None, "no DEV row coloured: " + r.metric);
  }

  // Within noise on both splits, with a zero-bounded interval.
  const RunDetail c3 = detail("run_c3_deleted_image.json");
  check(significance_headline(c3.significance) ==
            "Within noise on DEV and EVAL: the composite does not decide this run.",
        "noise headline");
  const std::string c3_dev = significance_split_line(c3.significance, "dev");
  check(c3_dev.rfind("DEV within noise: +0.0041 [95% CI 0.0000, +0.0104], floor ±0.0060", 0) == 0,
        "c3 DEV line: " + c3_dev);
  check(contains(c3_dev, "one shot (dev4) carries 78% of this"), "c3 one shot: " + c3_dev);
  check(contains(c3_dev, "shots ↑2 ↓0 =6"), "c3 shots: " + c3_dev);
  for (const auto& r : significance_rows(c3.significance)) {
    check(r.dev.tone != DeltaTone::Positive && r.dev.tone != DeltaTone::Negative &&
              r.eval.tone != DeltaTone::Positive && r.eval.tone != DeltaTone::Negative,
          "c3: nothing coloured as a win or a loss (" + r.metric + ")");
  }

  // Real on both.
  const RunDetail steps = detail("run_g_steps36_real.json");
  check(significance_headline(steps.significance) == "Real on DEV and EVAL: the delta clears the noise floor.",
        "real headline");
  check(significance_rows(steps.significance)[0].dev.tone == DeltaTone::Negative, "a real loss is red");

  // No significance.json.
  const RunDetail warn = detail("run_slot_warn.json");
  check(!warn.significance.present && significance_lines(warn.significance).empty() &&
            significance_rows(warn.significance).empty() && significance_footer(warn.significance).empty(),
        "no significance: nothing to show");

  // Sign flip: dropping the top shot changes the sign of the mean.
  SigMetric flip;
  flip.one_shot_carries = true;
  flip.top_shot = "dev2_bucket";
  flip.delta = 0.004;
  flip.top_shot_contrib = 0.005;
  flip.delta_without_top_shot = -0.001;
  check(carries_text(flip) == "one shot (dev2) carries all of this (without it: " + kMinus + "0.0010)",
        "flip: " + carries_text(flip));
  flip.one_shot_carries = false;
  check(carries_text(flip).empty(), "flag off: no sentence");
}

// --- item 2: extra diagnostics -------------------------------------------------

void test_extra_diagnostics() {
  const RunDetail ctl = detail("run_slot_rebased.json");
  check(ctl.extra.present && ctl.extra.dev.present && ctl.extra.eval.present, "extra parsed");
  check(ctl.extra.dev.n_images && *ctl.extra.dev.n_images > 0 && !ctl.extra.dev.image_dir.empty(), "n_images, dir");
  const ExtraMetric* gram = ctl.extra.dev.find("gram_set");
  const ExtraMetric* csd = ctl.extra.dev.find("csd_cos");
  check(gram && gram->lower_is_better && gram->mean && gram->base && gram->value, "gram: lower is better, pair");
  check(csd && !csd->lower_is_better && near(csd->base, 0.79796), "csd: higher is better");

  const auto rows = extra_rows(ctl.extra);
  check(!rows.empty() && rows[0].name == "csd_cos" && rows[0].label == "CSD style", "CSD first");
  bool has_main = false;
  bool has_face = false;
  bool has_edge = false;
  bool has_dreamsim = false;
  for (const auto& r : rows) {
    has_main = has_main || r.name == "dino_cos" || r.name == "composite_v1" || r.name == "cel_low_z";
    has_face = has_face || (r.name == "face_dino_set" && r.label == "Face-crop DINO (set)");
    has_edge = has_edge || (r.name == "edge_f1_pair" && r.label == "Lineart edge F1");
    has_dreamsim = has_dreamsim || (r.name == "dreamsim_set" && r.lower_is_better);
  }
  check(!has_main, "metrics of the main table are left out");
  check(has_face && has_edge && has_dreamsim, "face-crop DINO, lineart edge F1 and DreamSim rows");
  // The control run equals its base: zero deltas are neutral whatever the orientation.
  check(rows[0].dev.delta && *rows[0].dev.delta == 0.0 && rows[0].dev.tone == DeltaTone::Neutral, "zero: neutral");

  // Orientation decides the colour.
  check(extra_delta_tone(-0.05, true) == DeltaTone::Positive, "lower-is-better drop is a win");
  check(extra_delta_tone(0.05, true) == DeltaTone::Negative, "lower-is-better rise is a loss");
  check(extra_delta_tone(0.05, false) == DeltaTone::Positive, "higher-is-better rise is a win");
  check(extra_delta_tone(std::nullopt, true) == DeltaTone::None, "no pair: no tone");

  ExtraDiagnostics e;
  e.present = true;
  e.dev.present = true;
  ExtraMetric g;
  g.name = "gram_set";
  g.lower_is_better = true;
  g.base = 0.50;
  g.value = 0.45;
  g.mean = 0.46;
  e.dev.metrics.push_back(g);
  ExtraMetric m;
  m.name = "my_new_metric";
  m.mean = 1.5;
  e.dev.metrics.push_back(m);
  const auto r2 = extra_rows(e);
  check(r2.size() == 2 && r2[0].name == "gram_set" && r2[0].dev.tone == DeltaTone::Positive &&
            near(r2[0].dev.delta, -0.05) && near(r2[0].dev.value, 0.45),
        "gram drop coloured as a win; the pair's value is shown");
  check(r2[1].label == "my_new_metric" && near(r2[1].dev.value, 1.5) && !r2[1].dev.delta &&
            r2[1].dev.tone == DeltaTone::None && !r2[1].eval.value,
        "unknown metric: its name, the mean, no delta");

  // mean-only splits (no pairs in summary.json): values, no deltas.
  const RunDetail cfg30 = detail("run_g_cfg30_mixed.json");
  const auto r3 = extra_rows(cfg30.extra);
  check(!r3.empty() && r3[0].dev.value && !r3[0].dev.delta, "no pairs: mean shown, no delta");
  check(!detail("run_slot_warn.json").extra.present && extra_rows(detail("run_slot_warn.json").extra).empty(),
        "no score_extra files: no panel");
}

// --- item 3: slots ---------------------------------------------------------------

void test_slots() {
  const RunDetail warn = detail("run_slot_warn.json");
  const RunDetail ctl = detail("run_slot_rebased.json");
  const RunDetail same = detail("run_slot_same.json");
  const RunDetail c3 = detail("run_c3_deleted_image.json");
  check(warn.slot.known && warn.slot.index && *warn.slot.index == 0 && warn.slot.cuda == "0" &&
            warn.slot.render_mode == "dynamic",
        "slot record");
  check(slot_badge(warn.slot) == "slot 0", "badge");
  check(slot_tip(warn.slot) == "slot 0 · http://127.0.0.1:8188 · cuda 0 · dynamic", "tip: " + slot_tip(warn.slot));
  check(slot_badge(c3.slot).empty() && slot_tip(c3.slot) == "slot not recorded", "unknown slot");

  check(slot_compare(warn) == SlotCompare::Mismatch, "warn: mismatch");
  check(slot_compare(ctl) == SlotCompare::Rebased, "ctl: rebased");
  check(slot_compare(same) == SlotCompare::Same, "same slot");
  check(slot_compare(c3) == SlotCompare::Unknown, "run older than the pool: unknown, no warning");
  const std::string w = slot_warning_text(warn);
  check(contains(w, "Base from a different slot, not rebased") && contains(w, "rendered on slot 0") &&
            contains(w, "base on an unknown slot") && contains(w, "Rebase"),
        "warning text: " + w);
  check(slot_warning_text(ctl).empty() && slot_warning_text(same).empty() && slot_warning_text(c3).empty(),
        "no warning for rebased, same and unknown");
  check(slot_rebased_text(ctl) ==
            "Rebased: compared against a re-render of the base on this run's slot "
            "(_agent_claude_c3_d4a_d5a/_slot0_full16).",
        "rebased note: " + slot_rebased_text(ctl));
  check(slot_rebased_text(warn).empty(), "no rebased note otherwise");

  // The rule itself (lab_paths.same_slot): same URL and render mode; unknown is never the same.
  SlotInfo a;
  a.known = true;
  a.index = 0;
  a.url = "http://127.0.0.1:8188";
  SlotInfo b = a;
  b.url = "http://127.0.0.1:8188/";
  check(same_slot(a, b), "trailing slash ignored");
  b.url = "http://127.0.0.1:8189";
  b.index = 1;
  check(!same_slot(a, b), "another URL");
  check(slot_compare(a, b, "", "") == SlotCompare::Mismatch, "known slots that differ: mismatch without a warning");
  check(slot_compare(a, b, "", "base/_slot0_full16") == SlotCompare::Rebased, "rebased wins");
  b = a;
  a.render_mode = "dynamic";
  b.render_mode = "static";
  check(!same_slot(a, b), "render modes differ");
  check(!same_slot(a, SlotInfo{}), "unknown is never the same");
  check(slot_compare(a, SlotInfo{}, "", "") == SlotCompare::Unknown, "no base slot record and no warning: not flagged");
  check(slot_compare(a, SlotInfo{}, "base rendered on another or an unknown slot", "") == SlotCompare::Mismatch,
        "the recorded warning flags it");

  // base_via.
  check(base_text(c3) == "Base: _dev8_t1_baseline_v2_20261130 (resolved through the journal)", base_text(c3));
  check(base_text(warn) == "Base: _agent_claude_c3_d4a_d5a", base_text(warn));
  RunDetail none;
  check(base_text(none) == "Base: (none recorded)", "no base");

  // List rows.
  std::vector<RunSummary> runs;
  parse_runs_json(fixture("runs_v2.json"), runs);
  int mismatch = 0;
  int rebased = 0;
  int known = 0;
  for (const auto& r : runs) {
    mismatch += slot_compare(r) == SlotCompare::Mismatch ? 1 : 0;
    rebased += slot_compare(r) == SlotCompare::Rebased ? 1 : 0;
    known += r.slot.known ? 1 : 0;
  }
  check(mismatch == 1 && rebased == 1 && known == 5, "one mismatch, one rebased, five runs with a slot");
}

void test_queue_slots_and_jobs() {
  GpuLockState state;
  check(parse_gpu_lock_state_json(fixture("gpu_lock_slots.json"), state), "gpu lock state parses");
  check(state.lock == "held" && state.pool.size() == 3 && state.pool[1].slot.cuda == "1" &&
            state.pool[2].lock == "held",
        "three slots");
  std::vector<LaunchJob> jobs;
  check(parse_jobs_json(fixture("jobs_slots.json"), jobs) && jobs.size() == 3, "jobs parse");
  const LaunchJob* a = nullptr;
  const LaunchJob* waiting = nullptr;
  for (const auto& j : jobs) {
    if (j.name == "_agent_claude_demo_cfg35_a") a = &j;
    if (j.status == "waiting_gpu") waiting = &j;
  }
  check(a && a->slot.known && a->slot.index && *a->slot.index == 0 && a->rebase && a->extra,
        "job a: slot 0, rebase and extra flags");
  check(waiting && !waiting->slot.known && !waiting->rebase, "the waiting job has no slot yet");

  const auto slots = slot_statuses(state, jobs);
  check(slots.size() == 3, "one row per slot");
  if (slots.size() == 3) {
    check(slots[0].tone == SlotTone::Job && slots[0].text == "slot 0 (cuda 0): running demo_cfg35_a",
          "slot 0: " + slots[0].text);
    check(slots[1].tone == SlotTone::Held && contains(slots[1].text, "slot 1 (cuda 1): held, not by a job"),
          "slot 1 held by someone else: " + slots[1].text);
    check(slots[2].tone == SlotTone::Job && slots[2].text == "slot 2 (cuda 2): scoring demo_dd30_b",
          "slot 2: " + slots[2].text);
  }
  check(jobs_waiting(jobs) == 1, "one job waiting");
  check(slot_summary_text(slots, jobs) == "3 slots: 3 busy, 0 free · 1 job waiting for a slot",
        slot_summary_text(slots, jobs));

  // Free slots, and a server that only knows the single lock.
  GpuLockState free_state;
  parse_gpu_lock_state_json(
      R"({"lock":"free","slots":[{"index":0,"url":"http://127.0.0.1:8188","cuda":null,"lock":"free"},)"
      R"({"index":1,"url":"http://127.0.0.1:8189","cuda":"1","lock":"free"}]})",
      free_state);
  const auto free_slots = slot_statuses(free_state, {});
  check(free_slots.size() == 2 && free_slots[0].tone == SlotTone::Free && free_slots[0].text == "slot 0: free" &&
            free_slots[1].text == "slot 1 (cuda 1): free",
        "free slots");
  check(slot_summary_text(free_slots, {}) == "2 slots: 0 busy, 2 free", slot_summary_text(free_slots, {}));
  GpuLockState old_state;
  check(parse_gpu_lock_state_json(R"({"lock":"held"})", old_state) && old_state.pool.empty(), "old reply parses");
  const auto old_slots = slot_statuses(old_state, {});
  check(old_slots.size() == 1 && old_slots[0].tone == SlotTone::Held && contains(old_slots[0].text, "GPU lock: held"),
        "old server: one row for the one lock");
  check(parse_gpu_lock_json(fixture("gpu_lock_slots.json")) == "held", "the older parser still reads the reply");
  GpuLockState bad;
  check(!parse_gpu_lock_state_json("<html>", bad) && slot_statuses(bad, {}).empty() &&
            slot_summary_text({}, {}) == "lock state unknown",
        "unreadable reply");
}

void test_launch_flags() {
  LaunchForm f;
  f.name = "g_cfg30b";
  f.agent = "claude";
  f.base = "_agent_claude_c3_d4a_d5a";
  f.shots = "all";
  f.edit = "w['cfg']=3.0";
  const std::string plain = launch_body_json(f);
  check(!contains(plain, "rebase") && !contains(plain, "extra"), "flags are not sent when unticked");
  f.rebase = true;
  check(contains(launch_body_json(f), "\"rebase\":true") && !contains(launch_body_json(f), "extra"), "rebase only");
  f.extra = true;
  check(contains(launch_body_json(f), "\"rebase\":true") && contains(launch_body_json(f), "\"extra\":true"), "both");
  check(validate_launch(f).empty(), "flags do not affect validation");

  f.edit = "w['cfg']={v}";
  const std::string sweep = sweep_body_json(f, {"3.0", "3.5"});
  check(contains(sweep, "\"rebase\":true") && contains(sweep, "\"extra\":true"), "sweep carries the flags");
  const auto jobs = expand_sweep(f, {"3.0", "3.5"});
  check(jobs.size() == 2 && jobs[1].rebase && jobs[1].extra, "each sweep job keeps the flags");
  f.rebase = false;
  f.extra = false;
  check(!contains(sweep_body_json(f, {"3.0"}), "rebase"), "sweep: not sent when unticked");
}

// --- item 4: seeds from the run's images, pipes, poll recovery -------------------

void test_seeds_from_images() {
  check(parse_shot_file("dev3_gym_s202.png") && parse_shot_file("dev3_gym_s202.png")->shot == "dev3_gym" &&
            parse_shot_file("dev3_gym_s202.png")->seed == 202,
        "shot file");
  check(parse_shot_file("dev5_cheer_stand_s606.png")->shot == "dev5_cheer_stand", "shot with underscores");
  check(!parse_shot_file("r3_same0.png") && !parse_shot_file("cs_t2C_d0.7_s101_ctrl_00001_.png") &&
            !parse_shot_file("dev1_cap_s101.jpg") && !parse_shot_file("_s101.png") && !parse_shot_file("x_s.png"),
        "other names are not shot files");

  const RunDetail other = detail("run_other_seeds.json");
  const std::vector<int> want = {101, 202, 303, 404, 505, 606};
  check(seeds_for(other) == want, "six seeds taken from the run's images");
  // Every one of the run's images is reachable on some shot × seed of the grid.
  int reachable = 0;
  for (const auto& shot : shots_for(other)) {
    for (int seed : seeds_for(other)) {
      const ImageRef ref = run_image_for(other, shot, seed);
      if (ref.set == ImageSet::Run) ++reachable;
    }
  }
  check(reachable == static_cast<int>(other.images.size()) && reachable == 30,
        "all 30 new renders have a tile (and so an T1 box)");
  check(run_image_for(other, "dev1_cap", 303).set == ImageSet::Run, "seed 303 is a new render");
  check(run_image_for(other, "dev1_cap", 101).set == ImageSet::Full16, "seed 101 is the base's image, reused");

  const RunDetail c3 = detail("run_c3_deleted_image.json");
  check(seeds_for(c3) == run_seeds(), "standard run: 101 and 202");
  RunDetail empty;
  check(seeds_for(empty) == run_seeds(), "nothing named by seed: the standard seeds");
  empty.base_images = {"dev1_cap_s7.png"};
  check(seeds_for(empty) == std::vector<int>{7}, "only base images: the base's seeds");

  // Names that are not <shot>_s<seed>.png still get a tile.
  RunDetail odd;
  odd.images = {"dev1_cap_s303.png", "r3_same0.png", "s0_B_warm.png"};
  odd.full16 = {"dev1_cap_s303.png", "sheet.png"};
  const std::vector<std::string> others = {"r3_same0.png", "s0_B_warm.png", "sheet.png"};
  check(other_images(odd) == others, "other images listed once, in order");
  check(seeds_for(odd) == std::vector<int>{303}, "seed 303 only");
  check(other_images(c3).empty(), "none in a standard run");

  // A shot that is not one of the eight dev shots is shown too.
  RunDetail extra_shot;
  extra_shot.images = {"night_alley_s101.png", "dev2_bucket_s101.png"};
  const auto shots = shots_for(extra_shot);
  check(shots.size() == 2 && shots[0] == "dev2_bucket" && shots[1] == "night_alley", "non-dev shot appended");
}

void test_poll_gate() {
  PollGate gate;
  const int g1 = gate.begin(3, 2);
  check(g1 == 1 && gate.pending == 3, "first round opens");
  check(!gate.finish(g1) && !gate.finish(g1), "two of three replies");
  check(gate.begin(3, 2) == -1 && gate.begin(3, 2) == -1, "ticks are skipped while a round is open");
  // The third reply never comes (a hung request): the next tick abandons the round.
  const int g2 = gate.begin(3, 2);
  check(g2 == 2 && gate.abandoned == 1 && gate.pending == 3, "stuck round abandoned, a new one opens");
  check(!gate.finish(g1), "a late reply of the abandoned round is ignored");
  check(gate.pending == 3, "…and does not count against the new round");
  check(!gate.finish(g2) && !gate.finish(g2) && gate.finish(g2), "the new round completes");
  check(gate.pending == 0 && !gate.finish(g2), "nothing more to finish");
  const int g3 = gate.begin(3, 2);
  check(g3 == 3 && gate.skipped == 0 && gate.abandoned == 1, "a healthy poller never abandons");
}

// --- item 5: deleted images and score coverage -----------------------------------

void test_missing_images_and_coverage() {
  const RunDetail c3 = detail("run_c3_deleted_image.json");
  const auto missing = missing_images(c3);
  check(missing.size() == 1 && missing[0].file == "dev3_gym_s202.png" && missing[0].in_note,
        "the deleted image is found and tied to the T1 note");
  check(is_missing(missing, "dev3_gym_s202.png") && !is_missing(missing, "dev3_gym_s101.png"), "is_missing");
  check(missing_images_text(c3) ==
            "1 image is missing from this run: dev3_gym_s202.png (named in the T1 note).",
        missing_images_text(c3));
  // The tile for it has no image to show.
  check(run_image_for(c3, "dev3_gym", 202).set == ImageSet::None &&
            run_image_for(c3, "dev3_gym", 101).set == ImageSet::Full16,
        "s202 has no image, s101 does");
  // Its scores were computed before the deletion.
  check(c3.scored_dev.run && *c3.scored_dev.run == 16 && c3.full16.size() == 15, "16 scored, 15 in the folder");
  check(coverage_text(c3) ==
            "DEV and EVAL scores cover 16 images but the folder holds 15: scored before the deletion.",
        coverage_text(c3));

  // A score over fewer images than the base's.
  RunDetail fewer = c3;
  fewer.scored_dev = {15, 16};
  fewer.scored_eval = {15, 16};
  check(coverage_text(fewer) ==
            "DEV and EVAL scores cover 15 images; the base's cover 16. The delta is not over the same images.",
        coverage_text(fewer));
  fewer.scored_eval = {16, 16};
  check(coverage_text(fewer) ==
            "DEV score covers 15 images; the base's covers 16. The delta is not over the same images. "
            "EVAL score covers 16 images but the folder holds 15: scored before the deletion.",
        coverage_text(fewer));
  // A rebased run was compared against the re-render, not the base's stored score.
  const RunDetail ctl = detail("run_slot_rebased.json");
  check(ctl.scored_dev.run && ctl.scored_dev.base && *ctl.scored_dev.run < *ctl.scored_dev.base, "ctl: 15 vs 16");
  check(!contains(coverage_text(ctl), "base's"), "rebased: no base-coverage claim: " + coverage_text(ctl));

  // Grid gaps without a note; a run on other seeds does not report the base's seeds.
  const RunDetail other = detail("run_other_seeds.json");
  const auto gaps = missing_images(other);
  check(gaps.size() == 3 && gaps[0].file == "dev3_gym_s202.png" && gaps[1].file == "dev3_gym_s404.png" &&
            gaps[2].file == "dev3_gym_s505.png" && !gaps[0].in_note,
        "three gaps in the 8 × 6 grid");
  check(contains(missing_images_text(other), "3 images are missing") &&
            contains(missing_images_text(other), "No T1 note names them."),
        missing_images_text(other));
  check(coverage_text(other) ==
            "DEV and EVAL scores cover 47 images but the folder holds 45: scored before the deletion.",
        coverage_text(other));

  // Complete runs: nothing missing.
  const RunDetail steps = detail("run_g_steps36_real.json");
  check(missing_images(steps).empty() && missing_images_text(steps).empty() && coverage_text(steps).empty(),
        "a complete run has nothing missing");

  // One shot re-rendered on extra seeds: the other shots are not reported.
  RunDetail ragged;
  for (const char* shot : {"dev1_cap", "dev2_bucket", "dev3_gym", "dev4_behind"}) {
    ragged.full16.push_back(shot_file(shot, 101));
    ragged.full16.push_back(shot_file(shot, 202));
    ragged.base_images.push_back(shot_file(shot, 101));
    ragged.base_images.push_back(shot_file(shot, 202));
  }
  ragged.images = {"dev3_gym_s303.png", "dev3_gym_s404.png"};
  check(missing_images(ragged).empty(), "ragged seed grid: no false gaps");
  // The base's image has no copy in the overlay.
  ragged.full16.erase(ragged.full16.begin());
  check(missing_images(ragged).size() == 1 && missing_images(ragged)[0].file == "dev1_cap_s101.png",
        "a base image with no copy is missing");
  // A note that cites a contact sheet does not invent an image.
  ragged.notes = {"checked on sheet_overview.png; dev9_new_s101.png removed"};
  const auto noted = missing_images(ragged);
  check(noted.size() == 2 && noted[1].file == "dev9_new_s101.png" && noted[1].in_note,
        "note names a shot file; the sheet is ignored");
}

}  // namespace

int main() {
  test_run_list_labels_and_filter();
  test_noise_aware_colouring();
  test_lineage_labels_and_board_filter();
  test_significance_text();
  test_extra_diagnostics();
  test_slots();
  test_queue_slots_and_jobs();
  test_launch_flags();
  test_seeds_from_images();
  test_poll_gate();
  test_missing_images_and_coverage();
  if (g_failures) {
    std::cerr << g_failures << " of " << g_checks << " checks failed\n";
    return 1;
  }
  std::cout << "research evidence: " << g_checks << " checks passed\n";
  return 0;
}
