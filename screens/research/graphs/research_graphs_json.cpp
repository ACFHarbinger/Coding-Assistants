#include "dashboard/screens/research/graphs/research_graphs_json.hpp"

#include <charconv>
#include <cmath>
#include <cstdint>
#include <system_error>

namespace rp::dashboard::research_graphs {

JsonValue JsonValue::make_null() { return JsonValue{}; }

JsonValue JsonValue::make_bool(bool v) {
  JsonValue j;
  j.kind = Kind::Bool;
  j.boolean = v;
  return j;
}

JsonValue JsonValue::make_number_text(std::string literal) {
  JsonValue j;
  j.kind = Kind::Number;
  j.text = std::move(literal);
  return j;
}

JsonValue JsonValue::make_string(std::string decoded) {
  JsonValue j;
  j.kind = Kind::String;
  j.text = std::move(decoded);
  return j;
}

bool JsonValue::is_integer_literal() const {
  if (kind != Kind::Number) return false;
  return text.find_first_of(".eE") == std::string::npos;
}

const JsonValue* JsonValue::find(const std::string& key) const {
  if (kind != Kind::Object) return nullptr;
  for (const auto& m : members) {
    if (m.first == key) return &m.second;
  }
  return nullptr;
}

JsonValue* JsonValue::find(const std::string& key) {
  if (kind != Kind::Object) return nullptr;
  for (auto& m : members) {
    if (m.first == key) return &m.second;
  }
  return nullptr;
}

namespace {

bool parse_double(const std::string& s, double* out) {
  const char* b = s.data();
  const char* e = s.data() + s.size();
  auto r = std::from_chars(b, e, *out);
  return r.ec == std::errc() && r.ptr == e;
}

}  // namespace

bool json_equal(const JsonValue& a, const JsonValue& b) {
  if (a.kind != b.kind) return false;
  switch (a.kind) {
    case JsonValue::Kind::Null:
      return true;
    case JsonValue::Kind::Bool:
      return a.boolean == b.boolean;
    case JsonValue::Kind::Number: {
      if (a.text == b.text) return true;
      if (a.is_integer_literal() != b.is_integer_literal()) return false;
      if (a.is_integer_literal()) return false;  // distinct integer spellings
      double x = 0, y = 0;
      return parse_double(a.text, &x) && parse_double(b.text, &y) && x == y;
    }
    case JsonValue::Kind::String:
      return a.text == b.text;
    case JsonValue::Kind::Array:
      if (a.items.size() != b.items.size()) return false;
      for (size_t i = 0; i < a.items.size(); ++i) {
        if (!json_equal(a.items[i], b.items[i])) return false;
      }
      return true;
    case JsonValue::Kind::Object:
      if (a.members.size() != b.members.size()) return false;
      for (size_t i = 0; i < a.members.size(); ++i) {
        if (a.members[i].first != b.members[i].first) return false;
        if (!json_equal(a.members[i].second, b.members[i].second)) return false;
      }
      return true;
  }
  return false;
}

// ---------------------------------------------------------------------------
// Parser
// ---------------------------------------------------------------------------
namespace {

constexpr int kMaxDepth = 256;

struct Parser {
  const std::string& s;
  size_t i = 0;
  std::string err;

  explicit Parser(const std::string& src) : s(src) {}

  bool fail(const std::string& what) {
    if (err.empty()) {
      size_t line = 1, col = 1;
      for (size_t k = 0; k < i && k < s.size(); ++k) {
        if (s[k] == '\n') {
          ++line;
          col = 1;
        } else {
          ++col;
        }
      }
      err = what + " at line " + std::to_string(line) + ", column " + std::to_string(col);
    }
    return false;
  }

  void ws() {
    while (i < s.size() && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r')) ++i;
  }

  static void append_utf8(std::string& out, uint32_t cp) {
    if (cp < 0x80) {
      out.push_back(static_cast<char>(cp));
    } else if (cp < 0x800) {
      out.push_back(static_cast<char>(0xC0 | (cp >> 6)));
      out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else if (cp < 0x10000) {
      out.push_back(static_cast<char>(0xE0 | (cp >> 12)));
      out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
      out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else {
      out.push_back(static_cast<char>(0xF0 | (cp >> 18)));
      out.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
      out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
      out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    }
  }

  bool hex4(uint32_t* out) {
    if (i + 4 > s.size()) return fail("truncated \\u escape");
    uint32_t v = 0;
    for (int k = 0; k < 4; ++k) {
      const char c = s[i++];
      v <<= 4;
      if (c >= '0' && c <= '9') v |= static_cast<uint32_t>(c - '0');
      else if (c >= 'a' && c <= 'f') v |= static_cast<uint32_t>(c - 'a' + 10);
      else if (c >= 'A' && c <= 'F') v |= static_cast<uint32_t>(c - 'A' + 10);
      else return fail("bad \\u escape");
    }
    *out = v;
    return true;
  }

  bool string(std::string* decoded, std::string* raw) {
    const size_t start = i;
    if (i >= s.size() || s[i] != '"') return fail("expected string");
    ++i;
    std::string out;
    while (true) {
      if (i >= s.size()) return fail("unterminated string");
      const unsigned char c = static_cast<unsigned char>(s[i]);
      if (c == '"') {
        ++i;
        break;
      }
      if (c < 0x20) return fail("control character in string");
      if (c != '\\') {
        out.push_back(static_cast<char>(c));
        ++i;
        continue;
      }
      ++i;
      if (i >= s.size()) return fail("unterminated escape");
      const char e = s[i++];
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
          if (!hex4(&cp)) return false;
          if (cp >= 0xD800 && cp <= 0xDBFF) {
            uint32_t lo = 0;
            if (i + 2 <= s.size() && s[i] == '\\' && s[i + 1] == 'u') {
              i += 2;
              if (!hex4(&lo)) return false;
              if (lo >= 0xDC00 && lo <= 0xDFFF) {
                cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
              } else {
                return fail("bad surrogate pair");
              }
            } else {
              return fail("lone surrogate");
            }
          }
          append_utf8(out, cp);
          break;
        }
        default:
          return fail("bad escape");
      }
    }
    if (decoded) *decoded = std::move(out);
    if (raw) *raw = s.substr(start, i - start);
    return true;
  }

  bool number(JsonValue* out) {
    const size_t start = i;
    if (i < s.size() && s[i] == '-') ++i;
    if (i >= s.size()) return fail("bad number");
    if (s[i] == '0') {
      ++i;
    } else if (s[i] >= '1' && s[i] <= '9') {
      while (i < s.size() && s[i] >= '0' && s[i] <= '9') ++i;
    } else {
      return fail("bad number");
    }
    if (i < s.size() && s[i] == '.') {
      ++i;
      if (i >= s.size() || !(s[i] >= '0' && s[i] <= '9')) return fail("bad fraction");
      while (i < s.size() && s[i] >= '0' && s[i] <= '9') ++i;
    }
    if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
      ++i;
      if (i < s.size() && (s[i] == '+' || s[i] == '-')) ++i;
      if (i >= s.size() || !(s[i] >= '0' && s[i] <= '9')) return fail("bad exponent");
      while (i < s.size() && s[i] >= '0' && s[i] <= '9') ++i;
    }
    *out = JsonValue::make_number_text(s.substr(start, i - start));
    return true;
  }

  bool literal(const char* word) {
    const std::string w(word);
    if (s.compare(i, w.size(), w) != 0) return fail("unexpected token");
    i += w.size();
    return true;
  }

  bool value(JsonValue* out, int depth) {
    if (depth > kMaxDepth) return fail("nesting too deep");
    ws();
    if (i >= s.size()) return fail("unexpected end of input");
    const char c = s[i];
    if (c == '{') {
      ++i;
      out->kind = JsonValue::Kind::Object;
      ws();
      if (i < s.size() && s[i] == '}') {
        ++i;
        return true;
      }
      while (true) {
        ws();
        std::string key;
        if (!string(&key, nullptr)) return false;
        ws();
        if (i >= s.size() || s[i] != ':') return fail("expected ':'");
        ++i;
        JsonValue v;
        if (!value(&v, depth + 1)) return false;
        out->members.emplace_back(std::move(key), std::move(v));
        ws();
        if (i < s.size() && s[i] == ',') {
          ++i;
          continue;
        }
        if (i < s.size() && s[i] == '}') {
          ++i;
          return true;
        }
        return fail("expected ',' or '}'");
      }
    }
    if (c == '[') {
      ++i;
      out->kind = JsonValue::Kind::Array;
      ws();
      if (i < s.size() && s[i] == ']') {
        ++i;
        return true;
      }
      while (true) {
        JsonValue v;
        if (!value(&v, depth + 1)) return false;
        out->items.push_back(std::move(v));
        ws();
        if (i < s.size() && s[i] == ',') {
          ++i;
          continue;
        }
        if (i < s.size() && s[i] == ']') {
          ++i;
          return true;
        }
        return fail("expected ',' or ']'");
      }
    }
    if (c == '"') {
      out->kind = JsonValue::Kind::String;
      return string(&out->text, &out->raw);
    }
    if (c == 't') {
      *out = JsonValue::make_bool(true);
      return literal("true");
    }
    if (c == 'f') {
      *out = JsonValue::make_bool(false);
      return literal("false");
    }
    if (c == 'n') {
      *out = JsonValue::make_null();
      return literal("null");
    }
    if (c == '-' || (c >= '0' && c <= '9')) return number(out);
    return fail("unexpected character");
  }
};

void escape_into(std::string& out, const std::string& text) {
  out.push_back('"');
  for (const char ch : text) {
    const unsigned char c = static_cast<unsigned char>(ch);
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
          static const char* hex = "0123456789abcdef";
          out += "\\u00";
          out.push_back(hex[c >> 4]);
          out.push_back(hex[c & 0xF]);
        } else {
          out.push_back(static_cast<char>(c));
        }
    }
  }
  out.push_back('"');
}

void write_scalar(std::string& out, const JsonValue& v) {
  switch (v.kind) {
    case JsonValue::Kind::Null: out += "null"; break;
    case JsonValue::Kind::Bool: out += v.boolean ? "true" : "false"; break;
    case JsonValue::Kind::Number: out += v.text; break;
    case JsonValue::Kind::String:
      if (!v.raw.empty()) {
        out += v.raw;
      } else {
        escape_into(out, v.text);
      }
      break;
    default: break;
  }
}

void write_pretty(std::string& out, const JsonValue& v, int indent) {
  const std::string pad(static_cast<size_t>(indent) * 2, ' ');
  const std::string inner(static_cast<size_t>(indent + 1) * 2, ' ');
  if (v.kind == JsonValue::Kind::Object) {
    if (v.members.empty()) {
      out += "{}";
      return;
    }
    out += "{\n";
    for (size_t k = 0; k < v.members.size(); ++k) {
      out += inner;
      escape_into(out, v.members[k].first);
      out += ": ";
      write_pretty(out, v.members[k].second, indent + 1);
      if (k + 1 < v.members.size()) out.push_back(',');
      out.push_back('\n');
    }
    out += pad;
    out.push_back('}');
    return;
  }
  if (v.kind == JsonValue::Kind::Array) {
    if (v.items.empty()) {
      out += "[]";
      return;
    }
    out += "[\n";
    for (size_t k = 0; k < v.items.size(); ++k) {
      out += inner;
      write_pretty(out, v.items[k], indent + 1);
      if (k + 1 < v.items.size()) out.push_back(',');
      out.push_back('\n');
    }
    out += pad;
    out.push_back(']');
    return;
  }
  write_scalar(out, v);
}

void write_compact(std::string& out, const JsonValue& v) {
  if (v.kind == JsonValue::Kind::Object) {
    out.push_back('{');
    for (size_t k = 0; k < v.members.size(); ++k) {
      if (k) out += ", ";
      escape_into(out, v.members[k].first);
      out += ": ";
      write_compact(out, v.members[k].second);
    }
    out.push_back('}');
    return;
  }
  if (v.kind == JsonValue::Kind::Array) {
    out.push_back('[');
    for (size_t k = 0; k < v.items.size(); ++k) {
      if (k) out += ", ";
      write_compact(out, v.items[k]);
    }
    out.push_back(']');
    return;
  }
  write_scalar(out, v);
}

}  // namespace

bool parse_json(const std::string& text, JsonValue* out, std::string* error) {
  Parser p(text);
  // Tolerate a UTF-8 byte order mark written by some editors.
  if (text.size() >= 3 && static_cast<unsigned char>(text[0]) == 0xEF &&
      static_cast<unsigned char>(text[1]) == 0xBB && static_cast<unsigned char>(text[2]) == 0xBF) {
    p.i = 3;
  }
  JsonValue v;
  if (!p.value(&v, 0)) {
    if (error) *error = p.err;
    return false;
  }
  p.ws();
  if (p.i != text.size()) {
    p.fail("trailing characters after JSON document");
    if (error) *error = p.err;
    return false;
  }
  *out = std::move(v);
  return true;
}

std::string serialize_json(const JsonValue& value) {
  std::string out;
  write_pretty(out, value, 0);
  out.push_back('\n');
  return out;
}

std::string compact_json(const JsonValue& value) {
  std::string out;
  write_compact(out, value);
  return out;
}

std::string format_float(double v) {
  if (std::isnan(v)) return "NaN";
  if (std::isinf(v)) return v > 0 ? "Infinity" : "-Infinity";
  char buf[64];
  auto r = std::to_chars(buf, buf + sizeof(buf), v);
  std::string s(buf, r.ptr);
  if (s.find_first_of(".eE") == std::string::npos) s += ".0";
  return s;
}

}  // namespace rp::dashboard::research_graphs
