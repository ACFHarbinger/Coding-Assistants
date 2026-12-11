// Qt-free tests for the Runs tab insight model (round 11m): lineage parse and
// forest order (cycle-safe), seed classes, leaderboard filter/sort, ComfyUI
// queue and GPU lock replies, sweep split/expand/validate/body, and the
// journal-row prefill (score text with U+2212). Fixtures: lineage.json was
// produced by GET /research/runs/lineage on a copy of a few real run folders
// (root rewritten), comfy_queue.json follows /research/comfy/queue.

#include <clocale>
#include <cmath>
#include <fstream>
#include <iostream>
#include <map>
#include <sstream>
#include <string>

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

std::string fixture(const std::string& name) {
  std::ifstream in(std::string(RP_RESEARCH_FIXTURE_DIR) + "/" + name, std::ios::binary);
  std::stringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

const LineageNode* find(const std::vector<LineageNode>& nodes, const std::string& name) {
  for (const auto& n : nodes) {
    if (n.name == name) return &n;
  }
  return nullptr;
}

LineageNode node(const std::string& name, const std::string& parent, std::optional<double> eval = {}) {
  LineageNode n;
  n.name = name;
  n.parent = parent;
  if (eval) {
    n.eval.present = true;
    n.eval.value = *eval;
  }
  return n;
}

void test_lineage_parse_and_order() {
  std::vector<LineageNode> nodes;
  std::string err;
  check(parse_lineage_json(fixture("lineage.json"), nodes, &err), "lineage parses: " + err);
  check(nodes.size() == 12, "12 nodes");
  const auto* c3 = find(nodes, "_agent_claude_c3_d4a_d5a");
  check(c3 && c3->parent == "_dev8_t1_baseline_v2_20261130" && c3->parent_via == "journal",
        "c3 parent via the journal");
  check(c3 && c3->verdict == "candidate" && c3->row_id == "c3" && c3->journal == "comfyui-style-recreation",
        "c3 verdict joined from the journal");
  check(c3 && near(c3->dev.value, 0.7549) && near(c3->dev.delta, 0.0041) && c3->dev.delta_from == "summary",
        "c3 DEV score + delta");
  const auto* g30 = find(nodes, "_agent_claude_g_cfg30");
  check(g30 && near(g30->dev.delta, -0.0003) && near(g30->eval.delta, 0.02), "g_cfg30 deltas");
  const auto* x1 = find(nodes, "_agent_x1_t1_cfg50_s4");
  check(x1 && !x1->dev.present && x1->seeds.size() == 4 && seed_class(*x1) == SeedClass::Other,
        "x1 scored on other seeds, no score");
  check(x1 && seeds_text(*x1) == "303/404/505/606", "seeds text");
  check(seed_class(*c3) == SeedClass::Standard && seeds_text(*c3) == "101/202", "standard seeds");
  LineageNode unknown;
  check(seed_class(unknown) == SeedClass::Unknown && seeds_text(unknown) == "?", "unknown seeds");
  const auto* gem = find(nodes, "_agent_gemini_a_d5_face_halfclosed");
  check(gem && lineage_agent(*gem) == "gemini_a", "gemini_a agent");

  const auto order = lineage_order(nodes);
  check(order.size() == nodes.size(), "order covers every node once");
  std::map<std::string, int> pos;
  for (size_t i = 0; i < order.size(); ++i) pos[nodes[order[i].node].name] = static_cast<int>(i);
  check(pos["_dev8_t1_baseline_v2_20261130"] < pos["_agent_claude_c3_d4a_d5a"] &&
            pos["_agent_claude_c3_d4a_d5a"] < pos["_agent_claude_g_cfg30"],
        "parents come before children");
  int roots = 0;
  for (const auto& r : order) roots += r.depth == 0 ? 1 : 0;
  check(roots == 3, "three roots (baseline, gemini, x1)");
  for (const auto& r : order) {
    if (nodes[r.node].name == "_agent_claude_g_cfg30") check(r.depth == 2, "g_cfg30 at depth 2");
    if (nodes[r.node].name == "_agent_claude_c3_d4a_d5a") check(r.children == 4, "c3 has 4 children");
  }

  // Cycle and dangling parent: every node still appears exactly once.
  std::vector<LineageNode> cyc = {node("a", "b"), node("b", "a"), node("c", "missing"), node("d", "c"),
                                  node("e", "e")};
  const auto co = lineage_order(cyc);
  check(co.size() == 5, "cycle-safe order emits each node once");
  std::map<std::string, int> depth;
  for (const auto& r : co) depth[cyc[r.node].name] = r.depth;
  check(depth["c"] == 0 && depth["d"] == 1 && depth["e"] == 0, "dangling parent and self-parent are roots");
  check((depth["a"] == 0) != (depth["b"] == 0), "a 2-cycle is entered once");

  check(!parse_lineage_json("{\"nope\":1}", nodes, &err), "missing nodes array refused");
  check(!parse_lineage_json("not json", nodes, &err), "bad JSON refused");
}

void test_verdict_tones() {
  check(verdict_tone("keep") == VerdictTone::Keep && verdict_tone("drop") == VerdictTone::Drop &&
            verdict_tone("Locked") == VerdictTone::Locked && verdict_tone("") == VerdictTone::None,
        "verdict tones");
  check(std::string(verdict_tone_hex(VerdictTone::Keep)) == "#26a65b" &&
            std::string(verdict_tone_hex(VerdictTone::None)).empty(),
        "verdict colours");
}

void test_leaderboard() {
  std::vector<LineageNode> nodes;
  parse_lineage_json(fixture("lineage.json"), nodes);
  LeaderboardFilter f;
  auto rows = leaderboard(nodes, f);
  sort_leaderboard(rows, BoardColumn::Eval, false);
  check(rows.front().name == "_agent_claude_g_cfg30", "EVAL desc: g_cfg30 first");
  check(rows.back().name == "_agent_x1_t1_cfg50_s4", "missing score last (desc)");
  sort_leaderboard(rows, BoardColumn::Eval, true);
  check(rows.front().name == "_agent_rogue_c2_ova_gloss" && rows.back().name == "_agent_x1_t1_cfg50_s4",
        "EVAL asc, missing still last");
  sort_leaderboard(rows, BoardColumn::DevDelta, false);
  check(rows.front().name == "_agent_claude_c3_d4a_d5a", "Δ DEV desc: c3 (+0.0041) first");
  check(rows[rows.size() - 1].name == "_agent_x1_t1_cfg50_s4" &&
            rows[rows.size() - 2].name == "_dev8_t1_baseline_v2_20261130",
        "runs without a delta last");
  sort_leaderboard(rows, BoardColumn::Verdict, true);
  check(rows.front().verdict == "candidate" && rows.back().verdict.empty(), "verdict sort, empty last");

  f.agent = "claude";
  check(leaderboard(nodes, f).size() == 7, "agent prefix claude");
  f.agent = "gem";
  check(leaderboard(nodes, f).size() == 1, "agent prefix gem matches gemini_a");
  f.agent = "(other)";
  check(leaderboard(nodes, f).size() == 1 && leaderboard(nodes, f)[0].name == "_dev8_t1_baseline_v2_20261130",
        "(other) = no agent");
  f = {};
  f.verdict = "candidate";
  check(leaderboard(nodes, f).size() == 4, "verdict candidate");
  f.verdict = "(none)";
  check(leaderboard(nodes, f).size() == 2, "(none) = not in a journal");
  f = {};
  f.seeds = LeaderboardFilter::Seeds::StandardOnly;
  check(leaderboard(nodes, f).size() == 11, "only 101/202");
  f.seeds = LeaderboardFilter::Seeds::OtherOnly;
  check(leaderboard(nodes, f).size() == 1, "other seeds");
  f = {};
  f.text = "CFG";
  check(leaderboard(nodes, f).size() == 4, "text filter over name/change (case-insensitive)");

  const auto verdicts = lineage_verdicts(nodes);
  check(!verdicts.empty() && verdicts.front() == "keep" && verdicts.back() == "(none)",
        "verdict choices in journal order, (none) last");
  const auto agents = lineage_agents(nodes);
  check(agents.back() == "(other)" && agents.front() == "claude", "agent choices");
  check(std::string(board_column_label(BoardColumn::EvalDelta)) == "Δ EVAL", "column label");
}

void test_queue() {
  ComfyQueue q;
  std::string err;
  check(parse_comfy_queue_json(fixture("comfy_queue.json"), q, &err), "queue parses: " + err);
  check(q.running == 1 && q.pending == 2 && q.items.size() == 3, "queue counts");
  check(q.items[0].state == "running" && q.items[0].number && *q.items[0].number == 94 && q.items[0].nodes == 13,
        "running item");
  check(comfy_queue_text(q) == "1 running, 2 pending · now: 76e25f72 (#94)", "queue text: " + comfy_queue_text(q));
  check(comfy_queue_text(ComfyQueue{}) == "idle (queue empty)", "idle text");
  check(!parse_comfy_queue_json("[]", q), "array refused");
  check(parse_gpu_lock_json("{\"lock\":\"held\"}") == "held" && parse_gpu_lock_json("{\"lock\":\"free\"}") == "free",
        "gpu lock");
  check(parse_gpu_lock_json("{\"lock\":\"maybe\"}").empty() && parse_gpu_lock_json("x").empty(),
        "gpu lock unknown");
}

void test_sweep() {
  const auto vals = split_sweep_values(" 3.0, 3.5 ,\n4.0;; ");
  check(vals == std::vector<std::string>({"3.0", "3.5", "4.0"}), "split values");
  LaunchForm t;
  t.name = "g_cfg";
  t.agent = "claude";
  t.base = "_agent_claude_c3_d4a_d5a";
  t.shots = "all";
  t.edit = "w['cfg']={v}";
  const auto jobs = expand_sweep(t, vals);
  check(jobs.size() == 3 && jobs[0].name == "g_cfg_1" && jobs[2].name == "g_cfg_3", "sweep names");
  check(jobs[1].edit == "w['cfg']=3.5" && launch_run_dir(jobs[1]) == "_agent_claude_g_cfg_2", "sweep edit");
  LaunchForm two = t;
  two.edit = "w['cfg']={v}; w['steps']=int({v}*10)";
  check(expand_sweep(two, {"3.0"})[0].edit == "w['cfg']=3.0; w['steps']=int(3.0*10)", "every {v} replaced");
  check(validate_sweep(t, vals).empty(), "valid sweep");
  LaunchForm no_v = t;
  no_v.edit = "w['cfg']=3.0";
  check(validate_sweep(no_v, vals).find("{v}") != std::string::npos, "template needs {v}");
  check(!validate_sweep(t, {}).empty(), "values required");
  std::vector<std::string> many;
  for (int i = 0; i < kSweepMax + 1; ++i) many.push_back(std::to_string(i));
  check(validate_sweep(t, many).find("capped at 12") != std::string::npos, "cap 12");
  many.pop_back();
  check(validate_sweep(t, many).empty(), "12 is fine");
  check(validate_sweep(t, {"3.0", "3.0"}).find("twice") != std::string::npos, "duplicates refused");
  check(validate_sweep(t, vals, {"_agent_claude_g_cfg_2"}).find("g_cfg_2") != std::string::npos,
        "existing run caught per job");
  LaunchForm bad = t;
  bad.name = "../x";
  check(!validate_sweep(bad, vals).empty(), "bad name refused");
  check(sweep_body_json(t, {"3.0", "3.5"}) ==
            "{\"name\":\"g_cfg\",\"agent\":\"claude\",\"base\":\"_agent_claude_c3_d4a_d5a\",\"shots\":\"all\","
            "\"template\":\"w['cfg']={v}\",\"values\":[\"3.0\",\"3.5\"]}",
        "sweep body: " + sweep_body_json(t, {"3.0", "3.5"}));
}

void test_journal_row_from_run() {
  check(run_short_id("_agent_claude_g_cfg30") == "g_cfg30", "short id");
  check(run_short_id("_agent_gemini_a_d5_face_halfclosed") == "d5_face_halfclosed", "short id gemini_a");
  check(run_short_id("_agent_codex_x", "codex") == "x", "short id with agent");
  check(run_short_id("_dev8_t1_baseline_v2_20261130") == "_dev8_t1_baseline_v2_20261130", "non-agent name kept");

  MetricPair p;
  p.base = 0.7549;
  p.value = 0.7546;
  check(journal_score_text(p) == "0.7546 (\xe2\x88\x92" "0.0003)", "negative delta uses U+2212");
  p.value = 0.75501;
  check(journal_score_text(p) == "0.7550 (+0.0001)", "positive delta, 4 decimals of rounded values");
  p.value = 0.7549;
  check(journal_score_text(p) == "0.7549 (+0.0000)", "zero delta is +0.0000");
  MetricPair only;
  only.value = 0.7;
  check(journal_score_text(only) == "0.7000", "no base: value only");
  check(journal_score_text(std::nullopt).empty(), "no score: empty (form sends —)");
  check(journal_shots_text("dev5_cheer_stand,dev3_gym") == "dev3_gym, dev5_cheer_stand", "shots text");
  check(journal_shots_text("all") == "all", "all shots");

  RunDetail d;
  std::string err;
  check(parse_run_detail_json(fixture("run_detail.json"), d, &err), "run detail parses");
  d.shots = "dev3_gym";
  d.change = "add_neg('dev3_gym', 'calm')\nw['cfg']=3.0 | x";
  std::vector<ExperimentRow> rows(1);
  rows[0].id = "c3";
  rows[0].run = "_agent_claude_c3_d4a_d5a";
  const AddRowForm f = journal_row_from_run(d, rows);
  check(f.id == "d3n_neg_calm", "prefill ID");
  check(f.base == "c3", "base mapped to the journal ID that cites the base run");
  check(f.shots == "dev3_gym", "prefill shots");
  // The pipe stays: the server escapes it when it writes the row (it is not turned into '/').
  check(f.change == "add_neg('dev3_gym', 'calm'); w['cfg']=3.0 | x", "change on one line, pipe kept: " + f.change);
  check(f.dev == "0.7546 (\xe2\x88\x92" "0.0003)", "prefill DEV: " + f.dev);
  check(f.eval == "0.6740 (+0.0072)", "prefill EVAL: " + f.eval);
  check(f.run == "_agent_claude_d3n_neg_calm" && f.verdict.empty(), "run set, verdict left empty");
  const AddRowForm g = journal_row_from_run(d);
  check(g.base == "_agent_claude_c3_d4a_d5a", "base stays the run name when no row cites it");
  AddRowForm ok = f;
  ok.verdict = "pending";
  check(validate_add_row(ok).empty(), "prefilled form validates once a verdict is picked");
  check(validate_add_row(f) == "Pick a verdict.", "verdict left for the user");
}

void test_score_text_ignores_locale() {
  // The dashboard runs under the user's LC_NUMERIC; a comma decimal must not leak
  // into scores (the journal lint rejects "0,7549").
  const char* comma_locales[] = {"pt_PT.UTF-8", "de_DE.UTF-8", "fr_FR.UTF-8"};
  bool tried = false;
  for (const char* loc : comma_locales) {
    if (std::setlocale(LC_NUMERIC, loc)) {
      tried = true;
      MetricPair p;
      p.base = 0.7549;
      p.value = 0.7546;
      check(format_score(0.7549) == "0.7549", std::string("format_score under ") + loc);
      check(journal_score_text(p) == "0.7546 (\xe2\x88\x92" "0.0003)", std::string("journal score under ") + loc);
      break;
    }
  }
  std::setlocale(LC_ALL, "C");
  if (!tried) std::cout << "note: no comma-decimal locale installed; locale check skipped\n";
}

}  // namespace

int main() {
  std::setlocale(LC_ALL, "C");
  test_lineage_parse_and_order();
  test_verdict_tones();
  test_leaderboard();
  test_queue();
  test_sweep();
  test_journal_row_from_run();
  test_score_text_ignores_locale();
  if (g_failures) {
    std::cerr << "research_insights_tests: " << g_failures << " of " << g_checks << " checks FAILED\n";
    return 1;
  }
  std::cout << "research_insights_tests: ALL PASS (" << g_checks << " checks)\n";
  return 0;
}
