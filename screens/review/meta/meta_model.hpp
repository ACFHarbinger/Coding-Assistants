// Qt-free C++17 core for the Review MetaPanel (#224). Ports the decision logic
// of dashboard/src/components/MetaPanel.tsx: field model, manual-vs-auto
// overrides, chip editing, local draft round-trip, request builders and
// response parsing. The Qt widgets layer (meta_panel_widget.cpp) drives this
// over the existing /media/meta* routes; nothing new is needed server-side.
#pragma once

#include "dashboard/core/json/json.hpp"

#include <map>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::review::meta {

using rp::dashboard::json::JsonValue;
using rp::dashboard::json::json_parse;
using rp::dashboard::json::json_stringify;

// ---------------------------------------------------------------------------
// Fields

enum class MetaField { Characters, Series, Concepts, Tags, Labels, Tier, Note };

const std::vector<MetaField>& all_fields();
std::string field_id(MetaField field);            // "characters", ...
std::optional<MetaField> parse_field(const std::string& id);
std::string field_label(MetaField field);         // "Characters", ...
bool is_list_field(MetaField field);              // characters/concepts/tags/labels

// ---------------------------------------------------------------------------
// Values, info and the server view

struct MetaValues {
  std::vector<std::string> characters;
  std::string series;
  std::vector<std::string> concepts;
  std::vector<std::string> tags;
  std::vector<std::string> labels;
  std::string tier;  // "" | "T0" | "T1" | "T2"
  std::string note;
};

// Port of normalizeValues: lists from string arrays with empties dropped,
// text fields from strings only.
MetaValues normalize_values(const JsonValue& raw);
std::vector<std::string> list_value(const MetaValues& values, MetaField field);
std::string text_value(const MetaValues& values, MetaField field);

// Port of addChip: split on ",", trim, collapse inner whitespace, drop empties,
// append case-insensitively deduped (existing casing wins).
std::vector<std::string> add_chip(const std::vector<std::string>& list, const std::string& raw);

bool is_valid_tier(const std::string& tier);  // "" or T0..T2

struct MetaInfo {
  std::optional<std::string> curated_id;
  std::optional<std::string> batch;
  std::optional<std::string> status;
  std::string caption;
  std::vector<std::string> garments;
  std::vector<std::string> warnings;
  bool school_flag = false;
  std::vector<std::string> school_tags;
  std::optional<std::string> vlm_tier;
  std::optional<std::string> agent_tier;
  std::vector<std::string> allowed_target_tiers;
  std::string source;
};

// /media/meta GET response (MetaView in MetaPanel.tsx).
struct MetaView {
  MetaValues auto_values;                          // "auto" in JSON
  std::optional<MetaValues> manual;                // partial overseer overrides
  std::vector<MetaField> manual_fields;
  MetaValues effective;                            // overseer values win
  MetaInfo info;
  std::string sync_status;
  int sync_overrides = 0;
};
bool parse_meta_view(const std::string& body, MetaView& out, std::string* error = nullptr);

// /media/meta/suggest response: autocomplete values per field.
struct Suggestions {
  std::vector<std::string> characters;
  std::vector<std::string> series;
  std::vector<std::string> concepts;
  std::vector<std::string> tags;
  std::vector<std::string> labels;
};
bool parse_suggestions(const std::string& body, Suggestions& out);

// ---------------------------------------------------------------------------
// Editing form (Form in MetaPanel.tsx)

struct MetaForm {
  MetaValues values;
  std::vector<MetaField> manual;
  std::map<MetaField, std::string> pending;  // in-progress text of list fields
};

// values = effective (falling back to auto), manual filtered to known fields.
MetaForm form_from_view(const MetaView& view);

// Editing operations; all mark the field manual (that is what "yours" means).
void set_text_field(MetaForm& form, MetaField field, const std::string& value);
void set_list_field(MetaForm& form, MetaField field, const std::vector<std::string>& value);
void set_pending(MetaForm& form, MetaField field, const std::string& text);
bool commit_pending(MetaForm& form, MetaField field);   // false when text is blank
bool remove_chip(MetaForm& form, MetaField field, const std::string& value);
// Back to the automatic value; drops the manual mark and pending text.
void reset_field(MetaForm& form, MetaField field, const MetaValues& auto_values);
bool is_manual(const MetaForm& form, MetaField field);

// Save preparation: flushes every non-blank pending chip, then builds the
// overrides object holding exactly the manual fields.
void flush_pending(MetaForm& form);
JsonValue overrides_json(const MetaForm& form);

// ---------------------------------------------------------------------------
// Local draft (web: window.localStorage under rp.dashboard.mediaMeta.*)

std::string draft_key(const std::string& root, const std::string& path,
                      const std::optional<std::string>& worktree);
std::string form_draft_json(const MetaForm& form);
// Returns false when the draft is missing or malformed (web parity: drafts
// are a convenience only, never an error).
bool form_from_draft_json(const std::string& body, MetaForm& out);

// ---------------------------------------------------------------------------
// URLs and request bodies

std::string meta_get_url(const std::string& root, const std::string& path,
                         const std::optional<std::string>& worktree);
std::string meta_suggest_url();
// POST /media/meta {root, path, worktree?, overrides}.
std::string meta_save_request_json(const std::string& root, const std::string& path,
                                   const std::optional<std::string>& worktree, const MetaForm& form);

// Human text for MetaView.sync.status (SYNC_TEXT in MetaPanel.tsx).
std::string sync_status_text(const std::string& status);

}  // namespace rp::dashboard::review::meta
