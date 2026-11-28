#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <map>
#include <set>
#include <sstream>
#include <variant>

#include "dashboard/core/url_policy.hpp"

namespace rp::dashboard::atlas_shell {

namespace {

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  std::transform(out.begin(), out.end(), out.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  return out;
}

std::string trim(std::string_view sv) {
  size_t b = 0;
  while (b < sv.size() && std::isspace(static_cast<unsigned char>(sv[b]))) ++b;
  size_t e = sv.size();
  while (e > b && std::isspace(static_cast<unsigned char>(sv[e - 1]))) --e;
  return std::string(sv.substr(b, e - b));
}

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
    char* endp = nullptr;
    const double val = std::strtod(token.c_str(), &endp);
    if (!endp || *endp != '\0') return fail("failed to parse number");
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

SourceRef parse_source_value(const JsonValue* val) {
  if (!val || val->is_null()) return {};
  if (val->is_string()) return parse_source_string(val->as_string());
  if (val->is_object()) {
    SourceRef ref;
    if (const auto* f = val->get("file")) ref.file = f->as_string();
    if (const auto* a = val->get("anchor")) ref.anchor = a->as_string();
    if (const auto* q = val->get("quote")) ref.quote = q->as_string();
    if (const auto* l = val->get("line"); l && l->is_number()) ref.line = l->as_int(0);
    if (const auto* t = val->get("text")) ref.raw_text = t->as_string();
    return ref;
  }
  return {};
}

std::vector<std::string> parse_string_list(const JsonValue* val) {
  std::vector<std::string> out;
  if (!val || !val->is_array()) return out;
  for (const auto& item : *val->as_array()) {
    if (item.is_string()) out.push_back(item.as_string());
  }
  return out;
}

AtlasRegion parse_region_obj(const JsonValue& item) {
  AtlasRegion r;
  if (const auto* v = item.get("id")) r.id = v->as_string();
  if (const auto* v = item.get("title")) r.title = v->as_string();
  if (r.title.empty()) {
    if (const auto* v = item.get("name")) r.title = v->as_string();
  }
  if (r.title.empty()) r.title = r.id;
  if (const auto* v = item.get("description")) r.description = v->as_string();
  if (r.description.empty()) {
    if (const auto* v = item.get("blurb")) r.description = v->as_string();
  }
  if (const auto* uv = item.get("world_uv"); uv && uv->is_array() && uv->as_array()->size() >= 2) {
    const auto& a = *uv->as_array();
    if (a[0].is_number() && a[1].is_number()) {
      r.world_u = a[0].as_double();
      r.world_v = a[1].as_double();
      r.has_uv = true;
    }
  } else if (const auto* u = item.get("u"); u && u->is_number()) {
    if (const auto* v = item.get("v"); v && v->is_number()) {
      r.world_u = u->as_double();
      r.world_v = v->as_double();
      r.has_uv = true;
    }
  }
  if (const auto* v = item.get("placement_confidence")) r.placement_confidence = v->as_string();
  if (r.placement_confidence.empty()) {
    if (const auto* v = item.get("confidence")) r.placement_confidence = v->as_string();
  }
  if (const auto* v = item.get("coord_confidence")) r.coord_confidence = v->as_string();
  r.source = parse_source_value(item.get("source"));
  r.aliases = parse_string_list(item.get("aliases"));

  if (const auto* chars = item.get("characters"); chars && chars->is_array()) {
    for (const auto& c : *chars->as_array()) {
      RegionCharacterLink link;
      if (c.is_string()) {
        link.character_id = c.as_string();
      } else if (c.is_object()) {
        if (const auto* cid = c.get("id")) link.character_id = cid->as_string();
        if (link.character_id.empty()) {
          if (const auto* cid = c.get("character_id")) link.character_id = cid->as_string();
        }
        if (const auto* role = c.get("role")) link.role = role->as_string();
        if (const auto* conf = c.get("confidence")) link.confidence = conf->as_string();
        link.source = parse_source_value(c.get("source"));
      }
      if (!link.character_id.empty()) r.characters.push_back(std::move(link));
    }
  }
  return r;
}

// Minimal self-contained SHA-256 (FIPS 180-4) for Qt-free plate verification.
std::string compute_sha256_hex(const uint8_t* data, size_t len) {
  static constexpr std::array<uint32_t, 64> kK = {
      0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu, 0x59f111f1u,
      0x923f82a4u, 0xab1c5ed5u, 0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u,
      0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u, 0xe49b69c1u, 0xefbe4786u,
      0x0fc19dc6u, 0x240ca1ccu, 0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
      0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u,
      0x06ca6351u, 0x14292967u, 0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u,
      0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u, 0xa2bfe8a1u, 0xa81a664bu,
      0xc24b8b70u, 0xc76c51a3u, 0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
      0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au,
      0x5b9cca4fu, 0x682e6ff3u, 0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
      0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u};

  auto rotr = [](uint32_t x, uint32_t n) -> uint32_t { return (x >> n) | (x << (32u - n)); };

  std::array<uint32_t, 8> h = {0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
                               0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u};

  auto process_block = [&](const uint8_t block[64]) {
    uint32_t w[64];
    for (int i = 0; i < 16; ++i) {
      w[i] = (static_cast<uint32_t>(block[i * 4]) << 24) |
             (static_cast<uint32_t>(block[i * 4 + 1]) << 16) |
             (static_cast<uint32_t>(block[i * 4 + 2]) << 8) |
             static_cast<uint32_t>(block[i * 4 + 3]);
    }
    for (int i = 16; i < 64; ++i) {
      const uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
      const uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
      w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = h[0], b = h[1], c = h[2], d = h[3];
    uint32_t e = h[4], f = h[5], g = h[6], hh = h[7];
    for (int i = 0; i < 64; ++i) {
      const uint32_t S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const uint32_t ch = (e & f) ^ ((~e) & g);
      const uint32_t temp1 = hh + S1 + ch + kK[static_cast<size_t>(i)] + w[i];
      const uint32_t S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
      const uint32_t temp2 = S0 + maj;
      hh = g;
      g = f;
      f = e;
      e = d + temp1;
      d = c;
      c = b;
      b = a;
      a = temp1 + temp2;
    }
    h[0] += a;
    h[1] += b;
    h[2] += c;
    h[3] += d;
    h[4] += e;
    h[5] += f;
    h[6] += g;
    h[7] += hh;
  };

  size_t off = 0;
  while (off + 64 <= len) {
    process_block(data + off);
    off += 64;
  }

  uint8_t tail[128] = {};
  const size_t rem = len - off;
  for (size_t i = 0; i < rem; ++i) tail[i] = data[off + i];
  tail[rem] = 0x80;
  const size_t pad_blocks = (rem < 56) ? 1 : 2;
  const uint64_t bit_len = static_cast<uint64_t>(len) * 8ULL;
  const size_t len_pos = pad_blocks * 64 - 8;
  for (int i = 0; i < 8; ++i) {
    tail[len_pos + static_cast<size_t>(i)] = static_cast<uint8_t>((bit_len >> (56 - 8 * i)) & 0xFF);
  }
  process_block(tail);
  if (pad_blocks == 2) process_block(tail + 64);

  std::ostringstream oss;
  oss << std::hex << std::setfill('0');
  for (uint32_t v : h) oss << std::setw(8) << v;
  return oss.str();
}

std::string slugify_heading(std::string_view heading) {
  std::string out;
  for (unsigned char c : heading) {
    if (std::isalnum(c)) {
      out.push_back(static_cast<char>(std::tolower(c)));
    } else if (c == ' ' || c == '-') {
      out.push_back('-');
    }
  }
  return out;
}

}  // namespace

SourceRef parse_source_string(std::string_view raw) {
  SourceRef ref;
  ref.raw_text = trim(raw);
  if (ref.raw_text.empty()) return ref;

  // Check if the string begins with a repo-relative markdown/json path like
  // "docs/design/characters/boss_1_brief.md (stage-1 boss...)" or
  // "docs/design/bibles/lore_bible.md §4.2".
  size_t end = 0;
  while (end < ref.raw_text.size()) {
    const unsigned char c = static_cast<unsigned char>(ref.raw_text[end]);
    if (std::isspace(c) || c == '(' || c == ')' || c == ',' || c == ';') break;
    ++end;
  }
  const std::string_view head(ref.raw_text.data(), end);
  if (head.find('/') != std::string_view::npos &&
      (head.size() >= 3 && (head.substr(head.size() - 3) == ".md" ||
                            (head.size() >= 5 && head.substr(head.size() - 5) == ".json")))) {
    // Strip optional #anchor suffix from head.
    const size_t hash = head.find('#');
    if (hash != std::string_view::npos) {
      ref.file = std::string(head.substr(0, hash));
      ref.anchor = std::string(head.substr(hash));
    } else {
      ref.file = std::string(head);
    }
  }
  return ref;
}

bool parse_lore_index_json(std::string_view json_text, AtlasIndex& out, std::string* error_out) {
  JsonValue root;
  JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "lore index JSON root must be an object";
    return false;
  }

  AtlasIndex parsed;
  parsed.raw_json = std::string(json_text);

  if (const auto* iv = root.get("index_version")) {
    parsed.index_version = iv->as_int(0);
  }

  // Plate block: /lore/index uses "plate"; world_map.json may use "base_map" or "plate".
  if (const auto* plate = root.get("plate"); plate && plate->is_object()) {
    if (const auto* v = plate->get("asset_id")) parsed.plate.asset_id = v->as_string();
    if (const auto* v = plate->get("path")) parsed.plate.path = v->as_string();
    if (const auto* v = plate->get("sha256")) parsed.plate.sha256 = v->as_string();
    if (const auto* sz = plate->get("size"); sz && sz->is_array() && sz->as_array()->size() >= 2) {
      parsed.plate.width = (*sz->as_array())[0].as_int(0);
      parsed.plate.height = (*sz->as_array())[1].as_int(0);
    }
  } else if (const auto* bm = root.get("base_map"); bm && bm->is_object()) {
    if (const auto* v = bm->get("path")) parsed.plate.path = v->as_string();
    if (const auto* v = bm->get("sha256")) parsed.plate.sha256 = v->as_string();
    if (const auto* v = bm->get("width")) parsed.plate.width = v->as_int(0);
    if (const auto* v = bm->get("height")) parsed.plate.height = v->as_int(0);
  }

  // Regions (or fallback world_map.json "pins").
  const JsonValue* regions_val = root.get("regions");
  if (!regions_val) regions_val = root.get("pins");
  if (regions_val && regions_val->is_array()) {
    for (const auto& item : *regions_val->as_array()) {
      if (!item.is_object()) continue;
      AtlasRegion r = parse_region_obj(item);
      if (!r.id.empty()) parsed.regions.push_back(std::move(r));
    }
  }

  // Characters.
  if (const auto* chars = root.get("characters"); chars && chars->is_array()) {
    for (const auto& item : *chars->as_array()) {
      if (!item.is_object()) continue;
      AtlasCharacter c;
      if (const auto* v = item.get("id")) c.id = v->as_string();
      if (const auto* v = item.get("name")) c.name = v->as_string();
      if (c.name.empty()) c.name = c.id;
      if (const auto* v = item.get("kind")) c.kind = v->as_string();
      if (const auto* v = item.get("squad"); v && v->is_number()) c.squad = v->as_int(0);
      if (const auto* v = item.get("confidence")) c.confidence = v->as_string();
      c.aliases = parse_string_list(item.get("aliases"));
      c.brief = parse_source_value(item.get("brief"));
      c.lore = parse_source_value(item.get("lore"));
      c.squad_source = parse_source_value(item.get("squad_source"));
      if (const auto* links = item.get("links"); links && links->is_array()) {
        for (const auto& lv : *links->as_array()) {
          if (!lv.is_object()) continue;
          CharacterRegionLink l;
          if (const auto* v = lv.get("region_id")) l.region_id = v->as_string();
          if (const auto* v = lv.get("role")) l.role = v->as_string();
          if (const auto* v = lv.get("confidence")) l.confidence = v->as_string();
          l.source = parse_source_value(lv.get("source"));
          if (!l.region_id.empty()) c.links.push_back(std::move(l));
        }
      }
      if (!c.id.empty()) parsed.characters.push_back(std::move(c));
    }
  }

  // Factions.
  if (const auto* facs = root.get("factions"); facs && facs->is_array()) {
    for (const auto& item : *facs->as_array()) {
      if (!item.is_object()) continue;
      AtlasFaction f;
      if (const auto* v = item.get("id")) f.id = v->as_string();
      if (const auto* v = item.get("name")) f.name = v->as_string();
      if (f.name.empty()) f.name = f.id;
      if (const auto* v = item.get("confidence")) f.confidence = v->as_string();
      f.members = parse_string_list(item.get("members"));
      f.source = parse_source_value(item.get("source"));
      if (!f.id.empty()) parsed.factions.push_back(std::move(f));
    }
  }

  // Relationship graph (§7).
  if (const auto* g = root.get("graph"); g && g->is_object()) {
    if (const auto* v = g->get("source_anchor")) parsed.graph_source_anchor = v->as_string();
    if (const auto* nodes = g->get("nodes"); nodes && nodes->is_array()) {
      for (const auto& nv : *nodes->as_array()) {
        if (!nv.is_object()) continue;
        AtlasGraphNode n;
        if (const auto* v = nv.get("id")) n.id = v->as_string();
        if (const auto* v = nv.get("display")) n.display = v->as_string();
        if (n.display.empty()) n.display = n.id;
        if (const auto* v = nv.get("mermaid_id")) n.mermaid_id = v->as_string();
        if (const auto* v = nv.get("kind")) n.kind = v->as_string();
        if (const auto* v = nv.get("subgraph")) n.subgraph = v->as_string();
        if (const auto* v = nv.get("line"); v && v->is_number()) n.line = v->as_int(0);
        if (!n.id.empty()) parsed.graph_nodes.push_back(std::move(n));
      }
    }
    if (const auto* edges = g->get("edges"); edges && edges->is_array()) {
      for (const auto& ev : *edges->as_array()) {
        if (!ev.is_object()) continue;
        AtlasGraphEdge e;
        if (const auto* v = ev.get("id")) e.id = v->as_string();
        if (const auto* v = ev.get("key")) e.key = v->as_string();
        if (const auto* v = ev.get("from")) e.from = v->as_string();
        if (const auto* v = ev.get("to")) e.to = v->as_string();
        if (const auto* v = ev.get("label")) e.label = v->as_string();
        if (const auto* v = ev.get("style")) e.style = v->as_string();
        e.source = parse_source_value(ev.get("source"));
        if (!e.from.empty() || !e.to.empty()) parsed.graph_edges.push_back(std::move(e));
      }
    }
    if (const auto* subs = g->get("subgraphs"); subs && subs->is_array()) {
      for (const auto& sv : *subs->as_array()) {
        if (!sv.is_object()) continue;
        AtlasGraphSubgraph sg;
        if (const auto* v = sv.get("id")) sg.id = v->as_string();
        if (const auto* v = sv.get("label")) sg.label = v->as_string();
        sg.members = parse_string_list(sv.get("members"));
        if (!sg.id.empty()) parsed.graph_subgraphs.push_back(std::move(sg));
      }
    }
  }

  out = std::move(parsed);
  return true;
}

const AtlasRegion* find_region(const AtlasIndex& idx, std::string_view id_or_alias) {
  if (id_or_alias.empty()) return nullptr;
  for (const auto& r : idx.regions) {
    if (r.id == id_or_alias) return &r;
  }
  const std::string needle = to_lower(trim(id_or_alias));
  for (const auto& r : idx.regions) {
    if (to_lower(r.id) == needle || to_lower(r.title) == needle) return &r;
    for (const auto& a : r.aliases) {
      if (to_lower(a) == needle) return &r;
    }
  }
  return nullptr;
}

const AtlasCharacter* find_character(const AtlasIndex& idx, std::string_view id_or_alias) {
  if (id_or_alias.empty()) return nullptr;
  for (const auto& c : idx.characters) {
    if (c.id == id_or_alias) return &c;
  }
  const std::string needle = to_lower(trim(id_or_alias));
  for (const auto& c : idx.characters) {
    if (to_lower(c.id) == needle || to_lower(c.name) == needle) return &c;
    for (const auto& a : c.aliases) {
      if (to_lower(a) == needle) return &c;
    }
  }
  return nullptr;
}

const AtlasFaction* find_faction(const AtlasIndex& idx, std::string_view id_or_alias) {
  if (id_or_alias.empty()) return nullptr;
  const std::string needle = to_lower(trim(id_or_alias));
  for (const auto& f : idx.factions) {
    if (to_lower(f.id) == needle || to_lower(f.name) == needle) return &f;
  }
  return nullptr;
}

const AtlasGraphNode* find_graph_node(const AtlasIndex& idx, std::string_view id_or_mermaid) {
  if (id_or_mermaid.empty()) return nullptr;
  const std::string needle = to_lower(trim(id_or_mermaid));
  for (const auto& n : idx.graph_nodes) {
    if (to_lower(n.id) == needle || to_lower(n.mermaid_id) == needle ||
        to_lower(n.display) == needle) {
      return &n;
    }
  }
  return nullptr;
}

bool is_region_undecided(const AtlasRegion& region) {
  const std::string pc = to_lower(region.placement_confidence);
  const std::string cc = to_lower(region.coord_confidence);
  if (pc != "overseer" && pc != "doc") return true;
  if (cc != "overseer_reviewed") return true;
  for (const auto& link : region.characters) {
    if (link.role.empty()) return true;
    const std::string lc = to_lower(link.confidence);
    if (lc == "inferred" || lc == "open" || lc.empty()) return true;
  }
  return false;
}

bool is_character_undecided(const AtlasCharacter& ch) {
  const std::string c = to_lower(ch.confidence);
  if (c == "inferred" || c == "open" || c.empty()) return true;
  for (const auto& link : ch.links) {
    if (link.role.empty()) return true;
    const std::string lc = to_lower(link.confidence);
    if (lc == "inferred" || lc == "open" || lc.empty()) return true;
  }
  return false;
}

std::string display_role(std::string_view role) {
  const std::string cleaned = trim(role);
  return cleaned.empty() ? "?" : cleaned;
}

std::string display_confidence(std::string_view confidence) {
  const std::string c = to_lower(trim(confidence));
  if (c == "overseer") return "Overseer";
  if (c == "doc") return "Doc";
  if (c == "inferred") return "Inferred";
  if (c == "open") return "Open (?)";
  return "?";
}

std::string display_coord_confidence(std::string_view coord_confidence) {
  const std::string c = to_lower(trim(coord_confidence));
  if (c == "overseer_reviewed") return "Reviewed";
  if (c == "drafted") return "Drafted";
  return "?";
}

std::string format_source_summary(const SourceRef& ref) {
  if (ref.empty()) return "?";
  std::string out;
  if (!ref.file.empty()) {
    out = ref.file;
    if (ref.line > 0) out += ":" + std::to_string(ref.line);
    if (!ref.anchor.empty()) out += " " + ref.anchor;
    if (!ref.quote.empty()) out += " — \"" + ref.quote + "\"";
    return out;
  }
  if (!ref.raw_text.empty()) return ref.raw_text;
  if (!ref.anchor.empty()) return ref.anchor;
  if (!ref.quote.empty()) return "\"" + ref.quote + "\"";
  return "?";
}

bool is_mechanics_text(std::string_view text) {
  const std::string lower = to_lower(text);
  static constexpr const char* kTokens[] = {
      "[h]", "pair-gate", "pair gate", "card cost", "deck", "hp ", "damage", "debuff",
      "shield", "mana", "energy", "stage-1", "stage-2", "stage-3", "stage 1", "stage 2",
      "stage 3", "boss 1", "boss 2", "boss 3", "boss 4", "gdd",
  };
  for (const char* tok : kTokens) {
    if (lower.find(tok) != std::string::npos) return true;
  }
  return false;
}

bool is_causeway_member_id(std::string_view region_id) {
  const std::string id = to_lower(region_id);
  return id == "iron_conservatory" || id == "quicksilver_gallery" || id == "annex";
}

std::vector<const AtlasRegion*> causeway_cluster_members(const AtlasIndex& idx) {
  static constexpr const char* kCanonicalOrder[] = {
      "iron_conservatory",
      "quicksilver_gallery",
      "annex",
  };
  std::vector<const AtlasRegion*> out;
  std::set<std::string> seen;
  for (const char* id : kCanonicalOrder) {
    if (const auto* r = find_region(idx, id)) {
      out.push_back(r);
      seen.insert(r->id);
    }
  }
  // Include any additional regions clustered closely on the Causeway island.
  for (const auto& r : idx.regions) {
    if (seen.count(r.id) || !r.has_uv) continue;
    const double du = r.world_u - 0.608;
    const double dv = r.world_v - 0.254;
    if (std::hypot(du, dv) <= 0.045) {
      out.push_back(&r);
      seen.insert(r.id);
    }
  }
  return out;
}

std::vector<CharacterRegionLink> regions_for_character(const AtlasIndex& idx,
                                                       std::string_view character_id) {
  std::vector<CharacterRegionLink> out;
  const std::string cid = to_lower(character_id);
  if (cid.empty()) return out;

  std::set<std::string> seen;
  if (const auto* ch = find_character(idx, cid)) {
    for (const auto& l : ch->links) {
      const std::string key = to_lower(l.region_id) + "|" + to_lower(l.role);
      if (seen.insert(key).second) out.push_back(l);
    }
  }
  for (const auto& r : idx.regions) {
    for (const auto& cl : r.characters) {
      if (to_lower(cl.character_id) != cid) continue;
      const std::string key = to_lower(r.id) + "|" + to_lower(cl.role);
      if (seen.insert(key).second) {
        CharacterRegionLink back;
        back.region_id = r.id;
        back.role = cl.role;
        back.confidence = cl.confidence;
        back.source = cl.source;
        out.push_back(std::move(back));
      }
    }
  }
  return out;
}

std::vector<const AtlasGraphEdge*> edges_for_entity(const AtlasIndex& idx,
                                                    std::string_view entity_id) {
  std::vector<const AtlasGraphEdge*> out;
  const std::string eid = to_lower(entity_id);
  if (eid.empty()) return out;
  for (const auto& e : idx.graph_edges) {
    if (to_lower(e.from) == eid || to_lower(e.to) == eid) {
      out.push_back(&e);
    }
  }
  return out;
}

std::vector<const AtlasFaction*> factions_for_character(const AtlasIndex& idx,
                                                        std::string_view character_id) {
  std::vector<const AtlasFaction*> out;
  const std::string cid = to_lower(character_id);
  if (cid.empty()) return out;
  for (const auto& f : idx.factions) {
    for (const auto& m : f.members) {
      if (to_lower(m) == cid) {
        out.push_back(&f);
        break;
      }
    }
  }
  return out;
}

AtlasRoute parse_atlas_route(const rp::dashboard::NavigationRequest& req) {
  AtlasRoute route;
  if (auto it = req.params.find("view"); it != req.params.end()) {
    if (to_lower(it->second) == "graph") route.view = AtlasViewMode::Graph;
  }
  if (auto it = req.params.find("pin"); it != req.params.end()) {
    route.pin_id = trim(it->second);
  }
  if (auto it = req.params.find("who"); it != req.params.end()) {
    route.who_id = trim(it->second);
  }
  return route;
}

std::string format_atlas_pin_uri(std::string_view pin_id, AtlasViewMode view) {
  rp::dashboard::NavigationRequest req;
  req.screen_id = "atlas";
  if (!pin_id.empty()) req.params["pin"] = std::string(pin_id);
  if (view == AtlasViewMode::Graph) req.params["view"] = "graph";
  return rp::dashboard::format_navigation_uri(req);
}

std::string format_atlas_character_uri(std::string_view who_id, AtlasViewMode view) {
  rp::dashboard::NavigationRequest req;
  req.screen_id = "atlas";
  if (!who_id.empty()) req.params["who"] = std::string(who_id);
  if (view == AtlasViewMode::Graph) req.params["view"] = "graph";
  return rp::dashboard::format_navigation_uri(req);
}

ResolvedSourcePath resolve_source_path(const std::filesystem::path& repo_root,
                                       std::string_view relative_file) {
  ResolvedSourcePath res;
  const std::string cleaned = trim(relative_file);
  if (cleaned.empty()) {
    res.reason = "No cited source file on this entry.";
    return res;
  }
  if (cleaned[0] == '/' || cleaned[0] == '\\' || cleaned[0] == '~') {
    res.reason = "Source path is outside the repo (box-only/absolute path): " + cleaned;
    return res;
  }
  const std::filesystem::path rel(cleaned);
  for (const auto& part : rel) {
    if (part == "..") {
      res.reason = "Refused parent-directory traversal in source path.";
      return res;
    }
  }
  if (repo_root.empty()) {
    res.reason = "Repository root is not configured.";
    return res;
  }

  std::error_code ec;
  const std::filesystem::path canonical_root = std::filesystem::weakly_canonical(repo_root, ec);
  const std::filesystem::path candidate =
      std::filesystem::weakly_canonical(canonical_root / rel, ec);
  if (ec) {
    res.reason = "Failed to resolve source path inside repository.";
    return res;
  }
  const std::string root_str = canonical_root.string();
  const std::string cand_str = candidate.string();
  if (cand_str != root_str &&
      (cand_str.size() <= root_str.size() || cand_str.compare(0, root_str.size(), root_str) != 0 ||
       cand_str[root_str.size()] != std::filesystem::path::preferred_separator)) {
    res.reason = "Source path resolves outside repository root.";
    return res;
  }

  res.ok = true;
  res.absolute_path = candidate;
  res.exists = std::filesystem::is_regular_file(candidate, ec);
  if (!res.exists) {
    res.reason = "Cited file not found in checkout: " + cleaned;
  }
  return res;
}

int locate_source_line(const std::filesystem::path& file_path, const SourceRef& ref) {
  if (ref.line > 0) return ref.line;
  std::ifstream in(file_path);
  if (!in.is_open()) return 1;

  std::string target_anchor = ref.anchor;
  if (!target_anchor.empty() && target_anchor[0] == '#') target_anchor.erase(0, 1);
  target_anchor = to_lower(target_anchor);

  const std::string quote_lower = to_lower(trim(ref.quote));

  int anchor_line = 0;
  int quote_line = 0;
  std::string line;
  int lineno = 0;
  while (std::getline(in, line)) {
    ++lineno;
    if (quote_line == 0 && !quote_lower.empty()) {
      if (to_lower(line).find(quote_lower) != std::string::npos) {
        quote_line = lineno;
      }
    }
    if (anchor_line == 0 && !target_anchor.empty() && !line.empty() && line[0] == '#') {
      size_t p = 0;
      while (p < line.size() && (line[p] == '#' || line[p] == ' ')) ++p;
      if (slugify_heading(line.substr(p)) == target_anchor) {
        anchor_line = lineno;
      }
    }
    if (quote_line > 0 && (target_anchor.empty() || anchor_line > 0)) break;
  }
  if (quote_line > 0) return quote_line;
  if (anchor_line > 0) return anchor_line;
  return 1;
}

std::string format_lore_fetch_error(int http_status, std::string_view transport_error,
                                    std::string_view raw_body) {
  if (http_status == 0) {
    const std::string err = trim(transport_error);
    return "Control server unreachable while loading /lore/index" +
           (err.empty() ? "." : (": " + err));
  }
  // Extract JSON {"error": "..."} if present without crashing on non-JSON bodies.
  JsonValue body;
  std::string parse_err;
  if (!raw_body.empty() && JsonParser(raw_body).parse(body, &parse_err) && body.is_object()) {
    if (const auto* err = body.get("error"); err && err->is_string() && !err->as_string().empty()) {
      return "Lore index error (HTTP " + std::to_string(http_status) + "): " + err->as_string();
    }
    if (const auto* detail = body.get("detail");
        detail && detail->is_string() && !detail->as_string().empty()) {
      return "Lore index error (HTTP " + std::to_string(http_status) +
             "): " + detail->as_string();
    }
  }
  return "Failed to load /lore/index (HTTP " + std::to_string(http_status) + ").";
}

std::string sha256_hex_bytes(const void* data, size_t len) {
  return compute_sha256_hex(static_cast<const uint8_t*>(data), len);
}

bool verify_file_sha256(const std::filesystem::path& file_path, std::string_view expected_hex,
                        std::string* actual_hex_out) {
  std::ifstream in(file_path, std::ios::binary);
  if (!in.is_open()) return false;
  std::vector<uint8_t> buf((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
  const std::string actual = compute_sha256_hex(buf.data(), buf.size());
  if (actual_hex_out) *actual_hex_out = actual;
  if (expected_hex.empty()) return true;
  return to_lower(actual) == to_lower(expected_hex);
}

}  // namespace rp::dashboard::atlas_shell
