// Shared stdlib-only JSON reader for the Lore Atlas lanes (map, shell, graph, tiles).
// Header-only, Qt-free, strict RFC 8259, numbers always parsed in the C locale.
#pragma once

#include <cctype>
#include <cmath>
#include <cstdint>
#include <locale>
#include <map>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <variant>
#include <vector>

namespace rp::dashboard::atlas_json {

// ---------------------------------------------------------------------------
// Minimal self-contained C++17 JSON parser (Qt-free, zero external deps).
// ---------------------------------------------------------------------------
struct JsonValue {
  using Object = std::map<std::string, JsonValue>;
  using Array = std::vector<JsonValue>;
  using Storage = std::variant<std::nullptr_t, bool, double, std::string, Array, Object>;

  Storage data = nullptr;

  bool is_null() const { return std::holds_alternative<std::nullptr_t>(data); }
  bool is_bool() const { return std::holds_alternative<bool>(data); }
  bool is_number() const { return std::holds_alternative<double>(data); }
  bool is_string() const { return std::holds_alternative<std::string>(data); }
  bool is_array() const { return std::holds_alternative<Array>(data); }
  bool is_object() const { return std::holds_alternative<Object>(data); }

  const Object* as_object() const { return std::get_if<Object>(&data); }
  const Array* as_array() const { return std::get_if<Array>(&data); }
  std::string as_string(std::string fallback = {}) const {
    if (auto* s = std::get_if<std::string>(&data)) return *s;
    return fallback;
  }
  double as_double(double fallback = 0.0) const {
    if (auto* d = std::get_if<double>(&data)) return *d;
    return fallback;
  }
  int as_int(int fallback = 0) const {
    if (auto* d = std::get_if<double>(&data)) return static_cast<int>(std::llround(*d));
    return fallback;
  }

  const JsonValue* get(const std::string& key) const {
    const auto* obj = as_object();
    if (!obj) return nullptr;
    auto it = obj->find(key);
    return it == obj->end() ? nullptr : &it->second;
  }

  // Child lookups with a fallback (map lane helpers).
  std::string str_or(const std::string& key, const std::string& fallback = "") const {
    const JsonValue* child = get(key);
    return child && child->is_string() ? child->as_string() : fallback;
  }
  int int_or(const std::string& key, int fallback = 0) const {
    const JsonValue* child = get(key);
    return child && child->is_number() ? child->as_int() : fallback;
  }
  double dbl_or(const std::string& key, double fallback = 0.0) const {
    const JsonValue* child = get(key);
    return child && child->is_number() ? child->as_double() : fallback;
  }
};

class JsonParser {
 public:
  explicit JsonParser(std::string_view src) : src_(src) {}

  bool parse(JsonValue& out, std::string* err) {
    skip_ws();
    if (!parse_value(out, 0)) {
      if (err) *err = error_.empty() ? "invalid JSON" : error_;
      return false;
    }
    skip_ws();
    if (pos_ != src_.size()) {
      if (err) *err = "trailing characters after JSON document";
      return false;
    }
    return true;
  }

 private:
  void skip_ws() {
    while (pos_ < src_.size()) {
      unsigned char c = static_cast<unsigned char>(src_[pos_]);
      if (c == ' ' || c == '\t' || c == '\r' || c == '\n') {
        ++pos_;
      } else {
        break;
      }
    }
  }

  bool fail(std::string msg) {
    if (error_.empty()) error_ = std::move(msg);
    return false;
  }

  bool parse_value(JsonValue& out, int depth) {
    if (depth > 64) return fail("JSON nesting depth exceeded");
    skip_ws();
    if (pos_ >= src_.size()) return fail("unexpected end of JSON");
    const char c = src_[pos_];
    if (c == '{') return parse_object(out, depth + 1);
    if (c == '[') return parse_array(out, depth + 1);
    if (c == '"') {
      std::string s;
      if (!parse_string(s)) return false;
      out.data = std::move(s);
      return true;
    }
    if (c == 't') return parse_literal("true", JsonValue{true}, out);
    if (c == 'f') return parse_literal("false", JsonValue{false}, out);
    if (c == 'n') return parse_literal("null", JsonValue{nullptr}, out);
    if (c == '-' || std::isdigit(static_cast<unsigned char>(c))) return parse_number(out);
    return fail(std::string("unexpected token '") + c + "'");
  }

  bool parse_literal(std::string_view lit, JsonValue val, JsonValue& out) {
    if (src_.substr(pos_, lit.size()) != lit) return fail("invalid literal");
    pos_ += lit.size();
    out = std::move(val);
    return true;
  }

  static void append_utf8(std::string& out, uint32_t cp) {
    if (cp <= 0x7F) {
      out.push_back(static_cast<char>(cp));
    } else if (cp <= 0x7FF) {
      out.push_back(static_cast<char>(0xC0 | ((cp >> 6) & 0x1F)));
      out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else if (cp <= 0xFFFF) {
      out.push_back(static_cast<char>(0xE0 | ((cp >> 12) & 0x0F)));
      out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
      out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else if (cp <= 0x10FFFF) {
      out.push_back(static_cast<char>(0xF0 | ((cp >> 18) & 0x07)));
      out.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
      out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
      out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    }
  }

  bool parse_hex4(uint32_t& out) {
    if (pos_ + 4 > src_.size()) return fail("truncated \\u escape");
    uint32_t v = 0;
    for (int i = 0; i < 4; ++i) {
      char c = src_[pos_++];
      v <<= 4;
      if (c >= '0' && c <= '9') {
        v |= static_cast<uint32_t>(c - '0');
      } else if (c >= 'a' && c <= 'f') {
        v |= static_cast<uint32_t>(10 + (c - 'a'));
      } else if (c >= 'A' && c <= 'F') {
        v |= static_cast<uint32_t>(10 + (c - 'A'));
      } else {
        return fail("invalid hex digit in \\u escape");
      }
    }
    out = v;
    return true;
  }

  bool parse_string(std::string& out) {
    if (pos_ >= src_.size() || src_[pos_] != '"') return fail("expected '\"'");
    ++pos_;
    out.clear();
    while (pos_ < src_.size()) {
      char c = src_[pos_++];
      if (c == '"') return true;
      if (c == '\\') {
        if (pos_ >= src_.size()) return fail("unterminated escape sequence");
        char e = src_[pos_++];
        switch (e) {
          case '"': out.push_back('"'); break;
          case '\\': out.push_back('\\'); break;
          case '/': out.push_back('/'); break;
          case 'b': out.push_back('\b'); break;
          case 'f': out.push_back('\f'); break;
          case 'n': out.push_back('\n'); break;
          case 'r': out.push_back('\r'); break;
          case 't': out.push_back('\t'); break;
          case 'u': {
            uint32_t cp = 0;
            if (!parse_hex4(cp)) return false;
            if (cp >= 0xD800 && cp <= 0xDBFF && pos_ + 2 <= src_.size() &&
                src_[pos_] == '\\' && src_[pos_ + 1] == 'u') {
              pos_ += 2;
              uint32_t low = 0;
              if (!parse_hex4(low)) return false;
              if (low >= 0xDC00 && low <= 0xDFFF) {
                cp = 0x10000 + (((cp - 0xD800) << 10) | (low - 0xDC00));
              }
            }
            append_utf8(out, cp);
            break;
          }
          default:
            return fail("invalid string escape");
        }
      } else {
        out.push_back(c);
      }
    }
    return fail("unterminated string");
  }

  bool parse_number(JsonValue& out) {
    const size_t start = pos_;
    if (src_[pos_] == '-') ++pos_;
    if (pos_ >= src_.size()) return fail("invalid number");
    if (src_[pos_] == '0') {
      ++pos_;
    } else if (std::isdigit(static_cast<unsigned char>(src_[pos_]))) {
      while (pos_ < src_.size() && std::isdigit(static_cast<unsigned char>(src_[pos_]))) ++pos_;
    } else {
      return fail("invalid number");
    }
    if (pos_ < src_.size() && src_[pos_] == '.') {
      ++pos_;
      if (pos_ >= src_.size() || !std::isdigit(static_cast<unsigned char>(src_[pos_]))) {
        return fail("invalid fraction in number");
      }
      while (pos_ < src_.size() && std::isdigit(static_cast<unsigned char>(src_[pos_]))) ++pos_;
    }
    if (pos_ < src_.size() && (src_[pos_] == 'e' || src_[pos_] == 'E')) {
      ++pos_;
      if (pos_ < src_.size() && (src_[pos_] == '+' || src_[pos_] == '-')) ++pos_;
      if (pos_ >= src_.size() || !std::isdigit(static_cast<unsigned char>(src_[pos_]))) {
        return fail("invalid exponent in number");
      }
      while (pos_ < src_.size() && std::isdigit(static_cast<unsigned char>(src_[pos_]))) ++pos_;
    }
    const std::string token(src_.substr(start, pos_ - start));
    // Always the C locale: the dashboard may run with a decimal-comma LC_NUMERIC (pt_PT).
    std::istringstream iss(token);
    iss.imbue(std::locale::classic());
    double val = 0.0;
    iss >> val;
    if (iss.fail() || !iss.eof()) return fail("failed to parse number");
    out.data = val;
    return true;
  }

  bool parse_array(JsonValue& out, int depth) {
    ++pos_;  // '['
    JsonValue::Array arr;
    skip_ws();
    if (pos_ < src_.size() && src_[pos_] == ']') {
      ++pos_;
      out.data = std::move(arr);
      return true;
    }
    while (pos_ < src_.size()) {
      JsonValue elem;
      if (!parse_value(elem, depth)) return false;
      arr.push_back(std::move(elem));
      skip_ws();
      if (pos_ >= src_.size()) return fail("unterminated array");
      if (src_[pos_] == ']') {
        ++pos_;
        out.data = std::move(arr);
        return true;
      }
      if (src_[pos_] != ',') return fail("expected ',' or ']' in array");
      ++pos_;
    }
    return fail("unterminated array");
  }

  bool parse_object(JsonValue& out, int depth) {
    ++pos_;  // '{'
    JsonValue::Object obj;
    skip_ws();
    if (pos_ < src_.size() && src_[pos_] == '}') {
      ++pos_;
      out.data = std::move(obj);
      return true;
    }
    while (pos_ < src_.size()) {
      skip_ws();
      std::string key;
      if (!parse_string(key)) return false;
      skip_ws();
      if (pos_ >= src_.size() || src_[pos_] != ':') return fail("expected ':' in object");
      ++pos_;
      JsonValue val;
      if (!parse_value(val, depth)) return false;
      obj[std::move(key)] = std::move(val);
      skip_ws();
      if (pos_ >= src_.size()) return fail("unterminated object");
      if (src_[pos_] == '}') {
        ++pos_;
        out.data = std::move(obj);
        return true;
      }
      if (src_[pos_] != ',') return fail("expected ',' or '}' in object");
      ++pos_;
    }
    return fail("unterminated object");
  }

  std::string_view src_;
  size_t pos_ = 0;
  std::string error_;
};

// Parses a whole document; on failure returns false and sets *err.
inline bool parse_json(std::string_view text, JsonValue& out, std::string* err = nullptr) {
  return JsonParser(text).parse(out, err);
}

}  // namespace rp::dashboard::atlas_json
