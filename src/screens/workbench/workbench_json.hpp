#pragma once

// Minimal, Qt-free C++17 JSON DOM parser and locale-independent serializer for
// the ML/Optimization Workbench (L3). Numbers serialize via std::to_chars so
// locale LC_NUMERIC (e.g. pt_PT comma decimals) never corrupts JSON output.

#include <cstdint>
#include <string>
#include <utility>
#include <vector>

namespace rp::dashboard::workbench {

struct JsonValue {
  enum class Type { Null, Bool, Int, Double, String, Array, Object };

  Type type = Type::Null;
  bool bool_val = false;
  std::int64_t int_val = 0;
  double double_val = 0.0;
  std::string str_val;
  std::vector<JsonValue> array_val;
  std::vector<std::pair<std::string, JsonValue>> object_val;

  static JsonValue make_null();
  static JsonValue make_bool(bool v);
  static JsonValue make_int(std::int64_t v);
  static JsonValue make_double(double v);
  static JsonValue make_string(std::string v);
  static JsonValue make_array(std::vector<JsonValue> v = {});
  static JsonValue make_object(std::vector<std::pair<std::string, JsonValue>> v = {});

  bool is_null() const { return type == Type::Null; }
  bool is_bool() const { return type == Type::Bool; }
  bool is_int() const { return type == Type::Int; }
  bool is_double() const { return type == Type::Double; }
  bool is_number() const { return type == Type::Int || type == Type::Double; }
  bool is_string() const { return type == Type::String; }
  bool is_array() const { return type == Type::Array; }
  bool is_object() const { return type == Type::Object; }

  double as_number(double fallback = 0.0) const;
  const JsonValue* find(const std::string& key) const;
  JsonValue* find_mut(const std::string& key);
  void set(std::string key, JsonValue val);
};

bool parse_json(const std::string& text, JsonValue* out, std::string* error = nullptr);
std::string dump_json(const JsonValue& value, int indent = 2);

// Locale-independent number formatting helpers.
std::string format_double_c(double v);
std::string format_int_c(std::int64_t v);

}  // namespace rp::dashboard::workbench
