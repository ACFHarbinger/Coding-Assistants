#include "dashboard/screens/workbench/workbench_json.hpp"

#include <charconv>
#include <cmath>
#include <cstddef>
#include <cstdlib>
#include <limits>
#include <sstream>

namespace rp::dashboard::workbench {

JsonValue JsonValue::make_null() { return JsonValue{}; }

JsonValue JsonValue::make_bool(bool v) {
  JsonValue j;
  j.type = Type::Bool;
  j.bool_val = v;
  return j;
}

JsonValue JsonValue::make_int(std::int64_t v) {
  JsonValue j;
  j.type = Type::Int;
  j.int_val = v;
  j.double_val = static_cast<double>(v);
  return j;
}

JsonValue JsonValue::make_double(double v) {
  JsonValue j;
  j.type = Type::Double;
  j.double_val = v;
  return j;
}

JsonValue JsonValue::make_string(std::string v) {
  JsonValue j;
  j.type = Type::String;
  j.str_val = std::move(v);
  return j;
}

JsonValue JsonValue::make_array(std::vector<JsonValue> v) {
  JsonValue j;
  j.type = Type::Array;
  j.array_val = std::move(v);
  return j;
}

JsonValue JsonValue::make_object(std::vector<std::pair<std::string, JsonValue>> v) {
  JsonValue j;
  j.type = Type::Object;
  j.object_val = std::move(v);
  return j;
}

double JsonValue::as_number(double fallback) const {
  if (type == Type::Int) return static_cast<double>(int_val);
  if (type == Type::Double) return double_val;
  return fallback;
}

const JsonValue* JsonValue::find(const std::string& key) const {
  if (type != Type::Object) return nullptr;
  for (const auto& kv : object_val) {
    if (kv.first == key) return &kv.second;
  }
  return nullptr;
}

JsonValue* JsonValue::find_mut(const std::string& key) {
  if (type != Type::Object) return nullptr;
  for (auto& kv : object_val) {
    if (kv.first == key) return &kv.second;
  }
  return nullptr;
}

void JsonValue::set(std::string key, JsonValue val) {
  if (type != Type::Object) {
    type = Type::Object;
    object_val.clear();
  }
  for (auto& kv : object_val) {
    if (kv.first == key) {
      kv.second = std::move(val);
      return;
    }
  }
  object_val.emplace_back(std::move(key), std::move(val));
}

std::string format_int_c(std::int64_t v) {
  char buf[32];
  auto res = std::to_chars(buf, buf + sizeof(buf), v);
  if (res.ec == std::errc{}) return std::string(buf, res.ptr);
  return "0";
}

std::string format_double_c(double v) {
  if (!std::isfinite(v)) return "null";
  if (v == 0.0) return "0.0";
  char buf[64];
  auto res = std::to_chars(buf, buf + sizeof(buf), v);
  if (res.ec == std::errc{}) {
    std::string s(buf, res.ptr);
    if (s.find('.') == std::string::npos && s.find('e') == std::string::npos &&
        s.find('E') == std::string::npos) {
      s += ".0";
    }
    return s;
  }
  return "0.0";
}

namespace {

class Parser {
 public:
  explicit Parser(const std::string& text) : s_(text) {}

  bool parse(JsonValue* out, std::string* err) {
    skip_ws();
    if (!parse_value(out, err)) return false;
    skip_ws();
    if (pos_ != s_.size()) {
      set_err(err, "trailing characters after JSON value");
      return false;
    }
    return true;
  }

 private:
  void set_err(std::string* err, const std::string& msg) const {
    if (err) {
      *err = msg + " at offset " + format_int_c(static_cast<std::int64_t>(pos_));
    }
  }

  void skip_ws() {
    while (pos_ < s_.size()) {
      const char c = s_[pos_];
      if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
        ++pos_;
      } else {
        break;
      }
    }
  }

  bool parse_value(JsonValue* out, std::string* err, int depth = 0) {
    if (depth > 128) {
      set_err(err, "maximum JSON nesting depth exceeded");
      return false;
    }
    skip_ws();
    if (pos_ >= s_.size()) {
      set_err(err, "unexpected end of input");
      return false;
    }
    const char c = s_[pos_];
    if (c == '{') return parse_object(out, err, depth + 1);
    if (c == '[') return parse_array(out, err, depth + 1);
    if (c == '"') {
      std::string str;
      if (!parse_string(&str, err)) return false;
      *out = JsonValue::make_string(std::move(str));
      return true;
    }
    if (c == 't') return parse_literal("true", JsonValue::make_bool(true), out, err);
    if (c == 'f') return parse_literal("false", JsonValue::make_bool(false), out, err);
    if (c == 'n') return parse_literal("null", JsonValue::make_null(), out, err);
    if (c == '-' || (c >= '0' && c <= '9')) return parse_number(out, err);
    set_err(err, std::string("unexpected token '") + c + "'");
    return false;
  }

  bool parse_literal(const char* lit, JsonValue val, JsonValue* out, std::string* err) {
    for (std::size_t i = 0; lit[i] != '\0'; ++i) {
      if (pos_ >= s_.size() || s_[pos_] != lit[i]) {
        set_err(err, std::string("expected ") + lit);
        return false;
      }
      ++pos_;
    }
    *out = std::move(val);
    return true;
  }

  bool parse_object(JsonValue* out, std::string* err, int depth) {
    ++pos_;  // '{'
    JsonValue obj = JsonValue::make_object();
    skip_ws();
    if (pos_ < s_.size() && s_[pos_] == '}') {
      ++pos_;
      *out = std::move(obj);
      return true;
    }
    while (true) {
      skip_ws();
      if (pos_ >= s_.size() || s_[pos_] != '"') {
        set_err(err, "expected object key string");
        return false;
      }
      std::string key;
      if (!parse_string(&key, err)) return false;
      skip_ws();
      if (pos_ >= s_.size() || s_[pos_] != ':') {
        set_err(err, "expected ':' after object key");
        return false;
      }
      ++pos_;
      JsonValue val;
      if (!parse_value(&val, err, depth)) return false;
      obj.set(std::move(key), std::move(val));
      skip_ws();
      if (pos_ >= s_.size()) {
        set_err(err, "unterminated object");
        return false;
      }
      if (s_[pos_] == '}') {
        ++pos_;
        *out = std::move(obj);
        return true;
      }
      if (s_[pos_] != ',') {
        set_err(err, "expected ',' or '}' in object");
        return false;
      }
      ++pos_;
    }
  }

  bool parse_array(JsonValue* out, std::string* err, int depth) {
    ++pos_;  // '['
    JsonValue arr = JsonValue::make_array();
    skip_ws();
    if (pos_ < s_.size() && s_[pos_] == ']') {
      ++pos_;
      *out = std::move(arr);
      return true;
    }
    while (true) {
      JsonValue elem;
      if (!parse_value(&elem, err, depth)) return false;
      arr.array_val.push_back(std::move(elem));
      skip_ws();
      if (pos_ >= s_.size()) {
        set_err(err, "unterminated array");
        return false;
      }
      if (s_[pos_] == ']') {
        ++pos_;
        *out = std::move(arr);
        return true;
      }
      if (s_[pos_] != ',') {
        set_err(err, "expected ',' or ']' in array");
        return false;
      }
      ++pos_;
    }
  }

  static void append_utf8(std::string& dst, std::uint32_t cp) {
    if (cp <= 0x7F) {
      dst.push_back(static_cast<char>(cp));
    } else if (cp <= 0x7FF) {
      dst.push_back(static_cast<char>(0xC0 | ((cp >> 6) & 0x1F)));
      dst.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else if (cp <= 0xFFFF) {
      dst.push_back(static_cast<char>(0xE0 | ((cp >> 12) & 0x0F)));
      dst.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
      dst.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else {
      dst.push_back(static_cast<char>(0xF0 | ((cp >> 18) & 0x07)));
      dst.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
      dst.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
      dst.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    }
  }

  bool parse_hex4(std::uint32_t* out, std::string* err) {
    if (pos_ + 4 > s_.size()) {
      set_err(err, "truncated \\u escape");
      return false;
    }
    std::uint32_t val = 0;
    for (int i = 0; i < 4; ++i) {
      const char c = s_[pos_++];
      val <<= 4;
      if (c >= '0' && c <= '9') {
        val |= static_cast<std::uint32_t>(c - '0');
      } else if (c >= 'a' && c <= 'f') {
        val |= static_cast<std::uint32_t>(c - 'a' + 10);
      } else if (c >= 'A' && c <= 'F') {
        val |= static_cast<std::uint32_t>(c - 'A' + 10);
      } else {
        set_err(err, "invalid hex digit in \\u escape");
        return false;
      }
    }
    *out = val;
    return true;
  }

  bool parse_string(std::string* out, std::string* err) {
    ++pos_;  // '"'
    std::string res;
    while (pos_ < s_.size()) {
      const char c = s_[pos_++];
      if (c == '"') {
        *out = std::move(res);
        return true;
      }
      if (static_cast<unsigned char>(c) < 0x20) {
        set_err(err, "unescaped control character in string");
        return false;
      }
      if (c != '\\') {
        res.push_back(c);
        continue;
      }
      if (pos_ >= s_.size()) {
        set_err(err, "unterminated escape sequence");
        return false;
      }
      const char esc = s_[pos_++];
      switch (esc) {
        case '"': res.push_back('"'); break;
        case '\\': res.push_back('\\'); break;
        case '/': res.push_back('/'); break;
        case 'b': res.push_back('\b'); break;
        case 'f': res.push_back('\f'); break;
        case 'n': res.push_back('\n'); break;
        case 'r': res.push_back('\r'); break;
        case 't': res.push_back('\t'); break;
        case 'u': {
          std::uint32_t cp = 0;
          if (!parse_hex4(&cp, err)) return false;
          if (cp >= 0xD800 && cp <= 0xDBFF && pos_ + 2 <= s_.size() && s_[pos_] == '\\' &&
              s_[pos_ + 1] == 'u') {
            pos_ += 2;
            std::uint32_t lo = 0;
            if (!parse_hex4(&lo, err)) return false;
            if (lo >= 0xDC00 && lo <= 0xDFFF) {
              cp = 0x10000 + (((cp - 0xD800) << 10) | (lo - 0xDC00));
            }
          }
          append_utf8(res, cp);
          break;
        }
        default:
          set_err(err, "invalid escape character");
          return false;
      }
    }
    set_err(err, "unterminated string");
    return false;
  }

  bool parse_number(JsonValue* out, std::string* err) {
    const std::size_t start = pos_;
    bool is_float = false;
    if (s_[pos_] == '-') ++pos_;
    if (pos_ >= s_.size()) {
      set_err(err, "incomplete number");
      return false;
    }
    if (s_[pos_] == '0') {
      ++pos_;
    } else if (s_[pos_] >= '1' && s_[pos_] <= '9') {
      while (pos_ < s_.size() && s_[pos_] >= '0' && s_[pos_] <= '9') ++pos_;
    } else {
      set_err(err, "invalid number");
      return false;
    }
    if (pos_ < s_.size() && s_[pos_] == '.') {
      is_float = true;
      ++pos_;
      if (pos_ >= s_.size() || s_[pos_] < '0' || s_[pos_] > '9') {
        set_err(err, "invalid fractional number");
        return false;
      }
      while (pos_ < s_.size() && s_[pos_] >= '0' && s_[pos_] <= '9') ++pos_;
    }
    if (pos_ < s_.size() && (s_[pos_] == 'e' || s_[pos_] == 'E')) {
      is_float = true;
      ++pos_;
      if (pos_ < s_.size() && (s_[pos_] == '+' || s_[pos_] == '-')) ++pos_;
      if (pos_ >= s_.size() || s_[pos_] < '0' || s_[pos_] > '9') {
        set_err(err, "invalid exponent");
        return false;
      }
      while (pos_ < s_.size() && s_[pos_] >= '0' && s_[pos_] <= '9') ++pos_;
    }
    const char* begin = s_.data() + start;
    const char* end = s_.data() + pos_;
    if (!is_float) {
      std::int64_t iv = 0;
      auto res = std::from_chars(begin, end, iv);
      if (res.ec == std::errc{} && res.ptr == end) {
        *out = JsonValue::make_int(iv);
        return true;
      }
    }
    double dv = 0.0;
    auto dres = std::from_chars(begin, end, dv);
    if (dres.ec != std::errc{} || dres.ptr != end || !std::isfinite(dv)) {
      set_err(err, "number out of range");
      return false;
    }
    *out = JsonValue::make_double(dv);
    return true;
  }

  const std::string& s_;
  std::size_t pos_ = 0;
};

void escape_string(std::string& out, const std::string& s) {
  out.push_back('"');
  for (unsigned char c : s) {
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\b': out += "\\b"; break;
      case '\f': out += "\\f"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (c < 0x20) {
          static const char kHex[] = "0123456789abcdef";
          out += "\\u00";
          out.push_back(kHex[(c >> 4) & 0x0F]);
          out.push_back(kHex[c & 0x0F]);
        } else {
          out.push_back(static_cast<char>(c));
        }
    }
  }
  out.push_back('"');
}

void dump_impl(std::string& out, const JsonValue& v, int indent, int level) {
  switch (v.type) {
    case JsonValue::Type::Null:
      out += "null";
      return;
    case JsonValue::Type::Bool:
      out += v.bool_val ? "true" : "false";
      return;
    case JsonValue::Type::Int:
      out += format_int_c(v.int_val);
      return;
    case JsonValue::Type::Double:
      out += format_double_c(v.double_val);
      return;
    case JsonValue::Type::String:
      escape_string(out, v.str_val);
      return;
    case JsonValue::Type::Array: {
      if (v.array_val.empty()) {
        out += "[]";
        return;
      }
      out.push_back('[');
      for (std::size_t i = 0; i < v.array_val.size(); ++i) {
        if (i > 0) out.push_back(',');
        if (indent > 0) {
          out.push_back('\n');
          out.append(static_cast<std::size_t>((level + 1) * indent), ' ');
        }
        dump_impl(out, v.array_val[i], indent, level + 1);
      }
      if (indent > 0) {
        out.push_back('\n');
        out.append(static_cast<std::size_t>(level * indent), ' ');
      }
      out.push_back(']');
      return;
    }
    case JsonValue::Type::Object: {
      if (v.object_val.empty()) {
        out += "{}";
        return;
      }
      out.push_back('{');
      for (std::size_t i = 0; i < v.object_val.size(); ++i) {
        if (i > 0) out.push_back(',');
        if (indent > 0) {
          out.push_back('\n');
          out.append(static_cast<std::size_t>((level + 1) * indent), ' ');
        }
        escape_string(out, v.object_val[i].first);
        out += (indent > 0) ? ": " : ":";
        dump_impl(out, v.object_val[i].second, indent, level + 1);
      }
      if (indent > 0) {
        out.push_back('\n');
        out.append(static_cast<std::size_t>(level * indent), ' ');
      }
      out.push_back('}');
      return;
    }
  }
}

}  // namespace

bool parse_json(const std::string& text, JsonValue* out, std::string* error) {
  if (!out) return false;
  Parser p(text);
  return p.parse(out, error);
}

std::string dump_json(const JsonValue& value, int indent) {
  std::string out;
  dump_impl(out, value, indent, 0);
  return out;
}

}  // namespace rp::dashboard::workbench
