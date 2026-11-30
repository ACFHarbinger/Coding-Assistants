#pragma once

// Research copy (own namespace, locale-independent number parsing; the other
// screens share an identical copy in rp::dashboard::json_lite).
// Minimal, dependency-free C++17 JSON parser and serializer for Qt-free dashboard
// screen cores (#222). Handles full RFC 8259 JSON (objects, arrays, strings
// with escapes including \uXXXX -> UTF-8, numbers, booleans, null).

#include <cctype>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <system_error>
#include <optional>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace rp::dashboard::research::json_lite {

struct Value {
  enum class Type { Null, Bool, Int, Double, String, Array, Object };

  Type type = Type::Null;
  bool bool_val = false;
  int64_t int_val = 0;
  double double_val = 0.0;
  std::string str_val;
  std::vector<Value> arr_val;
  std::vector<std::pair<std::string, Value>> obj_val;

  static Value null() { return Value{}; }
  static Value boolean(bool b) {
    Value v;
    v.type = Type::Bool;
    v.bool_val = b;
    return v;
  }
  static Value integer(int64_t n) {
    Value v;
    v.type = Type::Int;
    v.int_val = n;
    v.double_val = static_cast<double>(n);
    return v;
  }
  static Value number(double d) {
    Value v;
    v.type = Type::Double;
    v.double_val = d;
    v.int_val = static_cast<int64_t>(std::llround(d));
    return v;
  }
  static Value string(std::string s) {
    Value v;
    v.type = Type::String;
    v.str_val = std::move(s);
    return v;
  }
  static Value array(std::vector<Value> items = {}) {
    Value v;
    v.type = Type::Array;
    v.arr_val = std::move(items);
    return v;
  }
  static Value object(std::vector<std::pair<std::string, Value>> fields = {}) {
    Value v;
    v.type = Type::Object;
    v.obj_val = std::move(fields);
    return v;
  }

  bool is_null() const { return type == Type::Null; }
  bool is_bool() const { return type == Type::Bool; }
  bool is_int() const { return type == Type::Int; }
  bool is_number() const { return type == Type::Int || type == Type::Double; }
  bool is_string() const { return type == Type::String; }
  bool is_array() const { return type == Type::Array; }
  bool is_object() const { return type == Type::Object; }

  const Value* find(std::string_view key) const {
    if (type != Type::Object) return nullptr;
    for (const auto& kv : obj_val) {
      if (kv.first == key) return &kv.second;
    }
    return nullptr;
  }

  std::string string_or(std::string_view key, const std::string& fallback = "") const {
    const auto* v = find(key);
    return (v && v->is_string()) ? v->str_val : fallback;
  }

  int64_t int_or(std::string_view key, int64_t fallback = 0) const {
    const auto* v = find(key);
    if (!v) return fallback;
    if (v->type == Type::Int) return v->int_val;
    if (v->type == Type::Double) return static_cast<int64_t>(std::llround(v->double_val));
    return fallback;
  }

  bool bool_or(std::string_view key, bool fallback = false) const {
    const auto* v = find(key);
    return (v && v->is_bool()) ? v->bool_val : fallback;
  }

  std::optional<int64_t> opt_int(std::string_view key) const {
    const auto* v = find(key);
    if (!v || !v->is_number()) return std::nullopt;
    return v->type == Type::Int ? v->int_val
                                : static_cast<int64_t>(std::llround(v->double_val));
  }

  std::optional<std::string> opt_string(std::string_view key) const {
    const auto* v = find(key);
    if (!v || !v->is_string()) return std::nullopt;
    return v->str_val;
  }
};

inline void append_utf8(std::string& out, uint32_t cp) {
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

class Parser {
 public:
  explicit Parser(std::string_view src) : src_(src) {}

  bool parse(Value& out) {
    skip_ws();
    if (!parse_value(out)) return false;
    skip_ws();
    return pos_ == src_.size();
  }

 private:
  void skip_ws() {
    while (pos_ < src_.size() &&
           std::isspace(static_cast<unsigned char>(src_[pos_]))) {
      ++pos_;
    }
  }

  bool consume(char expected) {
    skip_ws();
    if (pos_ < src_.size() && src_[pos_] == expected) {
      ++pos_;
      return true;
    }
    return false;
  }

  bool parse_hex4(uint32_t& out) {
    if (pos_ + 4 > src_.size()) return false;
    uint32_t v = 0;
    for (int i = 0; i < 4; ++i) {
      char c = src_[pos_++];
      v <<= 4;
      if (c >= '0' && c <= '9') v |= static_cast<uint32_t>(c - '0');
      else if (c >= 'a' && c <= 'f') v |= static_cast<uint32_t>(c - 'a' + 10);
      else if (c >= 'A' && c <= 'F') v |= static_cast<uint32_t>(c - 'A' + 10);
      else return false;
    }
    out = v;
    return true;
  }

  bool parse_string(std::string& out) {
    if (pos_ >= src_.size() || src_[pos_] != '"') return false;
    ++pos_;
    out.clear();
    while (pos_ < src_.size()) {
      char c = src_[pos_++];
      if (c == '"') return true;
      if (static_cast<unsigned char>(c) < 0x20) return false;
      if (c == '\\') {
        if (pos_ >= src_.size()) return false;
        char esc = src_[pos_++];
        switch (esc) {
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
          default: return false;
        }
      } else {
        out.push_back(c);
      }
    }
    return false;
  }

  bool parse_number(Value& out) {
    const size_t start = pos_;
    bool is_float = false;
    if (pos_ < src_.size() && src_[pos_] == '-') ++pos_;
    const size_t digits_start = pos_;
    while (pos_ < src_.size() && std::isdigit(static_cast<unsigned char>(src_[pos_]))) ++pos_;
    if (pos_ == digits_start) return false;
    if (pos_ < src_.size() && src_[pos_] == '.') {
      is_float = true;
      ++pos_;
      const size_t frac_start = pos_;
      while (pos_ < src_.size() && std::isdigit(static_cast<unsigned char>(src_[pos_]))) ++pos_;
      if (pos_ == frac_start) return false;
    }
    if (pos_ < src_.size() && (src_[pos_] == 'e' || src_[pos_] == 'E')) {
      is_float = true;
      ++pos_;
      if (pos_ < src_.size() && (src_[pos_] == '+' || src_[pos_] == '-')) ++pos_;
      const size_t exp_start = pos_;
      while (pos_ < src_.size() && std::isdigit(static_cast<unsigned char>(src_[pos_]))) ++pos_;
      if (pos_ == exp_start) return false;
    }
    std::string tok(src_.substr(start, pos_ - start));
    if (!is_float) {
      char* end = nullptr;
      long long val = std::strtoll(tok.c_str(), &end, 10);
      if (end == tok.c_str() + tok.size()) {
        out = Value::integer(static_cast<int64_t>(val));
        return true;
      }
    }
    // std::from_chars is locale-independent. std::strtod follows LC_NUMERIC,
    // which QApplication applies from the environment, so under a locale with
    // a decimal comma (e.g. pt_PT) strtod would reject "0.7546".
    double d = 0.0;
    const auto res = std::from_chars(tok.data(), tok.data() + tok.size(), d);
    if (res.ec != std::errc() || res.ptr != tok.data() + tok.size() || !std::isfinite(d)) {
      return false;
    }
    out = Value::number(d);
    return true;
  }

  bool parse_array(Value& out) {
    if (!consume('[')) return false;
    out = Value::array();
    if (consume(']')) return true;
    while (true) {
      Value elem;
      if (!parse_value(elem)) return false;
      out.arr_val.push_back(std::move(elem));
      if (consume(']')) return true;
      if (!consume(',')) return false;
    }
  }

  bool parse_object(Value& out) {
    if (!consume('{')) return false;
    out = Value::object();
    if (consume('}')) return true;
    while (true) {
      skip_ws();
      std::string key;
      if (!parse_string(key)) return false;
      if (!consume(':')) return false;
      Value val;
      if (!parse_value(val)) return false;
      out.obj_val.emplace_back(std::move(key), std::move(val));
      if (consume('}')) return true;
      if (!consume(',')) return false;
    }
  }

  bool parse_value(Value& out) {
    skip_ws();
    if (pos_ >= src_.size()) return false;
    char c = src_[pos_];
    if (c == '{') return parse_object(out);
    if (c == '[') return parse_array(out);
    if (c == '"') {
      out.type = Value::Type::String;
      return parse_string(out.str_val);
    }
    if (c == 't' && src_.substr(pos_, 4) == "true") {
      pos_ += 4;
      out = Value::boolean(true);
      return true;
    }
    if (c == 'f' && src_.substr(pos_, 5) == "false") {
      pos_ += 5;
      out = Value::boolean(false);
      return true;
    }
    if (c == 'n' && src_.substr(pos_, 4) == "null") {
      pos_ += 4;
      out = Value::null();
      return true;
    }
    if (c == '-' || std::isdigit(static_cast<unsigned char>(c))) {
      return parse_number(out);
    }
    return false;
  }

  std::string_view src_;
  size_t pos_ = 0;
};

inline bool parse(std::string_view text, Value& out) {
  Parser p(text);
  return p.parse(out);
}

inline void write_escaped_string(std::ostringstream& os, std::string_view s) {
  os << '"';
  for (unsigned char c : s) {
    switch (c) {
      case '"': os << "\\\""; break;
      case '\\': os << "\\\\"; break;
      case '\b': os << "\\b"; break;
      case '\f': os << "\\f"; break;
      case '\n': os << "\\n"; break;
      case '\r': os << "\\r"; break;
      case '\t': os << "\\t"; break;
      default:
        if (c < 0x20) {
          char buf[8];
          std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned int>(c));
          os << buf;
        } else {
          os << static_cast<char>(c);
        }
        break;
    }
  }
  os << '"';
}

inline void dump_into(std::ostringstream& os, const Value& v) {
  switch (v.type) {
    case Value::Type::Null:
      os << "null";
      break;
    case Value::Type::Bool:
      os << (v.bool_val ? "true" : "false");
      break;
    case Value::Type::Int:
      os << v.int_val;
      break;
    case Value::Type::Double:
      if (std::isfinite(v.double_val)) os << v.double_val;
      else os << "null";
      break;
    case Value::Type::String:
      write_escaped_string(os, v.str_val);
      break;
    case Value::Type::Array:
      os << '[';
      for (size_t i = 0; i < v.arr_val.size(); ++i) {
        if (i > 0) os << ',';
        dump_into(os, v.arr_val[i]);
      }
      os << ']';
      break;
    case Value::Type::Object:
      os << '{';
      for (size_t i = 0; i < v.obj_val.size(); ++i) {
        if (i > 0) os << ',';
        write_escaped_string(os, v.obj_val[i].first);
        os << ':';
        dump_into(os, v.obj_val[i].second);
      }
      os << '}';
      break;
  }
}

inline std::string dump(const Value& v) {
  std::ostringstream os;
  dump_into(os, v);
  return os.str();
}

}  // namespace rp::dashboard::research::json_lite
