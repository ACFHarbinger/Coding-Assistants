#include "atlas_model.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <locale>
#include <sstream>
#include <variant>

namespace rp::dashboard::atlas {

namespace {

// ---------------------------------------------------------------------------
// Pure C++17 FIPS-180-4 SHA-256
// ---------------------------------------------------------------------------

constexpr std::array<std::uint32_t, 64> kSha256K = {
    0x428a2f98U, 0x71374491U, 0xb5c0fbcfU, 0xe9b5dba5U, 0x3956c25bU, 0x59f111f1U, 0x923f82a4U,
    0xab1c5ed5U, 0xd807aa98U, 0x12835b01U, 0x243185beU, 0x550c7dc3U, 0x72be5d74U, 0x80deb1feU,
    0x9bdc06a7U, 0xc19bf174U, 0xe49b69c1U, 0xefbe4786U, 0x0fc19dc6U, 0x240ca1ccU, 0x2de92c6fU,
    0x4a7484aaU, 0x5cb0a9dcU, 0x76f988daU, 0x983e5152U, 0xa831c66dU, 0xb00327c8U, 0xbf597fc7U,
    0xc6e00bf3U, 0xd5a79147U, 0x06ca6351U, 0x14292967U, 0x27b70a85U, 0x2e1b2138U, 0x4d2c6dfcU,
    0x53380d13U, 0x650a7354U, 0x766a0abbU, 0x81c2c92eU, 0x92722c85U, 0xa2bfe8a1U, 0xa81a664bU,
    0xc24b8b70U, 0xc76c51a3U, 0xd192e819U, 0xd6990624U, 0xf40e3585U, 0x106aa070U, 0x19a4c116U,
    0x1e376c08U, 0x2748774cU, 0x34b0bcb5U, 0x391c0cb3U, 0x4ed8aa4aU, 0x5b9cca4fU, 0x682e6ff3U,
    0x748f82eeU, 0x78a5636fU, 0x84c87814U, 0x8cc70208U, 0x90befffaU, 0xa4506cebU, 0xbef9a3f7U,
    0xc67178f2U};

inline std::uint32_t rotr(std::uint32_t x, std::uint32_t n) {
  return (x >> n) | (x << (32U - n));
}

class Sha256Hasher {
 public:
  Sha256Hasher() { reset(); }

  void reset() {
    h_ = {0x6a09e667U, 0xbb67ae85U, 0x3c6ef372U, 0xa54ff53aU,
          0x510e527fU, 0x9b05688cU, 0x1f83d9abU, 0x5be0cd19U};
    buf_len_ = 0;
    total_bits_ = 0;
  }

  void update(const std::uint8_t* data, std::size_t len) {
    for (std::size_t i = 0; i < len; ++i) {
      buf_[buf_len_++] = data[i];
      if (buf_len_ == 64) {
        compress(buf_.data());
        total_bits_ += 512;
        buf_len_ = 0;
      }
    }
  }

  std::string finish_hex() {
    total_bits_ += static_cast<std::uint64_t>(buf_len_) * 8U;
    buf_[buf_len_++] = 0x80U;
    if (buf_len_ > 56) {
      while (buf_len_ < 64) buf_[buf_len_++] = 0x00U;
      compress(buf_.data());
      buf_len_ = 0;
    }
    while (buf_len_ < 56) buf_[buf_len_++] = 0x00U;
    for (int i = 7; i >= 0; --i) {
      buf_[buf_len_++] = static_cast<std::uint8_t>((total_bits_ >> (i * 8)) & 0xffU);
    }
    compress(buf_.data());

    static constexpr char kHex[] = "0123456789abcdef";
    std::string hex;
    hex.reserve(64);
    for (std::uint32_t word : h_) {
      for (int shift = 28; shift >= 0; shift -= 4) {
        hex.push_back(kHex[(word >> shift) & 0x0fU]);
      }
    }
    return hex;
  }

 private:
  void compress(const std::uint8_t* block) {
    std::array<std::uint32_t, 64> w{};
    for (std::size_t i = 0; i < 16; ++i) {
      w[i] = (static_cast<std::uint32_t>(block[i * 4]) << 24) |
             (static_cast<std::uint32_t>(block[i * 4 + 1]) << 16) |
             (static_cast<std::uint32_t>(block[i * 4 + 2]) << 8) |
             static_cast<std::uint32_t>(block[i * 4 + 3]);
    }
    for (std::size_t i = 16; i < 64; ++i) {
      const std::uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
      const std::uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
      w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }

    std::uint32_t a = h_[0], b = h_[1], c = h_[2], d = h_[3];
    std::uint32_t e = h_[4], f = h_[5], g = h_[6], h = h_[7];

    for (std::size_t i = 0; i < 64; ++i) {
      const std::uint32_t s1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const std::uint32_t ch = (e & f) ^ ((~e) & g);
      const std::uint32_t temp1 = h + s1 + ch + kSha256K[i] + w[i];
      const std::uint32_t s0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const std::uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
      const std::uint32_t temp2 = s0 + maj;

      h = g;
      g = f;
      f = e;
      e = d + temp1;
      d = c;
      c = b;
      b = a;
      a = temp1 + temp2;
    }

    h_[0] += a;
    h_[1] += b;
    h_[2] += c;
    h_[3] += d;
    h_[4] += e;
    h_[5] += f;
    h_[6] += g;
    h_[7] += h;
  }

  std::array<std::uint32_t, 8> h_{};
  std::array<std::uint8_t, 64> buf_{};
  std::size_t buf_len_ = 0;
  std::uint64_t total_bits_ = 0;
};

std::string to_lower_ascii(std::string_view s) {
  std::string out;
  out.reserve(s.size());
  for (unsigned char c : s) {
    out.push_back(static_cast<char>(std::tolower(c)));
  }
  return out;
}

bool is_valid_sha256_hex(std::string_view s) {
  if (s.size() != 64) return false;
  for (unsigned char c : s) {
    if (!std::isxdigit(c)) return false;
  }
  return true;
}

std::string short_hash(const std::string& h) {
  return h.size() > 12 ? h.substr(0, 12) + "..." : h;
}

// ---------------------------------------------------------------------------
// Minimal self-contained RFC 8259 JSON parser (stdlib-only, C-locale floats)
// ---------------------------------------------------------------------------

struct JsonVal;
using JsonArray = std::vector<JsonVal>;
using JsonObject = std::map<std::string, JsonVal>;

struct JsonVal {
  std::variant<std::nullptr_t, bool, double, std::string, JsonArray, JsonObject> v = nullptr;

  bool is_null() const { return std::holds_alternative<std::nullptr_t>(v); }
  bool is_bool() const { return std::holds_alternative<bool>(v); }
  bool is_number() const { return std::holds_alternative<double>(v); }
  bool is_string() const { return std::holds_alternative<std::string>(v); }
  bool is_array() const { return std::holds_alternative<JsonArray>(v); }
  bool is_object() const { return std::holds_alternative<JsonObject>(v); }

  const JsonObject* as_object() const { return std::get_if<JsonObject>(&v); }
  const JsonArray* as_array() const { return std::get_if<JsonArray>(&v); }

  const JsonVal* get(const std::string& key) const {
    if (const auto* o = as_object()) {
      auto it = o->find(key);
      if (it != o->end()) return &it->second;
    }
    return nullptr;
  }

  std::string str_or(const std::string& key, const std::string& fallback = "") const {
    if (const JsonVal* child = get(key)) {
      if (const auto* s = std::get_if<std::string>(&child->v)) return *s;
    }
    return fallback;
  }

  int int_or(const std::string& key, int fallback = 0) const {
    if (const JsonVal* child = get(key)) {
      if (const auto* d = std::get_if<double>(&child->v)) return static_cast<int>(std::llround(*d));
    }
    return fallback;
  }

  double dbl_or(const std::string& key, double fallback = 0.0) const {
    if (const JsonVal* child = get(key)) {
      if (const auto* d = std::get_if<double>(&child->v)) return *d;
    }
    return fallback;
  }
};

class JsonParser {
 public:
  explicit JsonParser(std::string_view src) : s_(src) {}

  bool parse(JsonVal& out, std::string* err) {
    skip_ws();
    if (!parse_value(out, err)) return false;
    skip_ws();
    if (pos_ != s_.size()) {
      if (err) *err = "trailing characters after JSON root";
      return false;
    }
    return true;
  }

 private:
  void skip_ws() {
    while (pos_ < s_.size()) {
      char c = s_[pos_];
      if (c == ' ' || c == '\t' || c == '\r' || c == '\n') {
        ++pos_;
      } else {
        break;
      }
    }
  }

  bool consume(char expected) {
    skip_ws();
    if (pos_ < s_.size() && s_[pos_] == expected) {
      ++pos_;
      return true;
    }
    return false;
  }

  bool parse_value(JsonVal& out, std::string* err) {
    skip_ws();
    if (pos_ >= s_.size()) {
      if (err) *err = "unexpected end of JSON";
      return false;
    }
    const char c = s_[pos_];
    if (c == '{') return parse_object(out, err);
    if (c == '[') return parse_array(out, err);
    if (c == '"') {
      std::string str;
      if (!parse_string(str, err)) return false;
      out.v = std::move(str);
      return true;
    }
    if (c == 't' && s_.substr(pos_, 4) == "true") {
      pos_ += 4;
      out.v = true;
      return true;
    }
    if (c == 'f' && s_.substr(pos_, 5) == "false") {
      pos_ += 5;
      out.v = false;
      return true;
    }
    if (c == 'n' && s_.substr(pos_, 4) == "null") {
      pos_ += 4;
      out.v = nullptr;
      return true;
    }
    if (c == '-' || (c >= '0' && c <= '9')) {
      return parse_number(out, err);
    }
    if (err) *err = std::string("unexpected token at offset ") + std::to_string(pos_);
    return false;
  }

  bool parse_object(JsonVal& out, std::string* err) {
    ++pos_;  // '{'
    JsonObject obj;
    skip_ws();
    if (consume('}')) {
      out.v = std::move(obj);
      return true;
    }
    while (true) {
      skip_ws();
      if (pos_ >= s_.size() || s_[pos_] != '"') {
        if (err) *err = "expected object key string";
        return false;
      }
      std::string key;
      if (!parse_string(key, err)) return false;
      if (!consume(':')) {
        if (err) *err = "expected ':' after object key";
        return false;
      }
      JsonVal val;
      if (!parse_value(val, err)) return false;
      obj.emplace(std::move(key), std::move(val));
      if (consume('}')) break;
      if (!consume(',')) {
        if (err) *err = "expected ',' or '}' in object";
        return false;
      }
    }
    out.v = std::move(obj);
    return true;
  }

  bool parse_array(JsonVal& out, std::string* err) {
    ++pos_;  // '['
    JsonArray arr;
    skip_ws();
    if (consume(']')) {
      out.v = std::move(arr);
      return true;
    }
    while (true) {
      JsonVal val;
      if (!parse_value(val, err)) return false;
      arr.push_back(std::move(val));
      if (consume(']')) break;
      if (!consume(',')) {
        if (err) *err = "expected ',' or ']' in array";
        return false;
      }
    }
    out.v = std::move(arr);
    return true;
  }

  static void append_utf8(std::string& dst, std::uint32_t cp) {
    if (cp <= 0x7fU) {
      dst.push_back(static_cast<char>(cp));
    } else if (cp <= 0x7ffU) {
      dst.push_back(static_cast<char>(0xc0U | (cp >> 6)));
      dst.push_back(static_cast<char>(0x80U | (cp & 0x3fU)));
    } else if (cp <= 0xffffU) {
      dst.push_back(static_cast<char>(0xe0U | (cp >> 12)));
      dst.push_back(static_cast<char>(0x80U | ((cp >> 6) & 0x3fU)));
      dst.push_back(static_cast<char>(0x80U | (cp & 0x3fU)));
    } else if (cp <= 0x10ffffU) {
      dst.push_back(static_cast<char>(0xf0U | (cp >> 18)));
      dst.push_back(static_cast<char>(0x80U | ((cp >> 12) & 0x3fU)));
      dst.push_back(static_cast<char>(0x80U | ((cp >> 6) & 0x3fU)));
      dst.push_back(static_cast<char>(0x80U | (cp & 0x3fU)));
    }
  }

  bool parse_hex4(std::uint32_t& out) {
    if (pos_ + 4 > s_.size()) return false;
    out = 0;
    for (int i = 0; i < 4; ++i) {
      char c = s_[pos_++];
      out <<= 4;
      if (c >= '0' && c <= '9') out |= static_cast<std::uint32_t>(c - '0');
      else if (c >= 'a' && c <= 'f') out |= static_cast<std::uint32_t>(c - 'a' + 10);
      else if (c >= 'A' && c <= 'F') out |= static_cast<std::uint32_t>(c - 'A' + 10);
      else return false;
    }
    return true;
  }

  bool parse_string(std::string& out, std::string* err) {
    ++pos_;  // '"'
    out.clear();
    while (pos_ < s_.size()) {
      char c = s_[pos_++];
      if (c == '"') return true;
      if (c == '\\') {
        if (pos_ >= s_.size()) {
          if (err) *err = "unterminated escape in string";
          return false;
        }
        char esc = s_[pos_++];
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
            std::uint32_t cp = 0;
            if (!parse_hex4(cp)) {
              if (err) *err = "invalid \\uXXXX escape";
              return false;
            }
            if (cp >= 0xd800U && cp <= 0xdbffU && pos_ + 2 <= s_.size() &&
                s_[pos_] == '\\' && s_[pos_ + 1] == 'u') {
              pos_ += 2;
              std::uint32_t low = 0;
              if (!parse_hex4(low) || low < 0xdc00U || low > 0xdfffU) {
                if (err) *err = "invalid UTF-16 surrogate pair";
                return false;
              }
              cp = 0x10000U + (((cp - 0xd800U) << 10) | (low - 0xdc00U));
            }
            append_utf8(out, cp);
            break;
          }
          default:
            if (err) *err = "unknown escape sequence";
            return false;
        }
      } else {
        out.push_back(c);
      }
    }
    if (err) *err = "unterminated string";
    return false;
  }

  bool parse_number(JsonVal& out, std::string* err) {
    const std::size_t start = pos_;
    if (s_[pos_] == '-') ++pos_;
    while (pos_ < s_.size() && std::isdigit(static_cast<unsigned char>(s_[pos_]))) ++pos_;
    if (pos_ < s_.size() && s_[pos_] == '.') {
      ++pos_;
      while (pos_ < s_.size() && std::isdigit(static_cast<unsigned char>(s_[pos_]))) ++pos_;
    }
    if (pos_ < s_.size() && (s_[pos_] == 'e' || s_[pos_] == 'E')) {
      ++pos_;
      if (pos_ < s_.size() && (s_[pos_] == '+' || s_[pos_] == '-')) ++pos_;
      while (pos_ < s_.size() && std::isdigit(static_cast<unsigned char>(s_[pos_]))) ++pos_;
    }
    std::string token(s_.substr(start, pos_ - start));
    std::istringstream iss(token);
    iss.imbue(std::locale::classic());
    double val = 0.0;
    iss >> val;
    if (iss.fail() || !iss.eof()) {
      if (err) *err = "invalid JSON number: " + token;
      return false;
    }
    out.v = val;
    return true;
  }

  std::string_view s_;
  std::size_t pos_ = 0;
};

bool parse_uv_pair(const JsonVal* arr_val, double& u_out, double& v_out) {
  if (!arr_val || !arr_val->is_array()) return false;
  const auto* arr = arr_val->as_array();
  if (arr->size() < 2 || !(*arr)[0].is_number() || !(*arr)[1].is_number()) return false;
  u_out = std::get<double>((*arr)[0].v);
  v_out = std::get<double>((*arr)[1].v);
  return std::isfinite(u_out) && std::isfinite(v_out);
}

bool parse_size_pair(const JsonVal* arr_val, int& w_out, int& h_out) {
  if (!arr_val || !arr_val->is_array()) return false;
  const auto* arr = arr_val->as_array();
  if (arr->size() < 2 || !(*arr)[0].is_number() || !(*arr)[1].is_number()) return false;
  w_out = static_cast<int>(std::llround(std::get<double>((*arr)[0].v)));
  h_out = static_cast<int>(std::llround(std::get<double>((*arr)[1].v)));
  return w_out > 0 && h_out > 0;
}

MapPin parse_region_entry(const JsonVal& r, int default_priority) {
  MapPin p;
  p.id = r.str_or("id");
  p.region_id = p.id;
  p.title = r.str_or("title", p.id);
  p.description = r.str_or("description");
  p.source = r.str_or("source");
  parse_uv_pair(r.get("world_uv"), p.u, p.v);
  p.placement_confidence = parse_placement_confidence(r.str_or("placement_confidence", "open"));
  p.coord_confidence = parse_coord_confidence(r.str_or("coord_confidence", "unknown"));
  p.zoom_band = parse_zoom_band(r.str_or("zoom_band", "world"));
  p.priority = r.int_or("priority", default_priority);

  if (const JsonVal* aliases = r.get("aliases"); aliases && aliases->is_array()) {
    for (const JsonVal& a : *aliases->as_array()) {
      if (a.is_string()) p.aliases.push_back(std::get<std::string>(a.v));
    }
  }
  if (const JsonVal* chars = r.get("characters"); chars && chars->is_array()) {
    for (const JsonVal& c : *chars->as_array()) {
      if (c.is_object()) {
        CharacterLink link;
        link.id = c.str_or("id");
        link.role = c.str_or("role", "");  // null -> ""
        link.source = c.str_or("source");
        link.confidence = c.str_or("confidence", link.role.empty() ? "untyped" : "doc");
        if (!link.id.empty()) p.characters.push_back(std::move(link));
      } else if (c.is_string()) {
        CharacterLink link;
        link.id = std::get<std::string>(c.v);
        link.confidence = "untyped";
        if (!link.id.empty()) p.characters.push_back(std::move(link));
      }
    }
  }
  return p;
}

PlacementConfidence merge_placement_confidence(PlacementConfidence a, PlacementConfidence b) {
  if (a == PlacementConfidence::Open || b == PlacementConfidence::Open) {
    return PlacementConfidence::Open;
  }
  if (a == PlacementConfidence::Inferred || b == PlacementConfidence::Inferred) {
    return PlacementConfidence::Inferred;
  }
  return PlacementConfidence::Overseer;
}

CoordConfidence merge_coord_confidence(CoordConfidence a, CoordConfidence b) {
  if (a == CoordConfidence::Unknown || b == CoordConfidence::Unknown) {
    return CoordConfidence::Unknown;
  }
  if (a == CoordConfidence::Drafted || b == CoordConfidence::Drafted) {
    return CoordConfidence::Drafted;
  }
  return CoordConfidence::OverseerReviewed;
}

bool is_causeway_cluster(const std::vector<std::string>& ids) {
  if (ids.size() < 2) return false;
  int matches = 0;
  for (const auto& id : ids) {
    if (id == "iron_conservatory" || id == "quicksilver_gallery" || id == "annex") {
      ++matches;
    }
  }
  return matches == static_cast<int>(ids.size());
}

}  // namespace

// ---------------------------------------------------------------------------
// 1. Plate integrity guard
// ---------------------------------------------------------------------------

std::string sha256_bytes(const std::uint8_t* data, std::size_t size) {
  Sha256Hasher h;
  if (data && size > 0) h.update(data, size);
  return h.finish_hex();
}

std::string sha256_string(std::string_view text) {
  return sha256_bytes(reinterpret_cast<const std::uint8_t*>(text.data()), text.size());
}

bool sha256_file(const std::string& file_path, std::string& out_hex, std::string* error_out) {
  std::ifstream in(file_path, std::ios::binary);
  if (!in.is_open()) {
    if (error_out) *error_out = "unable to open plate file: " + file_path;
    return false;
  }
  Sha256Hasher h;
  std::array<char, 65536> buf{};
  while (in.good()) {
    in.read(buf.data(), static_cast<std::streamsize>(buf.size()));
    const std::streamsize n = in.gcount();
    if (n > 0) {
      h.update(reinterpret_cast<const std::uint8_t*>(buf.data()), static_cast<std::size_t>(n));
    }
  }
  if (!in.eof() && in.fail()) {
    if (error_out) *error_out = "read error while hashing plate file: " + file_path;
    return false;
  }
  out_hex = h.finish_hex();
  return true;
}

bool read_png_dimensions(const std::string& file_path, int& out_width, int& out_height,
                         std::string* error_out) {
  std::ifstream in(file_path, std::ios::binary);
  if (!in.is_open()) {
    if (error_out) *error_out = "unable to open PNG file: " + file_path;
    return false;
  }
  std::array<std::uint8_t, 24> hdr{};
  in.read(reinterpret_cast<char*>(hdr.data()), static_cast<std::streamsize>(hdr.size()));
  if (in.gcount() != 24) {
    if (error_out) *error_out = "file too short to be a valid PNG: " + file_path;
    return false;
  }
  static constexpr std::array<std::uint8_t, 8> kPngSig = {0x89, 0x50, 0x4e, 0x47,
                                                          0x0d, 0x0a, 0x1a, 0x0a};
  if (!std::equal(kPngSig.begin(), kPngSig.end(), hdr.begin())) {
    if (error_out) *error_out = "invalid PNG signature: " + file_path;
    return false;
  }
  if (hdr[12] != 'I' || hdr[13] != 'H' || hdr[14] != 'D' || hdr[15] != 'R') {
    if (error_out) *error_out = "PNG missing IHDR header chunk: " + file_path;
    return false;
  }
  const auto read_be32 = [&](std::size_t off) -> std::uint32_t {
    return (static_cast<std::uint32_t>(hdr[off]) << 24) |
           (static_cast<std::uint32_t>(hdr[off + 1]) << 16) |
           (static_cast<std::uint32_t>(hdr[off + 2]) << 8) |
           static_cast<std::uint32_t>(hdr[off + 3]);
  };
  const std::uint32_t w = read_be32(16);
  const std::uint32_t h = read_be32(20);
  if (w == 0 || h == 0 || w > 65536 || h > 65536) {
    if (error_out) *error_out = "invalid PNG dimensions in IHDR";
    return false;
  }
  out_width = static_cast<int>(w);
  out_height = static_cast<int>(h);
  return true;
}

PlateValidation validate_plate_metadata(const PlateSpec& expected,
                                        const std::string& actual_sha256,
                                        int actual_width, int actual_height) {
  PlateValidation res;
  res.expected_sha256 = to_lower_ascii(expected.sha256);
  res.actual_sha256 = to_lower_ascii(actual_sha256);
  res.expected_width = expected.width;
  res.expected_height = expected.height;
  res.actual_width = actual_width;
  res.actual_height = actual_height;

  if (!is_valid_sha256_hex(res.expected_sha256)) {
    res.ok = false;
    res.reason = "Missing or invalid expected plate_sha256 in map metadata; refusing to draw pins.";
    return res;
  }
  if (res.expected_width <= 0 || res.expected_height <= 0) {
    res.ok = false;
    res.reason = "Missing or invalid expected plate_size in map metadata; refusing to draw pins.";
    return res;
  }
  if (res.actual_width <= 0 || res.actual_height <= 0) {
    res.ok = false;
    res.reason = "Plate image has invalid dimensions (" + std::to_string(actual_width) + "x" +
                 std::to_string(actual_height) + "); refusing to draw pins.";
    return res;
  }
  if (res.actual_width != res.expected_width || res.actual_height != res.expected_height) {
    res.ok = false;
    res.reason = "Plate size mismatch: expected " + std::to_string(res.expected_width) + "x" +
                 std::to_string(res.expected_height) + ", got " +
                 std::to_string(res.actual_width) + "x" + std::to_string(res.actual_height) +
                 "; refusing to draw pins.";
    return res;
  }
  if (!is_valid_sha256_hex(res.actual_sha256) || res.actual_sha256 != res.expected_sha256) {
    res.ok = false;
    res.reason = "Plate SHA-256 mismatch: expected " + short_hash(res.expected_sha256) +
                 ", got " + short_hash(res.actual_sha256) + "; refusing to draw pins.";
    return res;
  }
  res.ok = true;
  return res;
}

PlateValidation validate_plate_file(const PlateSpec& expected, const std::string& file_path) {
  PlateValidation res;
  res.expected_sha256 = to_lower_ascii(expected.sha256);
  res.expected_width = expected.width;
  res.expected_height = expected.height;

  int w = 0, h = 0;
  std::string err;
  if (!read_png_dimensions(file_path, w, h, &err)) {
    res.ok = false;
    res.reason = err + "; refusing to draw pins.";
    return res;
  }
  std::string actual_hash;
  if (!sha256_file(file_path, actual_hash, &err)) {
    res.ok = false;
    res.reason = err + "; refusing to draw pins.";
    return res;
  }
  return validate_plate_metadata(expected, actual_hash, w, h);
}

// ---------------------------------------------------------------------------
// 2. Confidence & JSON model
// ---------------------------------------------------------------------------

PlacementConfidence parse_placement_confidence(std::string_view raw) {
  const std::string low = to_lower_ascii(raw);
  if (low == "overseer") return PlacementConfidence::Overseer;
  if (low == "inferred") return PlacementConfidence::Inferred;
  return PlacementConfidence::Open;
}

CoordConfidence parse_coord_confidence(std::string_view raw) {
  const std::string low = to_lower_ascii(raw);
  if (low == "overseer_reviewed" || low == "overseer") return CoordConfidence::OverseerReviewed;
  if (low == "drafted" || low == "draft") return CoordConfidence::Drafted;
  return CoordConfidence::Unknown;
}

ZoomBand parse_zoom_band(std::string_view raw) {
  const std::string low = to_lower_ascii(raw);
  if (low == "regional") return ZoomBand::Regional;
  if (low == "local") return ZoomBand::Local;
  return ZoomBand::World;
}

std::string placement_confidence_label(PlacementConfidence c) {
  switch (c) {
    case PlacementConfidence::Overseer: return "overseer";
    case PlacementConfidence::Inferred: return "inferred";
    case PlacementConfidence::Open: return "open (?)";
  }
  return "open (?)";
}

std::string coord_confidence_label(CoordConfidence c) {
  switch (c) {
    case CoordConfidence::OverseerReviewed: return "reviewed";
    case CoordConfidence::Drafted: return "drafted";
    case CoordConfidence::Unknown: return "unknown (?)";
  }
  return "unknown (?)";
}

std::string zoom_band_id(ZoomBand b) {
  switch (b) {
    case ZoomBand::World: return "world";
    case ZoomBand::Regional: return "regional";
    case ZoomBand::Local: return "local";
  }
  return "world";
}

bool MapPin::has_untyped_character_link() const {
  for (const auto& c : characters) {
    if (c.role.empty() || to_lower_ascii(c.confidence) == "untyped") return true;
  }
  return false;
}

bool MapPin::is_undecided() const {
  if (placement_confidence != PlacementConfidence::Overseer) return true;
  if (coord_confidence != CoordConfidence::OverseerReviewed) return true;
  for (const auto& c : characters) {
    const std::string conf = to_lower_ascii(c.confidence);
    if (c.role.empty() || conf == "untyped" || conf == "inferred" || conf == "open") {
      return true;
    }
  }
  return false;
}

bool MapPin::matches_query(std::string_view query_lower) const {
  if (query_lower.empty()) return true;
  auto contains = [&](const std::string& hay) {
    return to_lower_ascii(hay).find(query_lower) != std::string::npos;
  };
  if (contains(id) || contains(title) || contains(description) || contains(source)) return true;
  for (const auto& a : aliases) {
    if (contains(a)) return true;
  }
  for (const auto& c : characters) {
    if (contains(c.id) || contains(c.role)) return true;
  }
  return false;
}

const MapPin* AtlasMapModel::find_pin(std::string_view id) const {
  for (const auto& p : pins) {
    if (p.id == id || p.region_id == id) return &p;
  }
  return nullptr;
}

std::vector<std::string> AtlasMapModel::pin_ids_for_character(
    std::string_view character_id) const {
  const std::string target = to_lower_ascii(character_id);
  std::vector<std::string> res;
  for (const auto& p : pins) {
    for (const auto& c : p.characters) {
      if (to_lower_ascii(c.id) == target) {
        res.push_back(p.id);
        break;
      }
    }
  }
  return res;
}

bool parse_lore_index_json(const std::string& json_text, AtlasMapModel& out,
                           std::string* error_out) {
  JsonVal root;
  JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "lore index root is not a JSON object";
    return false;
  }
  const JsonVal* plate = root.get("plate");
  const JsonVal* regions = root.get("regions");
  if (!plate || !plate->is_object() || !regions || !regions->is_array()) {
    if (error_out) *error_out = "lore index missing required 'plate' object or 'regions' array";
    return false;
  }

  AtlasMapModel model;
  model.index_version = root.int_or("index_version", 0);
  model.plate.asset_id = plate->str_or("asset_id");
  model.plate.path = plate->str_or("path");
  model.plate.sha256 = to_lower_ascii(plate->str_or("sha256"));
  parse_size_pair(plate->get("size"), model.plate.width, model.plate.height);

  int idx = 0;
  for (const JsonVal& r : *regions->as_array()) {
    if (!r.is_object()) continue;
    MapPin p = parse_region_entry(r, 100 - idx);
    if (!p.id.empty()) {
      model.pins.push_back(std::move(p));
      ++idx;
    }
  }
  out = std::move(model);
  return true;
}

bool parse_world_map_json(const std::string& json_text, AtlasMapModel& out,
                          std::string* error_out) {
  JsonVal root;
  JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "world_map root is not a JSON object";
    return false;
  }
  const JsonVal* cont = root.get("continent");
  if (!cont || !cont->is_object()) {
    if (error_out) *error_out = "world_map missing 'continent' object";
    return false;
  }
  const JsonVal* regions = cont->get("regions");
  if (!regions || !regions->is_array()) {
    if (error_out) *error_out = "world_map missing 'continent.regions' array";
    return false;
  }

  AtlasMapModel model;
  model.index_version = root.int_or("schema_version", 1);
  model.plate.asset_id = cont->str_or("plate_asset_id");
  model.plate.path = cont->str_or("plate_path");
  model.plate.sha256 = to_lower_ascii(cont->str_or("plate_sha256"));
  parse_size_pair(cont->get("plate_size"), model.plate.width, model.plate.height);

  // Build optional pin metadata lookup (zoom_band, priority, title override).
  struct PinMeta {
    ZoomBand zoom_band = ZoomBand::World;
    int priority = 50;
    std::string title;
  };
  std::map<std::string, PinMeta> meta_by_region;
  if (const JsonVal* pins_arr = root.get("pins"); pins_arr && pins_arr->is_array()) {
    for (const JsonVal& pm : *pins_arr->as_array()) {
      if (!pm.is_object()) continue;
      const std::string rid = pm.str_or("region_id", pm.str_or("id"));
      if (rid.empty()) continue;
      PinMeta m;
      m.zoom_band = parse_zoom_band(pm.str_or("zoom_band", "world"));
      m.priority = pm.int_or("priority", 50);
      m.title = pm.str_or("title");
      meta_by_region[rid] = std::move(m);
    }
  }

  int idx = 0;
  for (const JsonVal& r : *regions->as_array()) {
    if (!r.is_object()) continue;
    MapPin p = parse_region_entry(r, 100 - idx);
    if (p.id.empty()) continue;
    if (auto it = meta_by_region.find(p.region_id); it != meta_by_region.end()) {
      p.zoom_band = it->second.zoom_band;
      p.priority = it->second.priority;
      if (!it->second.title.empty()) p.title = it->second.title;
    }
    model.pins.push_back(std::move(p));
    ++idx;
  }

  out = std::move(model);
  return true;
}

bool parse_atlas_json(const std::string& json_text, AtlasMapModel& out, std::string* error_out) {
  JsonVal root;
  JsonParser parser(json_text);
  if (!parser.parse(root, error_out)) return false;
  if (!root.is_object()) {
    if (error_out) *error_out = "atlas JSON root is not an object";
    return false;
  }
  if (root.get("plate") && root.get("regions")) {
    return parse_lore_index_json(json_text, out, error_out);
  }
  if (root.get("continent")) {
    return parse_world_map_json(json_text, out, error_out);
  }
  if (error_out) {
    *error_out = "unrecognized atlas JSON shape (expected /lore/index or world_map.json)";
  }
  return false;
}

// ---------------------------------------------------------------------------
// 3. View transform & coordinate math
// ---------------------------------------------------------------------------

bool Rect2D::intersects(const Rect2D& other) const {
  if (empty() || other.empty()) return false;
  return left() < other.right() && right() > other.left() &&
         top() < other.bottom() && bottom() > other.top();
}

bool Rect2D::contains(double px, double py) const {
  return px >= left() && px <= right() && py >= top() && py <= bottom();
}

Rect2D Rect2D::expanded(double pad) const {
  return Rect2D{x - pad, y - pad, w + 2.0 * pad, h + 2.0 * pad};
}

double clamp_zoom(double zoom) {
  if (!std::isfinite(zoom)) return 1.0;
  return std::clamp(zoom, kMinZoom, kMaxZoom);
}

MapView fit_view(double viewport_w, double viewport_h, int plate_w, int plate_h,
                 double margin_px) {
  MapView v;
  if (viewport_w <= 0.0 || viewport_h <= 0.0 || plate_w <= 0 || plate_h <= 0) {
    return v;
  }
  const double avail_w = std::max(1.0, viewport_w - 2.0 * margin_px);
  const double avail_h = std::max(1.0, viewport_h - 2.0 * margin_px);
  const double scale = std::min(avail_w / static_cast<double>(plate_w),
                                avail_h / static_cast<double>(plate_h));
  v.zoom = clamp_zoom(scale);
  v.pan_x = (viewport_w - static_cast<double>(plate_w) * v.zoom) * 0.5;
  v.pan_y = (viewport_h - static_cast<double>(plate_h) * v.zoom) * 0.5;
  return v;
}

MapView zoom_at(const MapView& view, double factor, double anchor_sx, double anchor_sy) {
  if (!std::isfinite(factor) || factor <= 0.0) return view;
  const double old_z = clamp_zoom(view.zoom);
  const double new_z = clamp_zoom(old_z * factor);
  const double ratio = new_z / old_z;
  MapView out;
  out.zoom = new_z;
  out.pan_x = anchor_sx - (anchor_sx - view.pan_x) * ratio;
  out.pan_y = anchor_sy - (anchor_sy - view.pan_y) * ratio;
  return out;
}

MapView pan_by(const MapView& view, double dx, double dy) {
  return MapView{view.zoom, view.pan_x + dx, view.pan_y + dy};
}

MapView focus_uv(double viewport_w, double viewport_h, int plate_w, int plate_h,
                 double u, double v, double target_zoom) {
  MapView out;
  out.zoom = clamp_zoom(target_zoom);
  const Point2D pt = uv_to_plate(u, v, plate_w, plate_h);
  out.pan_x = viewport_w * 0.5 - pt.x * out.zoom;
  out.pan_y = viewport_h * 0.5 - pt.y * out.zoom;
  return out;
}

Point2D uv_to_plate(double u, double v, int plate_w, int plate_h) {
  return Point2D{u * static_cast<double>(plate_w), v * static_cast<double>(plate_h)};
}

Point2D plate_to_uv(double px, double py, int plate_w, int plate_h) {
  if (plate_w <= 0 || plate_h <= 0) return Point2D{0.0, 0.0};
  return Point2D{px / static_cast<double>(plate_w), py / static_cast<double>(plate_h)};
}

Point2D uv_to_screen(const MapView& view, double u, double v, int plate_w, int plate_h) {
  const Point2D pt = uv_to_plate(u, v, plate_w, plate_h);
  return Point2D{view.pan_x + pt.x * view.zoom, view.pan_y + pt.y * view.zoom};
}

Point2D screen_to_uv(const MapView& view, double sx, double sy, int plate_w, int plate_h) {
  if (plate_w <= 0 || plate_h <= 0 || view.zoom <= 0.0) return Point2D{0.0, 0.0};
  const double px = (sx - view.pan_x) / view.zoom;
  const double py = (sy - view.pan_y) / view.zoom;
  return plate_to_uv(px, py, plate_w, plate_h);
}

// ---------------------------------------------------------------------------
// 4. Zoom-band filtering, clustering, priority AABB label declutter
// ---------------------------------------------------------------------------

bool zoom_band_visible(ZoomBand band, double zoom) {
  switch (band) {
    case ZoomBand::World: return true;
    case ZoomBand::Regional: return zoom >= 1.5;
    case ZoomBand::Local: return zoom >= 2.5;
  }
  return true;
}

std::vector<LaidOutItem> layout_pins(const std::vector<MapPin>& pins,
                                     const MapView& view,
                                     double viewport_w, double viewport_h,
                                     int plate_w, int plate_h,
                                     const LayoutOptions& opts) {
  struct ProjectedPin {
    const MapPin* pin = nullptr;
    double u = 0.0;
    double v = 0.0;
    double sx = 0.0;
    double sy = 0.0;
    bool dimmed = false;
  };

  const std::string query_lower = to_lower_ascii(opts.search_query);
  const bool has_highlight_set = !opts.highlighted_pin_ids.empty();

  std::vector<ProjectedPin> active;
  active.reserve(pins.size());
  for (const auto& p : pins) {
    if (!zoom_band_visible(p.zoom_band, view.zoom)) continue;
    if (opts.undecided_only && !p.is_undecided()) continue;

    double u = p.u;
    double v = p.v;
    if (auto it = opts.uv_overrides.find(p.id); it != opts.uv_overrides.end()) {
      u = it->second.x;
      v = it->second.y;
    }
    const Point2D sc = uv_to_screen(view, u, v, plate_w, plate_h);

    bool dimmed = false;
    if (!query_lower.empty() && !p.matches_query(query_lower)) dimmed = true;
    if (has_highlight_set && opts.highlighted_pin_ids.count(p.id) == 0) dimmed = true;

    active.push_back(ProjectedPin{&p, u, v, sc.x, sc.y, dimmed});
  }

  // Deterministic single-linkage clustering in screen space.
  const std::size_t n = active.size();
  std::vector<std::size_t> parent(n);
  for (std::size_t i = 0; i < n; ++i) parent[i] = i;

  auto find_root = [&](std::size_t x) {
    while (parent[x] != x) {
      parent[x] = parent[parent[x]];
      x = parent[x];
    }
    return x;
  };
  auto unite = [&](std::size_t a, std::size_t b) {
    a = find_root(a);
    b = find_root(b);
    if (a != b) parent[std::max(a, b)] = std::min(a, b);
  };

  if (opts.enable_clustering && opts.cluster_radius_px > 0.0) {
    const double r2 = opts.cluster_radius_px * opts.cluster_radius_px;
    for (std::size_t i = 0; i < n; ++i) {
      for (std::size_t j = i + 1; j < n; ++j) {
        const double dx = active[i].sx - active[j].sx;
        const double dy = active[i].sy - active[j].sy;
        if (dx * dx + dy * dy <= r2) {
          unite(i, j);
        }
      }
    }
  }

  std::map<std::size_t, std::vector<std::size_t>> groups;
  for (std::size_t i = 0; i < n; ++i) {
    groups[find_root(i)].push_back(i);
  }

  std::vector<LaidOutItem> items;
  items.reserve(groups.size());

  for (auto& [root_idx, members] : groups) {
    (void)root_idx;
    std::sort(members.begin(), members.end(), [&](std::size_t a, std::size_t b) {
      if (active[a].pin->priority != active[b].pin->priority) {
        return active[a].pin->priority > active[b].pin->priority;
      }
      return active[a].pin->id < active[b].pin->id;
    });

    LaidOutItem item;
    if (members.size() == 1) {
      const ProjectedPin& pp = active[members[0]];
      item.id = pp.pin->id;
      item.is_cluster = false;
      item.member_ids = {pp.pin->id};
      item.label = pp.pin->title;
      item.u = pp.u;
      item.v = pp.v;
      item.sx = pp.sx;
      item.sy = pp.sy;
      const double r = opts.marker_radius_px;
      item.marker_rect = Rect2D{pp.sx - r, pp.sy - r, 2.0 * r, 2.0 * r};
      item.dimmed = pp.dimmed;
      item.selected = (!opts.selected_pin_id.empty() && opts.selected_pin_id == pp.pin->id);
      item.hovered = (!opts.hovered_item_id.empty() && opts.hovered_item_id == pp.pin->id);
      item.placement_confidence = pp.pin->placement_confidence;
      item.coord_confidence = pp.pin->coord_confidence;
      item.has_untyped_link = pp.pin->has_untyped_character_link();
      item.priority = pp.pin->priority;
    } else {
      item.is_cluster = true;
      double sum_u = 0.0, sum_v = 0.0, sum_sx = 0.0, sum_sy = 0.0;
      bool all_dimmed = true;
      bool any_selected = false;
      bool any_untyped = false;
      PlacementConfidence pc = PlacementConfidence::Overseer;
      CoordConfidence cc = CoordConfidence::OverseerReviewed;
      int max_prio = -1000000;

      for (std::size_t idx : members) {
        const ProjectedPin& pp = active[idx];
        item.member_ids.push_back(pp.pin->id);
        sum_u += pp.u;
        sum_v += pp.v;
        sum_sx += pp.sx;
        sum_sy += pp.sy;
        all_dimmed = all_dimmed && pp.dimmed;
        if (!opts.selected_pin_id.empty() && opts.selected_pin_id == pp.pin->id) {
          any_selected = true;
        }
        if (pp.pin->has_untyped_character_link()) any_untyped = true;
        pc = merge_placement_confidence(pc, pp.pin->placement_confidence);
        cc = merge_coord_confidence(cc, pp.pin->coord_confidence);
        max_prio = std::max(max_prio, pp.pin->priority);
      }

      const double count = static_cast<double>(members.size());
      item.u = sum_u / count;
      item.v = sum_v / count;
      item.sx = sum_sx / count;
      item.sy = sum_sy / count;
      const double r = opts.cluster_radius_badge_px;
      item.marker_rect = Rect2D{item.sx - r, item.sy - r, 2.0 * r, 2.0 * r};
      item.dimmed = all_dimmed;
      item.placement_confidence = pc;
      item.coord_confidence = cc;
      item.has_untyped_link = any_untyped;
      item.priority = max_prio + 5;  // cluster badges retain high priority

      if (is_causeway_cluster(item.member_ids)) {
        item.id = "causeway_island";
        item.label = "Causeway Island (" + std::to_string(members.size()) + ")";
      } else {
        item.id = "cluster:" + item.member_ids.front();
        item.label = active[members.front()].pin->title + " (+" +
                     std::to_string(members.size() - 1) + ")";
      }
      item.selected = any_selected || (!opts.selected_pin_id.empty() &&
                                       opts.selected_pin_id == item.id);
      item.hovered = (!opts.hovered_item_id.empty() && opts.hovered_item_id == item.id);
    }
    items.push_back(std::move(item));
  }

  // Sort for priority-ordered label placement (selected/hovered first, then priority desc).
  std::sort(items.begin(), items.end(), [](const LaidOutItem& a, const LaidOutItem& b) {
    if (a.selected != b.selected) return a.selected > b.selected;
    if (a.hovered != b.hovered) return a.hovered > b.hovered;
    if (a.dimmed != b.dimmed) return a.dimmed < b.dimmed;
    if (a.priority != b.priority) return a.priority > b.priority;
    return a.id < b.id;
  });

  // Priority AABB label decluttering (8 candidate anchor slots around each marker).
  std::vector<Rect2D> placed_labels;
  placed_labels.reserve(items.size());

  const Rect2D viewport_rect{4.0, 4.0, std::max(0.0, viewport_w - 8.0),
                             std::max(0.0, viewport_h - 8.0)};

  for (std::size_t i = 0; i < items.size(); ++i) {
    auto& it = items[i];
    const std::size_t prefix_chars =
        (!it.is_cluster && it.placement_confidence != PlacementConfidence::Overseer) ? 2 : 0;
    const double lw = std::max(
        52.0,
        static_cast<double>(it.label.size() + prefix_chars) * opts.label_char_width_px +
            opts.label_pad_x_px);
    const double lh = opts.label_height_px;
    const double r = it.marker_rect.w * 0.5;
    const double off = r + 6.0;

    // 8 anchor candidates around the marker: Right, Top, Bottom, Left, and 4 diagonals.
    const std::array<Rect2D, 8> candidates = {{
        Rect2D{it.sx + off, it.sy - lh * 0.5, lw, lh},              // Right
        Rect2D{it.sx - lw * 0.5, it.sy - off - lh, lw, lh},         // Top
        Rect2D{it.sx - lw * 0.5, it.sy + off, lw, lh},              // Bottom
        Rect2D{it.sx - off - lw, it.sy - lh * 0.5, lw, lh},         // Left
        Rect2D{it.sx + off * 0.7, it.sy - off - lh * 0.85, lw, lh}, // Top-Right
        Rect2D{it.sx + off * 0.7, it.sy + off * 0.85, lw, lh},      // Bottom-Right
        Rect2D{it.sx - off * 0.7 - lw, it.sy - off - lh * 0.85, lw, lh},  // Top-Left
        Rect2D{it.sx - off * 0.7 - lw, it.sy + off * 0.85, lw, lh},       // Bottom-Left
    }};

    for (const Rect2D& cand : candidates) {
      if (opts.keep_labels_in_viewport && !viewport_rect.empty()) {
        if (cand.left() < viewport_rect.left() || cand.right() > viewport_rect.right() ||
            cand.top() < viewport_rect.top() || cand.bottom() > viewport_rect.bottom()) {
          continue;
        }
      }
      const Rect2D padded = cand.expanded(opts.label_gap_px * 0.5);
      bool collides = false;
      for (const Rect2D& prev : placed_labels) {
        if (padded.intersects(prev.expanded(opts.label_gap_px * 0.5))) {
          collides = true;
          break;
        }
      }
      if (collides) continue;
      for (std::size_t j = 0; j < items.size(); ++j) {
        if (j == i) continue;
        if (cand.intersects(items[j].marker_rect.expanded(3.0))) {
          collides = true;
          break;
        }
      }
      if (!collides) {
        it.label_rect = cand;
        it.label_visible = true;
        placed_labels.push_back(cand);
        break;
      }
    }
  }

  // Reverse paint order so highest-priority / selected items paint on top (last in vector).
  std::reverse(items.begin(), items.end());
  return items;
}

std::optional<std::size_t> hit_test_layout(const std::vector<LaidOutItem>& items,
                                           double sx, double sy,
                                           double extra_hit_pad_px) {
  // Check markers first in reverse paint order (topmost wins).
  for (std::size_t k = items.size(); k > 0; --k) {
    const std::size_t idx = k - 1;
    if (items[idx].marker_rect.expanded(extra_hit_pad_px).contains(sx, sy)) {
      return idx;
    }
  }
  // Then check visible label pills in reverse paint order.
  for (std::size_t k = items.size(); k > 0; --k) {
    const std::size_t idx = k - 1;
    if (items[idx].label_visible && items[idx].label_rect.expanded(2.0).contains(sx, sy)) {
      return idx;
    }
  }
  return std::nullopt;
}

}  // namespace rp::dashboard::atlas
