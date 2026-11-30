#pragma once

// Order-preserving JSON for the Research Graphs lane (Qt-free).
//
// ComfyUI API-format files are edited by hand and diffed in git, so the
// editor must write back what it read: object member order is kept, numbers
// keep their source text (1.0 stays 1.0, a 20-digit seed is never rounded
// through a double), and untouched strings keep their source escapes.

#include <string>
#include <utility>
#include <vector>

namespace rp::dashboard::research_graphs {

struct JsonValue {
  enum class Kind { Null, Bool, Number, String, Array, Object };

  Kind kind = Kind::Null;
  bool boolean = false;
  // Number: the literal source text. String: the decoded UTF-8 text.
  std::string text;
  // String only: the source token including quotes, when unedited.
  // Empty means "generate from `text`".
  std::string raw;
  std::vector<JsonValue> items;
  std::vector<std::pair<std::string, JsonValue>> members;

  static JsonValue make_null();
  static JsonValue make_bool(bool v);
  static JsonValue make_number_text(std::string literal);
  static JsonValue make_string(std::string decoded);

  bool is_null() const { return kind == Kind::Null; }
  bool is_bool() const { return kind == Kind::Bool; }
  bool is_number() const { return kind == Kind::Number; }
  bool is_string() const { return kind == Kind::String; }
  bool is_array() const { return kind == Kind::Array; }
  bool is_object() const { return kind == Kind::Object; }

  // Number literal without '.', 'e' or 'E'.
  bool is_integer_literal() const;

  const JsonValue* find(const std::string& key) const;
  JsonValue* find(const std::string& key);
};

// Semantic equality: numbers compare by value class (literal text after
// normalising), strings by decoded text, objects by ordered members.
bool json_equal(const JsonValue& a, const JsonValue& b);

// Strict RFC 8259 parse of a single document (surrounding whitespace allowed).
bool parse_json(const std::string& text, JsonValue* out, std::string* error);

// Pretty printer: two-space indent, `"key": value`, arrays expanded one item
// per line (the shape of ComfyUI's "Save (API Format)" and Python's
// json.dump(indent=2)), empty containers as {} / [], trailing newline.
std::string serialize_json(const JsonValue& value);

// Compact one-line rendering for labels and diff summaries.
std::string compact_json(const JsonValue& value);

// Shortest decimal text that round-trips `v`; always contains '.', 'e' or
// "inf"/"nan" so a float stays a float (2 -> "2.0").
std::string format_float(double v);

}  // namespace rp::dashboard::research_graphs
