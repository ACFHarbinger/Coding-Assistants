// Unit tests for the MetaPanel core (meta_model.cpp). Mirrors the MetaPanel.tsx
// behaviours: normalize, chips, manual/auto marks, drafts, save body, parsing.
#include "screens/review/meta/meta_model.hpp"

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

bool eq(const std::vector<std::string>& a, const std::vector<std::string>& b) { return a == b; }

}  // namespace

int main() {
  using namespace rp::dashboard::review;
  using namespace rp::dashboard::review::meta;

  // addChip: split, trim, collapse whitespace, dedupe case-insensitively.
  expect(eq(add_chip({}, "wood, dummy"), {"wood", "dummy"}), "add_chip basic");
  expect(eq(add_chip({}, "  a ,b  ,, "), {"a", "b"}), "add_chip empties dropped");
  expect(eq(add_chip({}, "a  b\t c"), {"a b c"}), "add_chip whitespace collapsed");
  expect(eq(add_chip({"Wood"}, "wood"), {"Wood"}), "add_chip case-insensitive dedupe");
  expect(eq(add_chip({"a"}, "b, A, c"), {"a", "b", "c"}), "add_chip existing casing wins");

  // normalizeValues: only strings survive, arrays only for lists.
  {
    JsonValue raw = JsonValue::make_object();
    raw.object["characters"] = JsonValue::make_array();
    raw.object["characters"].array.push_back(JsonValue::make_string("charlotte"));
    raw.object["characters"].array.push_back(JsonValue::make_string(""));
    raw.object["series"] = JsonValue::make_string("series-a");
    raw.object["tier"] = JsonValue::make_string("T1");
    raw.object["note"] = JsonValue::make_number(5);
    MetaValues values = normalize_values(raw);
    expect(eq(values.characters, {"charlotte"}), "normalize drops empty strings");
    expect(values.series == "series-a", "normalize keeps strings");
    expect(values.tier == "T1", "normalize keeps tier");
    expect(values.note.empty(), "normalize non-string text becomes empty");
  }

  // is_valid_tier
  expect(is_valid_tier("") && is_valid_tier("T0") && is_valid_tier("T2"), "valid tiers");
  expect(!is_valid_tier("T3") && !is_valid_tier("t1"), "invalid tiers rejected");

  // field model
  expect(all_fields().size() == 7, "seven meta fields");
  expect(parse_field("tags").has_value() && *parse_field("tags") == MetaField::Tags, "parse_field tags");
  expect(!parse_field("nope").has_value(), "parse_field unknown");
  expect(is_list_field(MetaField::Labels) && !is_list_field(MetaField::Note), "list field classification");

  // parse_meta_view: auto/manual/effective/info/sync.
  {
    const std::string body =
        "{\"auto\":{\"characters\":[\"charlotte\"],\"series\":\"\",\"concepts\":[],\"tags\":[\"1girl\"],"
        "\"labels\":[],\"tier\":\"T1\",\"note\":\"\"},"
        "\"manual\":{\"tier\":\"T2\"},\"manual_fields\":[\"tier\"],"
        "\"effective\":{\"characters\":[\"charlotte\"],\"series\":\"\",\"concepts\":[],\"tags\":[\"1girl\"],"
        "\"labels\":[],\"tier\":\"T2\",\"note\":\"\"},"
        "\"info\":{\"caption\":\"cap\",\"warnings\":[\"W\"],\"school_flag\":true,"
        "\"allowed_target_tiers\":[\"T1\"],\"source\":\"tagger\"},"
        "\"sync\":{\"status\":\"synced\",\"overrides\":1}}";
    MetaView view;
    std::string error;
    expect(parse_meta_view(body, view, &error), "parse_meta_view ok: " + error);
    expect(eq(view.auto_values.tags, {"1girl"}), "view auto tags");
    expect(view.manual.has_value() && view.manual->tier == "T2", "view manual tier");
    expect(view.manual_fields.size() == 1 && view.manual_fields[0] == MetaField::Tier, "view manual_fields");
    expect(view.effective.tier == "T2", "view effective wins");
    expect(view.info.school_flag && view.info.source == "tagger", "view info");
    expect(eq(view.info.allowed_target_tiers, {"T1"}), "view allowed tiers");
    expect(view.sync_status == "synced" && view.sync_overrides == 1, "view sync");
  }

  // Effective present-but-empty wins over auto (web parity: effective || auto).
  {
    const std::string body =
        "{\"auto\":{\"characters\":[\"x\"],\"series\":\"\",\"concepts\":[],\"tags\":[],\"labels\":[],"
        "\"tier\":\"T0\",\"note\":\"\"},\"effective\":{\"characters\":[],\"series\":\"\",\"concepts\":[],"
        "\"tags\":[],\"labels\":[],\"tier\":\"\",\"note\":\"\"}}";
    MetaView view;
    expect(parse_meta_view(body, view), "parse empty effective ok");
    MetaForm form = form_from_view(view);
    expect(form.values.characters.empty(), "empty effective wins over auto");
  }

  // form_from_view picks effective + manual flags.
  {
    MetaView view;
    view.auto_values.tags = {"auto-tag"};
    view.effective.tags = {"auto-tag"};
    view.effective.series = "s";
    view.manual_fields = {MetaField::Series};
    MetaForm form = form_from_view(view);
    expect(form.values.series == "s" && form.manual.size() == 1, "form from view");
  }

  // Editing: set marks manual; commit_pending appends; remove_chip; reset.
  {
    MetaForm form;
    set_text_field(form, MetaField::Series, "franchise");
    expect(is_manual(form, MetaField::Series), "set marks manual");
    set_pending(form, MetaField::Tags, "wood, dummy");
    expect(commit_pending(form, MetaField::Tags), "commit pending");
    expect(eq(form.values.tags, {"wood", "dummy"}), "committed chips");
    expect(is_manual(form, MetaField::Tags), "commit marks manual");
    expect(commit_pending(form, MetaField::Tags) == false, "blank pending not committed");
    expect(remove_chip(form, MetaField::Tags, "wood"), "remove chip");
    expect(eq(form.values.tags, {"dummy"}), "chip removed");
    expect(!remove_chip(form, MetaField::Tags, "nope"), "remove missing chip false");

    MetaValues auto_values;
    auto_values.tags = {"auto1"};
    reset_field(form, MetaField::Tags, auto_values);
    expect(eq(form.values.tags, {"auto1"}), "reset restores auto");
    expect(!is_manual(form, MetaField::Tags), "reset drops manual mark");
  }

  // set_text_field rejects invalid tier.
  {
    MetaForm form;
    set_text_field(form, MetaField::Tier, "T9");
    expect(form.values.tier.empty(), "invalid tier cleared");
    set_text_field(form, MetaField::Tier, "T2");
    expect(form.values.tier == "T2", "valid tier kept");
  }

  // Draft round-trip (localStorage parity).
  {
    MetaForm form;
    set_text_field(form, MetaField::Series, "franchise");
    set_pending(form, MetaField::Characters, "pending char");
    set_list_field(form, MetaField::Labels, {"keep"});
    const std::string draft = form_draft_json(form);
    MetaForm restored;
    expect(form_from_draft_json(draft, restored), "draft parses");
    expect(restored.values.series == "franchise", "draft series");
    expect(restored.pending[MetaField::Characters] == "pending char", "draft pending");
    expect(eq(restored.values.labels, {"keep"}), "draft labels");
    expect(is_manual(restored, MetaField::Series), "draft manual flags");
    expect(!form_from_draft_json("{\"values\":{}}", restored), "draft without manual rejected");
    expect(!form_from_draft_json("not json", restored), "garbage draft rejected");
  }

  // Save body: overrides holds exactly the manual fields; worktree optional.
  {
    MetaForm form;
    set_list_field(form, MetaField::Tags, {"a"});
    flush_pending(form);
    const std::string body = meta_save_request_json("concepts", "batch/x.png", std::nullopt, form);
    JsonValue parsed;
    expect(json_parse(body, parsed), "save body parses");
    expect(parsed.at("root").as_string() == "concepts", "save root");
    expect(parsed.at("path").as_string() == "batch/x.png", "save path");
    expect(parsed.at("worktree").is_null(), "save worktree null when absent");
    expect(parsed.at("overrides").at("tags").is_array(), "save overrides tags");
    expect(!parsed.at("overrides").has("note"), "unmanual fields omitted");
  }

  // flush_pending commits all list fields before saving.
  {
    MetaForm form;
    set_pending(form, MetaField::Concepts, "outfit-a, outfit-b");
    set_pending(form, MetaField::Tags, "solo");
    flush_pending(form);
    expect(eq(form.values.concepts, {"outfit-a", "outfit-b"}), "flush concepts");
    expect(eq(form.values.tags, {"solo"}), "flush tags");
    expect(is_manual(form, MetaField::Concepts) && is_manual(form, MetaField::Tags), "flush marks manual");
  }

  // URLs.
  expect(meta_get_url("concepts", "a/b.png", std::nullopt) == "/media/meta?root=concepts&path=a%2Fb.png",
         "meta url without worktree");
  expect(meta_get_url("concepts", "a b.png", "tree one") ==
             "/media/meta?root=concepts&path=a%20b.png&worktree=tree%20one",
         "meta url encodes");
  expect(meta_suggest_url() == "/media/meta/suggest", "suggest url");

  // sync_status_text.
  expect(sync_status_text("synced") == "synced to the curated index", "sync text synced");
  expect(sync_status_text("skipped") == "not part of the curated index", "sync text skipped");
  expect(sync_status_text("mystery") == "mystery", "sync text passthrough");

  // Suggestions parsing.
  {
    Suggestions suggest;
    expect(parse_suggestions("{\"characters\":[\"a\"],\"series\":[\"s1\"]}", suggest), "suggest parses");
    expect(suggest.characters.size() == 1 && suggest.series.size() == 1, "suggest fields");
    expect(suggest.tags.empty(), "suggest missing fields empty");
  }

  // draft_key matches the web format rp.dashboard.mediaMeta.<root>::<tree>::<path>.
  expect(draft_key("concepts", "a.png", std::nullopt) == "rp.dashboard.mediaMeta.concepts::::a.png", "draft key no tree");
  expect(draft_key("concepts", "a.png", "wt") == "rp.dashboard.mediaMeta.concepts::wt::a.png", "draft key with tree");

  if (failures > 0) {
    std::cerr << failures << " meta core test(s) failed\n";
    return 1;
  }
  std::cout << "meta core tests passed\n";
  return 0;
}
