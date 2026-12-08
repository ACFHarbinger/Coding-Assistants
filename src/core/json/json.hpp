// Minimal header-only JSON parser/serializer used by the Review, Curate and Dataset
// models (#219). Qt-free and dependency-free. Object keys are sorted and every
// number is a double. Numbers are read and written the same way under every
// LC_NUMERIC.
#pragma once

#include <cctype>
#include <charconv>
#include <cstdio>
#include <map>
#include <memory>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

namespace rp::dashboard::json {

class JsonValue {
 public:
  enum class Type { Null, Bool, Number, String, Array, Object };

  Type type = Type::Null;
  bool boolean = false;
  double number = 0.0;
  std::string str;
  std::vector<JsonValue> array;
  std::map<std::string, JsonValue> object;

  static JsonValue make_bool(bool v) {
    JsonValue j;
    j.type = Type::Bool;
    j.boolean = v;
    return j;
  }
  static JsonValue make_number(double v) {
    JsonValue j;
    j.type = Type::Number;
    j.number = v;
    return j;
  }
  static JsonValue make_string(std::string v) {
    JsonValue j;
    j.type = Type::String;
    j.str = std::move(v);
    return j;
  }
  static JsonValue make_array() {
    JsonValue j;
    j.type = Type::Array;
    return j;
  }
  static JsonValue make_object() {
    JsonValue j;
    j.type = Type::Object;
    return j;
  }

  bool is_null() const { return type == Type::Null; }
  bool is_bool() const { return type == Type::Bool; }
  bool is_number() const { return type == Type::Number; }
  bool is_string() const { return type == Type::String; }
  bool is_array() const { return type == Type::Array; }
  bool is_object() const { return type == Type::Object; }

  bool has(const std::string& key) const { return is_object() && object.count(key) > 0; }

  const JsonValue& at(const std::string& key) const {
    static const JsonValue kNull;
    if (!is_object()) return kNull;
    auto it = object.find(key);
    return it == object.end() ? kNull : it->second;
  }

  std::string as_string(const std::string& fallback = "") const {
    return is_string() ? str : fallback;
  }
  double as_number(double fallback = 0.0) const { return is_number() ? number : fallback; }
  long long as_int(long long fallback = 0) const {
    return is_number() ? static_cast<long long>(number) : fallback;
  }
  bool as_bool(bool fallback = false) const { return is_bool() ? boolean : fallback; }
};

namespace json_detail {

inline bool parse_value(const std::string& text, size_t& pos, JsonValue& out, int depth);

inline void skip_ws(const std::string& text, size_t& pos) {
  while (pos < text.size() && (text[pos] == ' ' || text[pos] == '\t' || text[pos] == '\n' ||
                               text[pos] == '\r')) {
    ++pos;
  }
}

inline bool parse_hex4(const std::string& text, size_t& pos, unsigned& cp) {
  if (pos + 4 > text.size()) return false;
  cp = 0;
  for (int i = 0; i < 4; ++i) {
    char c = text[pos + i];
    cp <<= 4;
    if (c >= '0' && c <= '9') cp |= static_cast<unsigned>(c - '0');
    else if (c >= 'a' && c <= 'f') cp |= static_cast<unsigned>(c - 'a' + 10);
    else if (c >= 'A' && c <= 'F') cp |= static_cast<unsigned>(c - 'A' + 10);
    else return false;
  }
  pos += 4;
  return true;
}

inline void encode_utf8(std::string& out, unsigned cp) {
  if (cp < 0x80) {
    out += static_cast<char>(cp);
  } else if (cp < 0x800) {
    out += static_cast<char>(0xC0 | (cp >> 6));
    out += static_cast<char>(0x80 | (cp & 0x3F));
  } else if (cp < 0x10000) {
    out += static_cast<char>(0xE0 | (cp >> 12));
    out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
    out += static_cast<char>(0x80 | (cp & 0x3F));
  } else {
    out += static_cast<char>(0xF0 | (cp >> 18));
    out += static_cast<char>(0x80 | ((cp >> 12) & 0x3F));
    out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
    out += static_cast<char>(0x80 | (cp & 0x3F));
  }
}

inline bool parse_string(const std::string& text, size_t& pos, std::string& out) {
  // pos is at the opening quote.
  ++pos;
  out.clear();
  while (pos < text.size()) {
    char c = text[pos];
    if (c == '"') {
      ++pos;
      return true;
    }
    if (c == '\\') {
      if (pos + 1 >= text.size()) return false;
      char e = text[pos + 1];
      pos += 2;
      switch (e) {
        case '"': out += '"'; break;
        case '\\': out += '\\'; break;
        case '/': out += '/'; break;
        case 'b': out += '\b'; break;
        case 'f': out += '\f'; break;
        case 'n': out += '\n'; break;
        case 'r': out += '\r'; break;
        case 't': out += '\t'; break;
        case 'u': {
          unsigned cp = 0;
          if (!parse_hex4(text, pos, cp)) return false;
          if (cp >= 0xD800 && cp <= 0xDBFF && pos + 1 < text.size() && text[pos] == '\\' &&
              text[pos + 1] == 'u') {
            pos += 2;
            unsigned lo = 0;
            if (!parse_hex4(text, pos, lo)) return false;
            if (lo >= 0xDC00 && lo <= 0xDFFF) cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
          }
          encode_utf8(out, cp);
          break;
        }
        default:
          return false;
      }
      continue;
    }
    out += c;
    ++pos;
  }
  return false;
}

inline bool parse_number(const std::string& text, size_t& pos, double& out) {
  const char* begin = text.data() + pos;
  const auto res = std::from_chars(begin, text.data() + text.size(), out);
  if (res.ec != std::errc()) return false;
  pos += static_cast<size_t>(res.ptr - begin);
  return true;
}

inline bool parse_array(const std::string& text, size_t& pos, JsonValue& out, int depth) {
  ++pos;  // '['
  out = JsonValue::make_array();
  skip_ws(text, pos);
  if (pos < text.size() && text[pos] == ']') {
    ++pos;
    return true;
  }
  while (pos < text.size()) {
    JsonValue item;
    if (!parse_value(text, pos, item, depth + 1)) return false;
    out.array.push_back(std::move(item));
    skip_ws(text, pos);
    if (pos >= text.size()) return false;
    if (text[pos] == ',') {
      ++pos;
      continue;
    }
    if (text[pos] == ']') {
      ++pos;
      return true;
    }
    return false;
  }
  return false;
}

inline bool parse_object(const std::string& text, size_t& pos, JsonValue& out, int depth) {
  ++pos;  // '{'
  out = JsonValue::make_object();
  skip_ws(text, pos);
  if (pos < text.size() && text[pos] == '}') {
    ++pos;
    return true;
  }
  while (pos < text.size()) {
    skip_ws(text, pos);
    if (pos >= text.size() || text[pos] != '"') return false;
    std::string key;
    if (!parse_string(text, pos, key)) return false;
    skip_ws(text, pos);
    if (pos >= text.size() || text[pos] != ':') return false;
    ++pos;
    JsonValue value;
    if (!parse_value(text, pos, value, depth + 1)) return false;
    out.object[std::move(key)] = std::move(value);
    skip_ws(text, pos);
    if (pos >= text.size()) return false;
    if (text[pos] == ',') {
      ++pos;
      continue;
    }
    if (text[pos] == '}') {
      ++pos;
      return true;
    }
    return false;
  }
  return false;
}

inline bool parse_value(const std::string& text, size_t& pos, JsonValue& out, int depth) {
  if (depth > 200) return false;
  skip_ws(text, pos);
  if (pos >= text.size()) return false;
  char c = text[pos];
  if (c == '"') {
    out = JsonValue::make_string("");
    return parse_string(text, pos, out.str);
  }
  if (c == '{') return parse_object(text, pos, out, depth);
  if (c == '[') return parse_array(text, pos, out, depth);
  if (c == 't' && text.compare(pos, 4, "true") == 0) {
    pos += 4;
    out = JsonValue::make_bool(true);
    return true;
  }
  if (c == 'f' && text.compare(pos, 5, "false") == 0) {
    pos += 5;
    out = JsonValue::make_bool(false);
    return true;
  }
  if (c == 'n' && text.compare(pos, 4, "null") == 0) {
    pos += 4;
    out = JsonValue();
    return true;
  }
  if (c == '-' || (c >= '0' && c <= '9')) {
    double v = 0.0;
    if (!parse_number(text, pos, v)) return false;
    out = JsonValue::make_number(v);
    return true;
  }
  return false;
}

inline void append_escaped(std::string& out, const std::string& raw) {
  out += '"';
  for (char c : raw) {
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\b': out += "\\b"; break;
      case '\f': out += "\\f"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (static_cast<unsigned char>(c) < 0x20) {
          char buf[8];
          std::snprintf(buf, sizeof(buf), "\\u%04x", c);
          out += buf;
        } else {
          out += c;
        }
    }
  }
  out += '"';
}

inline void append_value(std::string& out, const JsonValue& v) {
  switch (v.type) {
    case JsonValue::Type::Null:
      out += "null";
      break;
    case JsonValue::Type::Bool:
      out += v.boolean ? "true" : "false";
      break;
    case JsonValue::Type::Number: {
      char buf[32];
      if (v.number == static_cast<double>(static_cast<long long>(v.number))) {
        std::snprintf(buf, sizeof(buf), "%lld", static_cast<long long>(v.number));
      } else {
        // Same text as "%.17g" in the "C" locale.
        const auto res = std::to_chars(buf, buf + sizeof(buf) - 1, v.number, std::chars_format::general, 17);
        *res.ptr = '\0';
      }
      out += buf;
      break;
    }
    case JsonValue::Type::String:
      append_escaped(out, v.str);
      break;
    case JsonValue::Type::Array: {
      out += '[';
      bool first = true;
      for (const auto& item : v.array) {
        if (!first) out += ',';
        first = false;
        append_value(out, item);
      }
      out += ']';
      break;
    }
    case JsonValue::Type::Object: {
      out += '{';
      bool first = true;
      for (const auto& [key, value] : v.object) {
        if (!first) out += ',';
        first = false;
        append_escaped(out, key);
        out += ':';
        append_value(out, value);
      }
      out += '}';
      break;
    }
  }
}

}  // namespace json_detail

inline bool json_parse(const std::string& text, JsonValue& out) {
  size_t pos = 0;
  if (!json_detail::parse_value(text, pos, out, 0)) return false;
  json_detail::skip_ws(text, pos);
  return pos == text.size();
}

inline std::string json_stringify(const JsonValue& v) {
  std::string out;
  json_detail::append_value(out, v);
  return out;
}

}  // namespace rp::dashboard::json
