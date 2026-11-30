// Qt-free tests for the Research / Graphs core: parse, refuse UI format,
// validate, layout determinism, typed edits, byte-stable round trip, diff.

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <map>
#include <string>
#include <vector>

#include "dashboard/screens/research/graphs/research_graphs_core.hpp"

namespace rg = rp::dashboard::research_graphs;

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "RESEARCH GRAPHS CORE FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::filesystem::path here() { return std::filesystem::path(__FILE__).parent_path(); }
std::filesystem::path fixture(const std::string& name) { return here() / "fixtures" / name; }
std::filesystem::path repo_root() {
  // graphs/test -> graphs -> research -> screens -> dashboard -> repo
  return here().parent_path().parent_path().parent_path().parent_path().parent_path();
}

std::string read_file(const std::filesystem::path& path) {
  std::ifstream in(path, std::ios::binary);
  check(in.good(), "open " + path.string());
  return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

rg::Workflow load(const std::string& name) {
  rg::Workflow wf;
  std::string err;
  check(rg::parse_workflow(read_file(fixture(name)), &wf, &err), "parse " + name + ": " + err);
  return wf;
}

rg::ObjectInfo load_info() {
  rg::ObjectInfo info;
  std::string err;
  check(rg::parse_object_info(read_file(fixture("object_info_min.json")), &info, &err), "object_info: " + err);
  return info;
}

bool has_issue(const std::vector<rg::Issue>& issues, rg::Severity sev, const std::string& node,
               const std::string& needle) {
  return std::any_of(issues.begin(), issues.end(), [&](const rg::Issue& i) {
    return i.severity == sev && i.node_id == node && i.message.find(needle) != std::string::npos;
  });
}

std::string dump(const std::vector<rg::Issue>& issues) {
  std::string s;
  for (const auto& i : issues) s += "\n  " + rg::format_issue(i);
  return s;
}

std::map<std::string, rg::NodeLayout> by_id(const std::vector<rg::NodeLayout>& l) {
  std::map<std::string, rg::NodeLayout> m;
  for (const auto& n : l) m[n.id] = n;
  return m;
}

void test_parse_small() {
  const rg::Workflow wf = load("small_api.json");
  const std::vector<std::string> want_ids = {"4", "6", "7", "5", "3", "8", "9"};
  std::vector<std::string> ids;
  for (const auto& n : wf.nodes()) ids.push_back(n.id);
  check(ids == want_ids, "small: node ids in document order");
  check(wf.edges().size() == 9, "small: 9 edges, got " + std::to_string(wf.edges().size()));

  const rg::GraphNode* ks = wf.node("3");
  check(ks && ks->class_type == "KSampler" && ks->title == "KSampler", "small: KSampler node + title");
  check(wf.node("5") && wf.node("5")->title.empty(), "small: no _meta -> empty title");
  if (ks) {
    const auto* seed = ks->input("seed");
    check(seed && !seed->is_link && seed->type == rg::LiteralType::Int &&
              seed->display == "18446744073709551615",
          "small: 64-bit seed kept as integer text");
    const auto* cfg = ks->input("cfg");
    check(cfg && cfg->type == rg::LiteralType::Float && cfg->display == "7.5", "small: cfg float");
    const auto* den = ks->input("denoise");
    check(den && den->type == rg::LiteralType::Float && den->display == "1.0", "small: denoise 1.0 stays float");
    const auto* model = ks->input("model");
    check(model && model->is_link && model->link_node == "4" && model->link_output == 0, "small: model link");
    const auto* sn = ks->input("sampler_name");
    check(sn && sn->type == rg::LiteralType::String, "small: sampler_name string");
  }
  const rg::GraphNode* vae = wf.node("8");
  check(vae && vae->input("vae") && vae->input("vae")->link_output == 2, "small: vae link index 2");

  check(wf.node("4")->category == rg::NodeCategory::Loader, "cat: checkpoint loader");
  check(wf.node("6")->category == rg::NodeCategory::Conditioning, "cat: text encode");
  check(wf.node("3")->category == rg::NodeCategory::Sampling, "cat: ksampler");
  check(wf.node("5")->category == rg::NodeCategory::LatentImage, "cat: empty latent");
  check(wf.node("8")->category == rg::NodeCategory::LatentImage, "cat: vae decode");
  check(wf.node("9")->category == rg::NodeCategory::Output, "cat: save image");
}

void test_refusals() {
  rg::Workflow wf;
  std::string err;
  check(!rg::parse_workflow(read_file(fixture("ui_format.json")), &wf, &err), "ui: refused");
  check(err.find("UI-format") != std::string::npos && err.find("Save (API Format)") != std::string::npos,
        "ui: message names the fix: " + err);

  const auto seg = repo_root() / "pipeline" / "data" / "comfyui" / "workflows" / "character_portrait.v1.json";
  if (std::filesystem::exists(seg)) {
    err.clear();
    check(!rg::parse_workflow(read_file(seg), &wf, &err), "segments: refused");
    check(err.find("segment template") != std::string::npos, "segments: message: " + err);
  }

  err.clear();
  check(!rg::parse_workflow("{\"1\": {\"class_type\": \"X\", ", &wf, &err), "bad json refused");
  check(err.find("Not valid JSON") != std::string::npos && err.find("line") != std::string::npos,
        "bad json: position in message: " + err);
  err.clear();
  check(!rg::parse_workflow("{}", &wf, &err) && err.find("non-empty") != std::string::npos, "empty refused");
  err.clear();
  check(!rg::parse_workflow("[1,2]", &wf, &err), "array root refused");
  err.clear();
  check(!rg::parse_workflow("{\"1\": {\"inputs\": {}}}", &wf, &err) && err.find("missing class_type") != std::string::npos,
        "missing class_type refused: " + err);
  err.clear();
  check(!rg::parse_workflow("{\"1\": {\"class_type\": \"X\"}}", &wf, &err) &&
            err.find("missing inputs") != std::string::npos,
        "missing inputs refused: " + err);
  check(rg::detect_format(rg::JsonValue::make_null()) == rg::FileFormat::Unknown, "detect null");
}

void test_roundtrip_bytes() {
  for (const char* name : {"small_api.json", "runner_shape_api.json"}) {
    const std::string text = read_file(fixture(name));
    rg::Workflow wf;
    std::string err;
    check(rg::parse_workflow(text, &wf, &err), std::string("parse ") + name);
    check(wf.serialize() == text, std::string("byte round trip: ") + name);
    check(rg::diff_against_original(wf).empty(), std::string("no diff after load: ") + name);
  }
  // A compact, differently spaced file still round-trips semantically.
  const std::string compact = "{\"2\":{\"class_type\":\"A\",\"inputs\":{\"x\":1e3,\"s\":\"\\u00e9\\n\"},\"extra\":[1,{}]}}";
  rg::Workflow wf;
  std::string err;
  check(rg::parse_workflow(compact, &wf, &err), "compact parse: " + err);
  const std::string out = wf.serialize();
  check(out.find("1e3") != std::string::npos, "number spelling kept");
  check(out.find("\"\\u00e9\\n\"") != std::string::npos, "untouched string escapes kept");
  check(out.find("\"extra\"") != std::string::npos, "unknown node fields kept");
  rg::Workflow again;
  check(rg::parse_workflow(out, &again, &err) && rg::json_equal(again.document(), wf.document()),
        "compact semantic round trip");
}

void test_validation() {
  const rg::ObjectInfo info = load_info();
  check(info.classes.size() == 6, "object_info: 6 classes");
  if (const auto* ks = info.find("KSampler")) {
    const auto* sn = ks->input("sampler_name");
    check(sn && sn->type == "COMBO" && sn->choices.size() == 3, "object_info: list combo");
    const auto* sch = ks->input("scheduler");
    check(sch && sch->type == "COMBO" && sch->choices.size() == 3 && sch->choices[1] == "karras",
          "object_info: COMBO options");
    const auto* steps = ks->input("steps");
    check(steps && steps->type == "INT" && steps->has_min && steps->min == 1 && steps->required, "object_info: INT range");
  } else {
    check(false, "object_info: KSampler");
  }
  check(info.find("CLIPTextEncode") && info.find("CLIPTextEncode")->input("text")->multiline, "object_info: multiline");
  check(info.find("SaveImage") && info.find("SaveImage")->output_node, "object_info: output node");

  const rg::Workflow small = load("small_api.json");
  auto issues = rg::validate(small, nullptr);
  check(issues.empty(), "small valid without object_info" + dump(issues));
  issues = rg::validate(small, &info);
  check(issues.empty(), "small valid with object_info" + dump(issues));

  const rg::Workflow runner = load("runner_shape_api.json");
  issues = rg::validate(runner, nullptr);
  check(issues.empty(), "runner valid without object_info" + dump(issues));
  issues = rg::validate(runner, &info);
  check(has_issue(issues, rg::Severity::Error, "2", "unknown class_type \"LoraLoader\""), "runner: unknown LoraLoader");
  check(has_issue(issues, rg::Severity::Error, "27", "unknown class_type"), "runner: unknown IPAdapterAdvanced");
  check(!has_issue(issues, rg::Severity::Error, "33", "unknown"), "runner: KSampler known");
  check(runner.node("2")->category == rg::NodeCategory::Adapter, "cat: lora");
  check(runner.node("20")->category == rg::NodeCategory::Adapter, "cat: ipadapter loader");
  check(runner.node("21")->category == rg::NodeCategory::Adapter, "cat: clip vision");
  check(runner.node("27")->category == rg::NodeCategory::Adapter, "cat: ipadapter");
  check(runner.node("22")->category == rg::NodeCategory::Loader, "cat: load image");

  const std::string broken = R"({
  "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "PLACEHOLDER_CHECKPOINT.safetensors"}},
  "2": {"class_type": "CLIPTextEncode", "inputs": {"text": "${positive}", "clip": ["1", 5]}},
  "3": {"class_type": "KSampler", "inputs": {"model": ["99", 0], "positive": ["2", 0], "negative": ["2", 0.5],
        "latent_image": ["3", 0], "seed": 1, "steps": 2.5, "cfg": 7.0, "sampler_name": "made_up",
        "scheduler": "normal"}},
  "4": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
  "5": {"class_type": "VAEDecode", "inputs": {"samples": ["4", 0], "vae": ["1", 2]}},
  "6": {"class_type": "NotInstalledNode", "inputs": {}}
})";
  rg::Workflow wf;
  std::string err;
  check(rg::parse_workflow(broken, &wf, &err), "broken parses: " + err);
  issues = rg::validate(wf, nullptr);
  check(has_issue(issues, rg::Severity::Error, "3", "missing node 99"), "link to missing node" + dump(issues));
  check(has_issue(issues, rg::Severity::Error, "3", "own node"), "self link");
  check(has_issue(issues, rg::Severity::Error, "3", "dangling link"), "dangling link");
  check(has_issue(issues, rg::Severity::Error, "2", "unsubstituted"), "${ token");
  check(has_issue(issues, rg::Severity::Error, "4", "cycle") && has_issue(issues, rg::Severity::Error, "5", "cycle"),
        "cycle");
  check(!has_issue(issues, rg::Severity::Error, "2", "out of range"), "no range check without object_info");
  check(!has_issue(issues, rg::Severity::Error, "6", "unknown"), "no class check without object_info");
  check(rg::has_errors(issues), "has_errors");

  issues = rg::validate(wf, &info);
  check(has_issue(issues, rg::Severity::Error, "2", "output index 5 out of range (CheckpointLoaderSimple has 3 outputs)"),
        "output index range" + dump(issues));
  check(has_issue(issues, rg::Severity::Error, "6", "unknown class_type \"NotInstalledNode\""), "unknown class");
  check(has_issue(issues, rg::Severity::Error, "3", "required input missing"), "required input (denoise)");
  check(has_issue(issues, rg::Severity::Warning, "3", "not one of the installed choices"), "combo choice warning");
  check(has_issue(issues, rg::Severity::Warning, "3", "INT input holds a float"), "int/float warning");
  // Issues follow document order.
  for (size_t i = 1; i < issues.size(); ++i) {
    check(wf.node_index(issues[i - 1].node_id) <= wf.node_index(issues[i].node_id), "issue order");
  }
}

void test_layout() {
  const rg::Workflow small = load("small_api.json");
  const auto a = rg::layout_workflow(small);
  const auto b = rg::layout_workflow(small);
  check(a.size() == small.nodes().size(), "layout size");
  for (size_t i = 0; i < a.size() && i < b.size(); ++i) {
    check(a[i].id == b[i].id && a[i].x == b[i].x && a[i].y == b[i].y && a[i].layer == b[i].layer,
          "layout deterministic for " + a[i].id);
  }
  auto m = by_id(a);
  check(m["4"].layer == 0 && m["5"].layer == 0 && m["6"].layer == 1 && m["7"].layer == 1 && m["3"].layer == 2 &&
            m["8"].layer == 3 && m["9"].layer == 4,
        "small layers");
  check(m["6"].row < m["7"].row, "small: 6 above 7 (natural order)");
  check(m["4"].x < m["6"].x && m["6"].x < m["3"].x, "left to right");

  // Shuffled member order: same graph, same layout per id.
  const std::string shuffled = R"({
  "9": {"inputs": {"filename_prefix": "research/small", "images": ["8", 0]}, "class_type": "SaveImage"},
  "8": {"inputs": {"samples": ["3", 0], "vae": ["4", 2]}, "class_type": "VAEDecode"},
  "3": {"inputs": {"seed": 1, "steps": 28, "cfg": 7.5, "sampler_name": "euler", "scheduler": "normal", "denoise": 1.0,
        "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0]}, "class_type": "KSampler"},
  "5": {"inputs": {"width": 832, "height": 1344, "batch_size": 1}, "class_type": "EmptyLatentImage"},
  "7": {"inputs": {"text": "n", "clip": ["4", 1]}, "class_type": "CLIPTextEncode"},
  "6": {"inputs": {"text": "p", "clip": ["4", 1]}, "class_type": "CLIPTextEncode"},
  "4": {"inputs": {"ckpt_name": "x"}, "class_type": "CheckpointLoaderSimple"}
})";
  rg::Workflow sh;
  std::string err;
  check(rg::parse_workflow(shuffled, &sh, &err), "shuffled parse");
  auto ms = by_id(rg::layout_workflow(sh));
  for (const auto& [id, nl] : m) {
    check(ms[id].layer == nl.layer && ms[id].row == nl.row && ms[id].x == nl.x && ms[id].y == nl.y,
          "layout independent of document order: " + id);
  }

  const rg::Workflow runner = load("runner_shape_api.json");
  auto mr = by_id(rg::layout_workflow(runner));
  const std::map<std::string, int> want = {{"1", 0}, {"2", 1}, {"3", 2}, {"20", 0}, {"21", 0}, {"22", 0}, {"27", 3},
                                           {"30", 3}, {"31", 3}, {"32", 0}, {"33", 4}, {"34", 5}, {"35", 6}};
  for (const auto& [id, layer] : want) check(mr[id].layer == layer, "runner layer " + id);
  // No overlaps inside a column.
  for (const auto& [ia, na] : mr) {
    for (const auto& [ib, nb] : mr) {
      if (ia >= ib || na.layer != nb.layer) continue;
      const bool overlap = na.y < nb.y + nb.height && nb.y < na.y + na.height;
      check(!overlap, "no overlap " + ia + "/" + ib);
    }
  }

  // Cycles still lay out (deterministically).
  rg::Workflow cyc;
  check(rg::parse_workflow(R"({"1": {"class_type": "A", "inputs": {"x": ["2", 0]}},
                                "2": {"class_type": "B", "inputs": {"x": ["1", 0]}}})",
                           &cyc, &err),
        "cycle parse");
  auto c1 = rg::layout_workflow(cyc);
  check(c1.size() == 2 && c1[0].layer == 0 && c1[1].layer == 1, "cycle broken at smallest id");

  check(rg::natural_id_less("2", "10") && !rg::natural_id_less("10", "2") && rg::natural_id_less("10", "a") &&
            rg::natural_id_less("a", "b"),
        "natural id order");
}

void test_edit_and_diff() {
  const std::string original_text = read_file(fixture("small_api.json"));
  rg::Workflow wf;
  std::string err;
  check(rg::parse_workflow(original_text, &wf, &err), "parse");

  // Same value: no change, spelling kept.
  check(wf.set_literal("3", "denoise", "1", &err), "denoise 1 accepted");
  check(rg::diff_against_original(wf).empty() && wf.serialize() == original_text, "equal value is a no-op");

  check(wf.set_literal("3", "steps", "30", &err), "steps 30: " + err);
  check(!wf.set_literal("3", "steps", "30.5", &err) && err.find("integer") != std::string::npos, "int refuses fraction");
  check(!wf.set_literal("3", "steps", "abc", &err), "int refuses text");
  check(wf.set_literal("3", "cfg", "8", &err), "cfg 8: " + err);
  check(wf.node("3")->input("cfg")->display == "8.0" && wf.node("3")->input("cfg")->type == rg::LiteralType::Float,
        "float keeps type: " + wf.node("3")->input("cfg")->display);
  check(!wf.set_literal("3", "cfg", "nan", &err), "float refuses nan");
  check(wf.set_literal("3", "seed", "007", &err) && wf.node("3")->input("seed")->display == "7", "int normalised");
  check(wf.set_literal("7", "text", "line one\nline \"two\"", &err), "string edit");
  check(!wf.set_literal("3", "model", "1", &err) && err.find("link") != std::string::npos, "links not editable");
  check(!wf.set_literal("99", "x", "1", &err), "missing node");
  check(!wf.set_literal("3", "nope", "1", &err), "missing input");

  const auto changes = rg::diff_against_original(wf);
  std::map<std::string, rg::InputChange> by;
  for (const auto& c : changes) by[c.node_id + "." + c.input] = c;
  check(changes.size() == 4, "diff: 4 changes, got " + std::to_string(changes.size()));
  check(by["3.steps"].before == "28" && by["3.steps"].after == "30", "diff steps");
  check(by["3.cfg"].before == "7.5" && by["3.cfg"].after == "8.0", "diff cfg");
  check(by["3.seed"].after == "7", "diff seed");
  check(by["7.text"].after == "\"line one\\nline \\\"two\\\"\"", "diff text: " + by["7.text"].after);
  check(rg::format_change(by["3.steps"]) == "node 3 (KSampler) steps: 28 -> 30", rg::format_change(by["3.steps"]));

  // Round trip: serialised edit parses back to the same document; untouched
  // lines are byte-identical; node ids and _meta survive.
  const std::string out = wf.serialize();
  rg::Workflow back;
  check(rg::parse_workflow(out, &back, &err), "re-parse edited");
  check(rg::json_equal(back.document(), wf.document()), "edited semantic round trip");
  check(back.serialize() == out, "edited byte-stable on second pass");
  check(out.find("\"text\": \"original character, clearly adult, flat anime cel shading — \\\"quoted\\\"\"") !=
            std::string::npos,
        "untouched unicode string byte-identical");
  check(out.find("\"seed\": 7,") != std::string::npos && out.find("\"steps\": 30,") != std::string::npos,
        "edited ints written");
  check(out.find("\"title\": \"Load Checkpoint\"") != std::string::npos, "_meta kept");
  std::vector<std::string> ids;
  for (const auto& n : back.nodes()) ids.push_back(n.id);
  check(ids == std::vector<std::string>({"4", "6", "7", "5", "3", "8", "9"}), "ids and order kept");
  // Line count unchanged except the edited string stays on one line.
  check(std::count(out.begin(), out.end(), '\n') == std::count(original_text.begin(), original_text.end(), '\n'),
        "same line count");

  // Revert edits -> no diff.
  check(wf.set_literal("3", "steps", "28", &err) && wf.set_literal("3", "cfg", "7.5", &err) &&
            wf.set_literal("3", "seed", "18446744073709551615", &err) &&
            wf.set_literal("7", "text", "bad hands, blurry", &err),
        "revert");
  check(rg::diff_against_original(wf).empty(), "revert -> empty diff");
  check(wf.serialize() == original_text, "revert -> original bytes");

  // mark_saved re-baselines.
  check(wf.set_literal("5", "width", "1024", &err), "width");
  check(rg::diff_against_original(wf).size() == 1, "one change before save");
  wf.mark_saved();
  check(rg::diff_against_original(wf).empty(), "mark_saved clears diff");

  // Bool / null / other literals.
  rg::Workflow misc;
  check(rg::parse_workflow(R"({"1": {"class_type": "X", "inputs": {"b": true, "n": null, "l": [1, 2, 3]}}})", &misc, &err),
        "misc parse");
  check(misc.set_literal("1", "b", "false", &err) && misc.node("1")->input("b")->display == "false", "bool edit");
  check(!misc.set_literal("1", "b", "maybe", &err), "bool refuses text");
  check(misc.set_literal("1", "l", "[4, 5]", &err) && misc.node("1")->input("l")->display == "[4, 5]", "json edit");
  check(!misc.set_literal("1", "l", "[4,", &err), "json edit refuses bad json");
  check(misc.set_literal("1", "n", "\"now a string\"", &err), "null -> json value");

  // Node added/removed diff.
  rg::JsonValue a, b;
  rg::parse_json(R"({"1": {"class_type": "A", "inputs": {}}})", &a, &err);
  rg::parse_json(R"({"2": {"class_type": "B", "inputs": {"x": 1}}})", &b, &err);
  const auto d = rg::diff_inputs(a, b);
  check(d.size() == 2 && d[0].node_id == "2" && d[0].after == "added" && d[1].node_id == "1" && d[1].after == "removed",
        "node add/remove diff");
}

void test_json() {
  rg::JsonValue v;
  std::string err;
  check(rg::parse_json("{\"a\": \"\\ud83d\\ude00\"}", &v, &err) && v.find("a")->text == "\xF0\x9F\x98\x80",
        "surrogate pair");
  check(!rg::parse_json("{\"a\": 01}", &v, &err), "leading zero refused");
  check(!rg::parse_json("{\"a\": 1} x", &v, &err), "trailing garbage refused");
  check(rg::format_float(0.35) == "0.35" && rg::format_float(2) == "2.0" && rg::format_float(-1.5) == "-1.5",
        "format_float");
  check(rg::serialize_json(rg::JsonValue::make_string("a\"b\\c\n\x01")) == "\"a\\\"b\\\\c\\n\\u0001\"\n", "escapes");
}

}  // namespace

int main() {
  test_json();
  test_parse_small();
  test_refusals();
  test_roundtrip_bytes();
  test_validation();
  test_layout();
  test_edit_and_diff();
  if (g_failures) {
    std::cerr << g_failures << " failure(s)\n";
    return 1;
  }
  std::cout << "research_graphs_core_tests: all passed\n";
  return 0;
}
