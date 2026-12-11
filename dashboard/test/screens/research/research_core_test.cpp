// Qt-free tests for the Research screen model, on the committed JSON fixtures
// (generated from docs/design/journals/comfyui_style_recreation.md and the
// shared research API contract).

#include <clocale>
#include <cmath>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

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

bool near(std::optional<double> v, double want) {
  return v && std::fabs(*v - want) < 1e-9;
}

std::string fixture(const std::string& name) {
  std::ifstream in(std::string(RP_RESEARCH_FIXTURE_DIR) + "/" + name, std::ios::binary);
  std::stringstream ss;
  ss << in.rdbuf();
  if (ss.str().empty()) {
    std::cerr << "missing fixture " << name << "\n";
    std::exit(2);
  }
  return ss.str();
}

const ExperimentRow* find_row(const std::vector<ExperimentRow>& rows, const std::string& id) {
  for (const auto& r : rows) {
    if (r.id == id) return &r;
  }
  return nullptr;
}

void test_journal_list() {
  std::vector<JournalSummary> js;
  std::string err;
  check(parse_journals_json(fixture("journals.json"), js, &err), "parse journals: " + err);
  check(js.size() == 2, "two journals in fixture");
  check(js[0].id == "comfyui-style-recreation" && js[0].status == "active" && js[0].rows == 42,
        "first journal summary fields");
  check(js[1].candidate.empty() && js[1].errors == 1, "null candidate -> empty, errors count");
  check(journal_status_tone(js[0].status) == StatusTone::Active, "active tone");
  check(journal_status_tone("paused") == StatusTone::Paused, "paused tone");
  check(journal_status_tone("Closed") == StatusTone::Closed, "closed tone (case-insensitive)");
  check(journal_status_tone("draft") == StatusTone::Other, "other tone");
  std::vector<JournalSummary> bad;
  check(!parse_journals_json("{not json", bad), "bad JSON rejected");
  check(!parse_journals_json("{\"x\":1}", bad), "missing journals array rejected");
}

void test_journal_detail_and_table() {
  JournalDetail d;
  std::string err;
  check(parse_journal_detail_json(fixture("journal_comfyui_style_recreation.json"), d, &err),
        "parse journal detail: " + err);
  check(d.id == "comfyui-style-recreation", "detail id");
  check(d.front("status") == "active" && !d.front("candidate").empty(), "front matter lookup");
  check(d.sections.size() == 7 && d.sections[0].heading == "Goal" &&
            d.sections[6].heading == "Open questions and future work",
        "seven sections in README order");
  check(d.sessions.size() == 5, "five log sessions");
  check(d.sessions[0].title == "Global-knob scout on c3 (Claude Cross)" &&
            d.sessions[0].date == "2026-11-30",
        "newest session first");
  const auto rows = d.all_rows();
  check(rows.size() == 42, "42 experiment rows");

  const auto* g = find_row(rows, "g_cfg30");
  check(g != nullptr, "g_cfg30 present");
  if (g) {
    check(g->dev.present && near(g->dev.value, 0.7546) && near(g->dev.delta, -0.0003),
          "g_cfg30 DEV value/delta (Unicode minus parsed upstream)");
    check(near(g->eval.value, 0.6868) && near(g->eval.delta, 0.02), "g_cfg30 EVAL");
    check(is_bold_cell(g->eval.text) && !is_bold_cell(g->dev.text), "bold EVAL cell detected");
    check(strip_markdown_inline(g->eval.text) == "0.6868 (+0.0200)", "strip ** from score");
    check(strip_markdown_inline(g->change) == "cfg 5.0 → 3.0", "strip backticks from change");
    check(g->verdict == "candidate" && g->run == "_agent_claude_g_cfg30", "verdict and run");
    check(g->session_anchor == d.sessions[0].anchor, "row carries session anchor");
  }
  const auto* j3 = find_row(rows, "j3");
  check(j3 && !j3->dev.present && !j3->eval.present, "em-dash cells are null");
  const auto* c1 = find_row(rows, "c1");
  check(c1 && c1->dev.present && near(c1->dev.value, 0.7533) && !c1->dev.delta,
        "score without delta");
  const auto* d6c = find_row(rows, "d6c");
  check(d6c && d6c->verdict.empty() && d6c->verdict_text == "visual-vs-metric call",
        "non-verdict cell keeps text, empty verdict");
  const auto* d3n = find_row(rows, "d3n");
  check(d3n && d3n->verdict == "drop" &&
            d3n->verdict_text.find("T1") != std::string::npos,
        "verdict is the first allowed word, text kept");

  // --- filtering
  RowFilter f;
  f.verdict = "candidate";
  auto cand = filter_rows(rows, f);
  check(cand.size() == 5, "five candidate rows (g_cfg30/35/4, x7a, c3)");
  f = {};
  f.shots = "all";
  auto all_shots = filter_rows(rows, f);
  for (const auto& r : all_shots) check(r.shots == "all", "shots=all is exact");
  check(!all_shots.empty(), "some rows on all shots");
  f = {};
  f.shots = "dev5";
  auto dev5 = filter_rows(rows, f);
  check(find_row(dev5, "d5a") && find_row(dev5, "j7") && !find_row(dev5, "g_cfg30"),
        "shots substring filter");
  f = {};
  f.base = "C3";
  auto on_c3 = filter_rows(rows, f);
  check(on_c3.size() == 14, "14 rows on base c3 (case-insensitive)");
  f = {};
  f.text = "CFG";
  auto cfg = filter_rows(rows, f);
  check(find_row(cfg, "g_cfg45") && !find_row(cfg, "d4a"), "text filter over change");
  f = {};
  f.text = "Round 11j";
  check(filter_rows(rows, f).size() == 19, "text filter over session title");
  f = {};
  f.verdict = "drop";
  f.base = "c3";
  f.text = "refstyle";
  check(filter_rows(rows, f).size() == 2, "combined filters");

  const auto bases = distinct_bases(rows);
  check(!bases.empty() && bases[0] == "c3", "distinct bases first-seen order");

  // --- sorting
  auto sorted = rows;
  sort_rows(sorted, RowColumn::Eval, false);
  check(sorted.front().id == "g_cfg30", "EVAL desc -> g_cfg30 first");
  check(!sorted.back().eval.present, "missing EVAL sorts last (desc)");
  sort_rows(sorted, RowColumn::Eval, true);
  check(sorted.front().id == "j13", "EVAL asc -> j13 (0.5872) first");
  check(!sorted.back().eval.present, "missing EVAL sorts last (asc)");
  sort_rows(sorted, RowColumn::Dev, false);
  check(sorted.front().id == "g_cfg35", "DEV desc -> g_cfg35 first");
  sort_rows(sorted, RowColumn::Id, true);
  check(sorted.front().id == "c1", "ID asc");
  sort_rows(sorted, RowColumn::Session, true);
  check(sorted.front().session_date == "2026-11-29" || sorted.front().session_date == "2026-11-30",
        "session sort by date");
  std::string labels;
  for (int c = 0; c < static_cast<int>(RowColumn::Count); ++c) {
    labels += row_column_label(static_cast<RowColumn>(c));
    labels += ",";
  }
  check(labels == "Session,ID,Base,Shots,Change,DEV,EVAL,Verdict,Run,", "column labels");
}

void test_colouring() {
  check(delta_tone(std::optional<double>(0.02)) == DeltaTone::Positive, "positive delta green");
  check(delta_tone(std::optional<double>(-0.0003)) == DeltaTone::Negative, "negative delta red");
  check(delta_tone(std::optional<double>(0.0)) == DeltaTone::Neutral, "zero delta neutral");
  check(delta_tone(std::nullopt) == DeltaTone::None, "no delta");
  ScoreCell missing;
  check(delta_tone(missing) == DeltaTone::None, "missing cell has no tone");
  check(row_highlight("keep") == RowHighlight::Keep, "keep highlighted");
  check(row_highlight("candidate") == RowHighlight::Candidate, "candidate highlighted");
  check(row_highlight("locked") == RowHighlight::Locked, "locked highlighted");
  check(row_highlight("drop") == RowHighlight::None, "drop not highlighted");
  check(format_delta(0.02) == "+0.0200", "format positive delta");
  check(format_delta(-0.0003) == "−0.0003", "format negative delta with U+2212");
  check(format_delta(0.0) == "±0.0000", "format zero delta");
  check(format_score(0.75461) == "0.7546", "format score");
}

void test_forms() {
  AddRowForm f;
  check(validate_add_row(f).find("ID") != std::string::npos, "empty form -> ID required");
  f.id = "g_cfg30b";
  f.base = "c3";
  f.shots = "all";
  f.change = "`cfg` 5.0 → 3.0 on seeds 303/404";
  f.verdict = "pending";
  f.run = "_agent_claude_g_cfg30b";
  check(validate_add_row(f).empty(), "valid row: " + validate_add_row(f));
  check(!validate_add_row(f, {"x", "G_CFG30B"}).empty(), "duplicate id caught (case-insensitive)");
  auto bad = f;
  bad.verdict = "maybe";
  check(validate_add_row(bad).find("Verdict") != std::string::npos, "bad verdict");
  bad = f;
  bad.change = "a | b";
  check(validate_add_row(bad).empty(), "pipe allowed in Change (the server escapes it)");
  check(add_row_body_json(bad).find("\"change\":\"a | b\"") != std::string::npos, "pipe sent as written");
  bad = f;
  bad.id = "a|b";
  check(!validate_add_row(bad).empty(), "pipe rejected in the other cells");
  bad = f;
  bad.run = " ";
  check(!validate_add_row(bad).empty(), "run required");
  auto locked = f;
  locked.verdict = "locked";
  check(validate_add_row(locked).empty(), "locked is a valid verdict (overseer decides)");
  const std::string body = add_row_body_json(f);
  check(body.find("\"dev\":\"—\"") != std::string::npos, "blank DEV becomes em dash");
  check(body.find("session_anchor") == std::string::npos, "no anchor -> newest session");
  f.session_anchor = "2026-11-30-global";
  check(add_row_body_json(f).find("\"session_anchor\":\"2026-11-30-global\"") != std::string::npos,
        "anchor passed through");

  NewSessionForm s;
  s.date = "2026-12-01";
  check(!validate_new_session(s).empty(), "title required");
  s.title = "Seed re-check (Rogue Play Cross)";
  check(validate_new_session(s).empty(), "valid session");
  s.date = "1/12/2026";
  check(!validate_new_session(s).empty(), "bad date");
  s.date = "2026-12-01";
  s.narrative = "line1\nline2";
  check(new_session_body_json(s).find("\"narrative\":\"line1\\nline2\"") != std::string::npos,
        "narrative escaped");

  check(server_error_message(fixture("error_409.json")) == "duplicate row id: g_cfg30",
        "server error extracted");
  check(server_error_message("<html>") .empty(), "non-JSON error -> empty");
}

void test_runs() {
  std::vector<RunSummary> runs;
  std::string root;
  std::string err;
  check(parse_runs_json(fixture("runs.json"), runs, &root, &err), "parse runs: " + err);
  check(runs.size() == 5 && root == "temp/ref-frames/runs", "five runs, root");
  check(runs[0].dev.present && near(runs[0].dev.delta, -0.0003) && near(runs[0].eval.value, 0.6868),
        "run triple");
  check(!runs[4].dev.present && runs[4].eval.present && !runs[4].eval.delta, "null dev, no base");
  check(!run_needs_attention(runs[0]), "fully checked run has no badge");
  check(run_needs_attention(runs[1]), "T1 note -> badge");
  check(run_needs_attention(runs[3]), "unchecked images -> badge");

  const auto agents = run_agents(runs);
  check(agents.size() == 3 && agents[0] == "claude" && agents[1] == "codex" &&
            agents[2] == "(other)",
        "agent list");
  RunFilter f;
  f.agent = "claude";
  check(filter_runs(runs, f).size() == 3, "agent filter");
  f.agent = "(other)";
  check(filter_runs(runs, f).size() == 1, "other agent filter");
  f = {};
  f.text = "BIKINI";
  check(filter_runs(runs, f).size() == 1, "search filter");
  RunSummary noagent;
  noagent.name = "_agent_gemini_a_form1_warm";
  check(run_agent_of(noagent) == "gemini", "agent from name prefix");

  auto sorted = runs;
  std::swap(sorted[0], sorted[4]);
  sort_runs_newest_first(sorted);
  check(sorted[0].name == "_agent_claude_g_cfg30", "newest first");

  RunDetail d;
  check(parse_run_detail_json(fixture("run_detail.json"), d, &err), "parse run detail: " + err);
  check(d.base == "_agent_claude_c3_d4a_d5a" && d.notes.size() == 1, "detail base + notes");
  auto comp = d.metric("dev", "composite_score");
  check(comp && near(comp->base, 0.7549) && near(comp->value, 0.7546), "composite pair");
  const auto order = metric_order(d);
  check(order.size() == 5 && order[0] == "composite_score" && order[4] == "cel_low_zdist",
        "metric order composite first");
  check(near(d.shot_delta("dev", "dev3_gym_s202.png"), -0.131), "shot delta");
  check(metric_delta_tone("cel_low_zdist", 0.003) == DeltaTone::Negative &&
            metric_delta_tone("dino_cos", 0.003) == DeltaTone::Positive,
        "cel_low_zdist rising is bad, dino_cos rising is good");
  check(!d.shot_delta("dev", "dev1_cap_s101.png"), "no delta for untouched shot");
  const auto shots = shots_for(d);
  check(shots.size() == 8 && shots[2] == "dev3_gym", "eight shots in canonical order");
  auto r1 = run_image_for(d, "dev3_gym", 101);
  check(r1.set == ImageSet::Run && r1.file == "dev3_gym_s101.png", "new render from images/");
  auto r2 = run_image_for(d, "dev1_cap", 202);
  check(r2.set == ImageSet::Full16, "untouched shot falls back to full16");
  auto b = base_image_for(d, "dev3_gym", 202);
  check(b.set == ImageSet::Base, "base image");
  auto og = og_image_for(d, "dev5_cheer_stand");
  check(og.set == ImageSet::Og && og.file == "dev5_cheer_stand", "og by shot name");
  check(image_route(d.name, r1) ==
            "/research/runs/_agent_claude_d3n_neg_calm/image?file=dev3_gym_s101.png&set=run",
        "image route");
  check(image_route(d.name, ImageRef{}).empty(), "no route for missing image");
  check(url_encode_component("a b/c") == "a%20b%2Fc", "url encode");
  check(d.t1.at("dev3_gym_s101.png"), "t1 map");
  check(t1_put_body_json({{"dev1_cap_s101.png", true}, {"dev1_cap_s202.png", false}}) ==
            "{\"dev1_cap_s101.png\":true,\"dev1_cap_s202.png\":false}",
        "t1 PUT body");
  T1BatchPreview preview;
  check(parse_t1_batch_preview(
            "{\"shot\":\"shotA\",\"seed\":101,\"file\":\"shotA_s101.png\",\"count\":2,"
            "\"already_checked\":1,\"would_mark\":1,\"images\":["
            "{\"run\":\"runA\",\"file\":\"shotA_s101.png\",\"checked\":false},"
            "{\"run\":\"runB\",\"file\":\"shotA_s101.png\",\"checked\":true}]}",
            preview) &&
            preview.would_mark == 1 && preview.images[0].run == "runA" && !preview.images[0].checked,
        "t1 batch preview parse");
  check(t1_batch_summary(preview).find("1 image") != std::string::npos, "t1 batch summary");
  check(t1_batch_preview_path("shotA", 101) == "/research/runs/t1-batch?shot=shotA&seed=101",
        "t1 batch preview path");
  check(!parse_t1_batch_preview(
            "{\"shot\":\"shotA\",\"seed\":101,\"file\":\"shotA_s101.png\",\"count\":2,"
            "\"already_checked\":1,\"would_mark\":1,\"images\":[]}",
            preview),
        "preview count must match the image list");
  T1BatchResult applied;
  check(parse_t1_batch_result(
            "{\"batch_id\":\"12345678-1234-1234-1234-1234567890ab\",\"shot\":\"shotA\","
            "\"seed\":101,\"file\":\"shotA_s101.png\",\"count\":2,\"already_checked\":1,"
            "\"marked\":1}",
            applied) && applied.marked == 1 && applied.batch_id.size() == 36,
        "t1 batch result parse");
  check(!parse_t1_batch_result(
            "{\"shot\":\"shotA\",\"seed\":101,\"file\":\"shotA_s101.png\",\"marked\":1}", applied),
        "a mark without a batch id is rejected");
  T1BatchUndo undone;
  check(parse_t1_batch_undo(
            "{\"batch_id\":\"12345678-1234-1234-1234-1234567890ab\",\"undone\":true,\"restored\":1}",
            undone) && undone.restored == 1,
        "t1 batch undo parse");
  check(d.config_json.find("\"cfg\": 5") != std::string::npos, "config pretty dump");

  // Score-JSON fallback shape: plain numbers, no base.
  RunDetail fb;
  check(parse_run_detail_json(
            "{\"name\":\"x\",\"scores\":{\"dev\":{\"composite_score\":0.71}}}", fb),
        "fallback parse");
  auto fc = fb.metric("dev", "composite_score");
  check(fc && !fc->base && near(fc->value, 0.71), "fallback metric has no base");
}

void test_launch() {
  LaunchForm f;
  check(!validate_launch(f).empty(), "empty launch invalid");
  f.name = "g_cfg30b";
  f.agent = "Claude";
  f.base = "_agent_claude_c3_d4a_d5a";
  f.shots = "";
  f.edit = "w['cfg']=3.0";
  check(validate_launch(f).empty(), "valid launch: " + validate_launch(f));
  check(launch_run_dir(f) == "_agent_claude_g_cfg30b", "run dir name");
  check(!validate_launch(f, {"_agent_claude_g_cfg30b"}).empty(), "existing run rejected");
  auto bad = f;
  bad.name = "../evil";
  check(!validate_launch(bad).empty(), "path-like name rejected");
  bad = f;
  bad.shots = "dev3_gym, dev9_nope";
  check(validate_launch(bad).find("dev9_nope") != std::string::npos, "unknown shot named");
  bad = f;
  bad.edit = "  ";
  check(!validate_launch(bad).empty(), "edit required");
  bad = f;
  bad.base = "";
  check(!validate_launch(bad).empty(), "base required");
  bad = f;
  bad.agent = "bad agent";
  check(!validate_launch(bad).empty(), "agent charset");
  check(normalize_shots(" dev5_cheer_stand,dev3_gym ,dev3_gym") == "dev3_gym,dev5_cheer_stand",
        "shots normalized to canonical order, de-duplicated");
  check(normalize_shots("ALL") == "all", "all normalized");
  const std::string body = launch_body_json(f);
  check(body == "{\"name\":\"g_cfg30b\",\"agent\":\"claude\",\"base\":\"_agent_claude_c3_d4a_d5a\","
                "\"shots\":\"all\",\"edit\":\"w['cfg']=3.0\"}",
        "launch body: " + body);

  LaunchJob j;
  check(parse_job_json(fixture("job_queued.json"), j), "parse queued job");
  check(j.id == "job-0001" && j.status == "queued" && !j.has_result && j.log_tail.size() == 1,
        "queued job fields");
  check(!job_is_terminal(j.status), "queued not terminal");
  check(parse_job_json(fixture("job_done.json"), j), "parse done job");
  check(job_is_terminal(j.status) && j.has_result && near(j.result_eval.delta, 0.0202),
        "done job result");
  std::vector<LaunchJob> jobs;
  check(parse_jobs_json("{\"jobs\":[{\"id\":\"a\",\"status\":\"running\"},{\"x\":1}]}", jobs) &&
            jobs.size() == 1,
        "jobs list skips malformed");
  const std::string e503 = launch_error_text(503, fixture("error_503.json"));
  check(e503.find("ComfyUI is down") == 0 && e503.find("system_stats") != std::string::npos,
        "503 message names ComfyUI and keeps server detail");
  check(launch_error_text(400, "{\"error\":\"bad shots\"}") == "HTTP 400: bad shots", "400 text");
  check(launch_error_text(0, "").find("unreachable") != std::string::npos, "network error text");
}

// The Qt application object applies the environment locale; under a decimal-comma
// LC_NUMERIC (e.g. pt_PT) strtod-based parsing rejected "0.7546".
void test_decimal_comma_locale() {
  const char* candidates[] = {"pt_PT.UTF-8", "de_DE.UTF-8", "fr_FR.UTF-8", "pt_PT.utf8", "de_DE.utf8"};
  const char* applied = nullptr;
  for (const char* loc : candidates) {
    if (std::setlocale(LC_NUMERIC, loc)) {
      applied = loc;
      break;
    }
  }
  if (!applied) {
    std::cout << "note: no decimal-comma locale installed; locale check skipped\n";
    return;
  }
  JournalDetail d;
  check(parse_journal_detail_json(fixture("journal_comfyui_style_recreation.json"), d),
        std::string("journal parses under LC_NUMERIC=") + applied);
  const auto rows = d.all_rows();
  const auto* g = find_row(rows, "g_cfg30");
  check(g && near(g->eval.value, 0.6868), "decimals parsed under decimal-comma locale");
  std::setlocale(LC_NUMERIC, "C");
}

}  // namespace

int main() {
  test_decimal_comma_locale();
  test_journal_list();
  test_journal_detail_and_table();
  test_colouring();
  test_forms();
  test_runs();
  test_launch();
  if (g_failures) {
    std::cerr << "research_core_tests: " << g_failures << " of " << g_checks << " checks failed\n";
    return 1;
  }
  std::cout << "research_core_tests: ALL PASS (" << g_checks << " checks)\n";
  return 0;
}
