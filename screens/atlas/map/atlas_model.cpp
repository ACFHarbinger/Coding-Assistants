#include "atlas_model.hpp"

#include "dashboard/screens/atlas/common/atlas_json.hpp"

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

constexpr double kPi = 3.14159265358979323846;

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

std::string trim_ascii(std::string_view s) {
  std::size_t a = 0;
  while (a < s.size() && std::isspace(static_cast<unsigned char>(s[a]))) ++a;
  std::size_t b = s.size();
  while (b > a && std::isspace(static_cast<unsigned char>(s[b - 1]))) --b;
  return std::string(s.substr(a, b - a));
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

bool is_safe_id_token(std::string_view id) {
  if (id.empty()) return false;
  for (unsigned char c : id) {
    if (!(std::isalnum(c) || c == '_' || c == '-')) return false;
  }
  return true;
}

using JsonVal = rp::dashboard::atlas_json::JsonValue;
using rp::dashboard::atlas_json::JsonParser;

bool parse_uv_pair(const JsonVal* arr_val, double& u_out, double& v_out) {
  if (!arr_val || !arr_val->is_array()) return false;
  const auto* arr = arr_val->as_array();
  if (arr->size() < 2 || !(*arr)[0].is_number() || !(*arr)[1].is_number()) return false;
  u_out = std::get<double>((*arr)[0].data);
  v_out = std::get<double>((*arr)[1].data);
  return std::isfinite(u_out) && std::isfinite(v_out);
}

bool parse_size_pair(const JsonVal* arr_val, int& w_out, int& h_out) {
  if (!arr_val || !arr_val->is_array()) return false;
  const auto* arr = arr_val->as_array();
  if (arr->size() < 2 || !(*arr)[0].is_number() || !(*arr)[1].is_number()) return false;
  w_out = static_cast<int>(std::llround(std::get<double>((*arr)[0].data)));
  h_out = static_cast<int>(std::llround(std::get<double>((*arr)[1].data)));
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
      if (a.is_string()) p.aliases.push_back(std::get<std::string>(a.data));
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
        link.id = std::get<std::string>(c.data);
        link.confidence = "untyped";
        if (!link.id.empty()) p.characters.push_back(std::move(link));
      }
    }
  }
  if (const JsonVal* bldgs = r.get("buildings"); bldgs && bldgs->is_array()) {
    for (const JsonVal& b : *bldgs->as_array()) {
      if (!b.is_object()) continue;
      MapBuilding mb;
      mb.id = b.str_or("id");
      mb.region_id = p.id;
      mb.title = b.str_or("title", mb.id);
      mb.source = b.str_or("source");
      mb.kind = parse_building_kind(b.str_or("kind", ""));
      if (mb.id.empty() || !parse_uv_pair(b.get("world_uv"), mb.u, mb.v)) continue;
      mb.placement_confidence = parse_placement_confidence(b.str_or("placement_confidence", "open"));
      mb.coord_confidence = parse_coord_confidence(b.str_or("coord_confidence", "unknown"));
      p.buildings.push_back(std::move(mb));
    }
  }
  return p;
}

MapCharacterInfo parse_character_entry(const JsonVal& c) {
  MapCharacterInfo info;
  info.id = c.str_or("id");
  info.name = c.str_or("name", info.id);
  info.kind = c.str_or("kind");
  info.confidence = c.str_or("confidence", "open");
  if (const JsonVal* p = c.get("portrait"); p && p->is_object()) {
    if (const JsonVal* av = p->get("available"); av && av->is_bool()) {
      info.portrait.available = std::get<bool>(av->data);
    }
    info.portrait.path = p->str_or("path");
    info.portrait.tier = p->str_or("tier");  // null -> ""
    info.portrait.url_thumb = p->str_or("url_thumb");
    info.portrait.url_full = p->str_or("url_full");
    if (const JsonVal* src = p->get("source"); src && src->is_object()) {
      info.portrait.source_file = src->str_or("file");
    }
  }
  return info;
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
// 2. Confidence, U1 portraits, medallions & JSON model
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

bool is_tier_t0(std::string_view tier) {
  return to_lower_ascii(trim_ascii(tier)) == "t0";
}

PortraitDisplayState classify_portrait_state(const CharacterPortraitSpec& p, bool safe_share) {
  if (!p.available) return PortraitDisplayState::Missing;
  if (is_tier_t0(p.tier)) return PortraitDisplayState::NormalT0;
  if (safe_share) return PortraitDisplayState::SafeMasked;
  return PortraitDisplayState::NormalHigherTier;
}

std::string build_portrait_url(std::string_view character_id, std::string_view size_token,
                               bool safe_share) {
  const std::string cid = to_lower_ascii(trim_ascii(character_id));
  if (!is_safe_id_token(cid)) return {};
  const std::string sz = (to_lower_ascii(size_token) == "full") ? "full" : "thumb";
  return "/lore/portrait/" + cid + "?size=" + sz + "&safe=" + (safe_share ? "1" : "0");
}

std::string character_monogram(std::string_view name_or_id, bool is_missing) {
  if (is_missing) return "?";
  const std::string trimmed = trim_ascii(name_or_id);
  if (trimmed.empty()) return "?";
  const std::string low = to_lower_ascii(trimmed);
  if (low == "client" || low == "childhood_friend" || low == "unknown") return "?";

  std::string out;
  for (unsigned char c : trimmed) {
    if (std::isalpha(c)) {
      out.push_back(static_cast<char>(std::toupper(c)));
      if (out.size() == 2) break;
    }
  }
  return out.empty() ? "?" : out;
}

std::string picked_pin_medallion_rel_path(std::string_view region_id) {
  const std::string id = to_lower_ascii(trim_ascii(region_id));
  if (id == "annex") return "game/art/concepts/world-map/pins/annex-2.jpg";
  if (id == "eastern_empire") return "game/art/concepts/world-map/pins/eastern-empire-2.jpg";
  if (id == "feline_homeland") return "game/art/concepts/world-map/pins/feline-homeland-1.jpg";
  if (id == "human_homeland") return "game/art/concepts/world-map/pins/human-homeland-1.jpg";
  if (id == "iron_conservatory") return "game/art/concepts/world-map/pins/iron-conservatory-1.jpg";
  if (id == "eastern_island_offshoot")
    return "game/art/concepts/world-map/pins/island-offshoot-1.jpg";
  if (id == "species_meeting_ground")
    return "game/art/concepts/world-map/pins/meeting-ground-2.jpg";
  if (id == "quicksilver_gallery")
    return "game/art/concepts/world-map/pins/quicksilver-gallery-1.jpg";
  if (id == "sovereign_sanctum") return "game/art/concepts/world-map/pins/sovereign-sanctum-1.jpg";
  if (id == "twins_homeland") return "game/art/concepts/world-map/pins/twins-homeland-1.jpg";
  return {};
}

std::string region_art_rel_path_data(std::string_view region_id) {
  const std::string id = to_lower_ascii(trim_ascii(region_id));
  if (!is_safe_id_token(id)) return {};
  return "atlas/regions/" + id + ".png";
}

std::string region_art_rel_path_repo(std::string_view region_id) {
  const std::string id = to_lower_ascii(trim_ascii(region_id));
  if (!is_safe_id_token(id)) return {};
  return "game/art/concepts/world-map/regions/" + id + ".png";
}

std::string building_sprite_rel_path_data(std::string_view region_id,
                                          std::string_view building_id) {
  const std::string rid = to_lower_ascii(trim_ascii(region_id));
  const std::string bid = to_lower_ascii(trim_ascii(building_id));
  if (!is_safe_id_token(rid) || !is_safe_id_token(bid)) return {};
  return "atlas/models/" + rid + "/" + bid + ".png";
}

std::string building_sprite_rel_path_data_2x(std::string_view region_id,
                                             std::string_view building_id) {
  const std::string rid = to_lower_ascii(trim_ascii(region_id));
  const std::string bid = to_lower_ascii(trim_ascii(building_id));
  if (!is_safe_id_token(rid) || !is_safe_id_token(bid)) return {};
  return "atlas/models/" + rid + "/" + bid + "@2x.png";
}

BuildingKind parse_building_kind(std::string_view raw) {
  const std::string k = to_lower_ascii(trim_ascii(raw));
  if (k == "academy") return BuildingKind::Academy;
  if (k == "courtyard") return BuildingKind::Courtyard;
  if (k == "salon") return BuildingKind::Salon;
  if (k == "gallery") return BuildingKind::Gallery;
  if (k == "compound") return BuildingKind::Compound;
  if (k == "hall") return BuildingKind::Hall;
  if (k == "ruins") return BuildingKind::Ruins;
  if (k == "spires") return BuildingKind::Spires;
  if (k == "shrine_gate") return BuildingKind::ShrineGate;
  if (k == "harbour_town") return BuildingKind::HarbourTown;
  if (k == "temple") return BuildingKind::Temple;
  if (k == "citadel") return BuildingKind::Citadel;
  if (k == "villa") return BuildingKind::Villa;
  return BuildingKind::Unknown;
}

std::string building_kind_id(BuildingKind k) {
  switch (k) {
    case BuildingKind::Academy: return "academy";
    case BuildingKind::Courtyard: return "courtyard";
    case BuildingKind::Salon: return "salon";
    case BuildingKind::Gallery: return "gallery";
    case BuildingKind::Compound: return "compound";
    case BuildingKind::Hall: return "hall";
    case BuildingKind::Ruins: return "ruins";
    case BuildingKind::Spires: return "spires";
    case BuildingKind::ShrineGate: return "shrine_gate";
    case BuildingKind::HarbourTown: return "harbour_town";
    case BuildingKind::Temple: return "temple";
    case BuildingKind::Citadel: return "citadel";
    case BuildingKind::Villa: return "villa";
    case BuildingKind::Unknown: return "unknown";
  }
  return "unknown";
}

std::string building_kind_label(BuildingKind k) {
  switch (k) {
    case BuildingKind::Academy: return "Academy";
    case BuildingKind::Courtyard: return "Courtyard";
    case BuildingKind::Salon: return "Velvet Salon";
    case BuildingKind::Gallery: return "Gallery Hall";
    case BuildingKind::Compound: return "Compound";
    case BuildingKind::Hall: return "Sparring Hall";
    case BuildingKind::Ruins: return "Ruined Capital";
    case BuildingKind::Spires: return "Gothic Spires";
    case BuildingKind::ShrineGate: return "Shrine Gate";
    case BuildingKind::HarbourTown: return "Harbour Town";
    case BuildingKind::Temple: return "Temple";
    case BuildingKind::Citadel: return "Citadel";
    case BuildingKind::Villa: return "Villa";
    case BuildingKind::Unknown: return "Unknown (?)";
  }
  return "Unknown (?)";
}

bool MapBuilding::is_undecided() const {
  return placement_confidence != PlacementConfidence::Overseer ||
         coord_confidence != CoordConfidence::OverseerReviewed;
}

bool MapBuilding::matches_query(std::string_view query_lower) const {
  if (query_lower.empty()) return true;
  auto contains = [&](const std::string& hay) {
    return to_lower_ascii(hay).find(query_lower) != std::string::npos;
  };
  return contains(id) || contains(region_id) || contains(title) || contains(source) ||
         (kind != BuildingKind::Unknown &&
          (contains(building_kind_id(kind)) || contains(building_kind_label(kind))));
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
  for (const auto& b : buildings) {
    if (b.matches_query(query_lower)) return true;
  }
  return false;
}

const MapPin* AtlasMapModel::find_pin(std::string_view id) const {
  for (const auto& p : pins) {
    if (p.id == id || p.region_id == id) return &p;
  }
  return nullptr;
}

const MapCharacterInfo* AtlasMapModel::find_character(std::string_view id) const {
  const std::string key = to_lower_ascii(trim_ascii(id));
  auto it = characters.find(key);
  if (it != characters.end()) return &it->second;
  return nullptr;
}

const MapBuilding* AtlasMapModel::find_building(std::string_view region_id,
                                                std::string_view building_id) const {
  const MapPin* pin = find_pin(region_id);
  if (!pin) return nullptr;
  for (const auto& b : pin->buildings) {
    if (b.id == building_id) return &b;
  }
  return nullptr;
}

std::vector<const MapBuilding*> AtlasMapModel::all_buildings() const {
  std::vector<const MapBuilding*> out;
  for (const auto& p : pins) {
    for (const auto& b : p.buildings) {
      out.push_back(&b);
    }
  }
  return out;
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

  if (const JsonVal* chars = root.get("characters"); chars && chars->is_array()) {
    for (const JsonVal& c : *chars->as_array()) {
      if (!c.is_object()) continue;
      MapCharacterInfo info = parse_character_entry(c);
      if (!info.id.empty()) {
        model.characters[to_lower_ascii(info.id)] = std::move(info);
      }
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
// 3. View transform, coordinate math & animation interpolation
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

Rect2D Rect2D::united(const Rect2D& other) const {
  if (empty()) return other;
  if (other.empty()) return *this;
  const double l = std::min(left(), other.left());
  const double t = std::min(top(), other.top());
  const double r = std::max(right(), other.right());
  const double b = std::max(bottom(), other.bottom());
  return Rect2D{l, t, r - l, b - t};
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

double ease_out_cubic(double t) {
  const double c = std::clamp(t, 0.0, 1.0);
  const double inv = 1.0 - c;
  return 1.0 - inv * inv * inv;
}

double ease_in_out_sine(double t) {
  const double c = std::clamp(t, 0.0, 1.0);
  return 0.5 - 0.5 * std::cos(kPi * c);
}

Point2D interpolate_point(Point2D from, Point2D to, double t_eased) {
  const double c = std::clamp(t_eased, 0.0, 1.0);
  return Point2D{from.x + (to.x - from.x) * c, from.y + (to.y - from.y) * c};
}

MapView interpolate_map_view(const MapView& from, const MapView& to,
                             double viewport_w, double viewport_h,
                             int plate_w, int plate_h, double t_eased) {
  const double c = std::clamp(t_eased, 0.0, 1.0);
  if (c <= 0.0) return from;
  if (c >= 1.0) return to;

  const double z0 = clamp_zoom(from.zoom);
  const double z1 = clamp_zoom(to.zoom);
  const double z = clamp_zoom(std::exp(std::log(z0) + (std::log(z1) - std::log(z0)) * c));

  if (viewport_w <= 0.0 || viewport_h <= 0.0 || plate_w <= 0 || plate_h <= 0) {
    return MapView{z, from.pan_x + (to.pan_x - from.pan_x) * c,
                   from.pan_y + (to.pan_y - from.pan_y) * c};
  }

  // Interpolate viewport center in plate-UV space for straight visual fly-to paths.
  const Point2D c0 = screen_to_uv(from, viewport_w * 0.5, viewport_h * 0.5, plate_w, plate_h);
  const Point2D c1 = screen_to_uv(to, viewport_w * 0.5, viewport_h * 0.5, plate_w, plate_h);
  const Point2D cm = interpolate_point(c0, c1, c);
  return focus_uv(viewport_w, viewport_h, plate_w, plate_h, cm.x, cm.y, z);
}

// ---------------------------------------------------------------------------
// 4. Region art layering rules (U0 §5) & Pin pip sizing (U0 §3.2)
// ---------------------------------------------------------------------------

RegionArtStyle compute_region_art_style(PlacementConfidence placement,
                                        CoordConfidence coord,
                                        double zoom,
                                        double user_opacity,
                                        bool nudge_mode) {
  RegionArtStyle s;
  if (placement == PlacementConfidence::Open) {
    // Roadmap Rule 5 / U0 §5.2: never invent region art for open/untyped slots.
    s.allowed = false;
    s.effective_opacity = 0.0;
    s.desaturation = 0.0;
    return s;
  }

  s.allowed = true;
  double base_max = 0.85;
  if (placement == PlacementConfidence::Inferred) {
    // U0 §5.2: Inferred regions desaturated 55% and capped at 55% opacity.
    base_max = 0.55;
    s.desaturation = 0.55;
  } else if (coord == CoordConfidence::Drafted || coord == CoordConfidence::Unknown) {
    base_max = 0.80;
    s.desaturation = 0.0;
  }

  // Zoom-band fade: subtle at 1x world view, peak at 2x regional, soft 35% at 4x / nudge mode
  // so exact coastline pixels remain sharp while inspecting or nudging coordinates.
  double zoom_factor = 1.0;
  if (nudge_mode) {
    zoom_factor = 0.35 / std::max(0.35, base_max);
  } else if (zoom <= 1.2) {
    zoom_factor = 0.78;  // ~65% on Overseer reviewed, ~43% on Inferred
  } else if (zoom >= 3.0) {
    const double t = std::clamp((zoom - 3.0) / 1.0, 0.0, 1.0);
    const double local_target = 0.35 / std::max(0.35, base_max);
    zoom_factor = 1.0 + (local_target - 1.0) * t;
  }

  // User slider is [0..1] with 0.80 default representing 1.0x nominal spec opacity.
  const double user_scale = std::clamp(user_opacity, 0.0, 1.0) / 0.80;
  double eff = base_max * zoom_factor * user_scale;
  // Never exceed the state's hard ceiling (especially Inferred's 55% cap).
  const double hard_cap = (placement == PlacementConfidence::Inferred) ? 0.55 : 0.92;
  s.effective_opacity = std::clamp(eff, 0.0, hard_cap);
  return s;
}

int max_pin_portrait_pips(double zoom) {
  return (zoom >= 1.6) ? 3 : 1;
}

double pin_medallion_radius(double zoom) {
  if (zoom >= 1.8) return 20.0;  // 40-44 px diameter at 2x-4x
  return 16.0;                   // 32-34 px diameter at 1x
}

BuildingLayerStyle compute_building_layer_style(PlacementConfidence placement,
                                                CoordConfidence /*coord*/,
                                                double zoom,
                                                bool nudge_mode) {
  BuildingLayerStyle s;
  if (!std::isfinite(zoom) || zoom < kBuildingZoomFadeStart) {
    return s;
  }

  const double denom = std::max(1e-6, kBuildingZoomFadeFull - kBuildingZoomFadeStart);
  const double raw_t = std::clamp((zoom - kBuildingZoomFadeStart) / denom, 0.0, 1.0);
  const double fade_alpha = ease_out_cubic(raw_t);

  s.visible = true;
  double base_cap = 1.0;
  if (placement == PlacementConfidence::Open) {
    // Roadmap Rule 5: never show invented sprite art for Open slots.
    s.sprite_allowed = false;
    s.desaturation = 0.0;
    base_cap = 0.85;
  } else if (placement == PlacementConfidence::Inferred) {
    // U0 §5.2 parity: inferred architecture desaturated 55% and capped below full opacity.
    s.sprite_allowed = true;
    s.desaturation = 0.55;
    base_cap = 0.78;
  } else {
    s.sprite_allowed = true;
    s.desaturation = 0.0;
    base_cap = 1.0;
  }

  const double nudge_scale = nudge_mode ? 0.72 : 1.0;
  s.effective_opacity = std::clamp(fade_alpha * base_cap * nudge_scale, 0.0, base_cap);
  // Scales smoothly: ~32 px at 1.8x (clearly readable), ~38 px at 2.5x, ~52 px at 4x.
  s.marker_size_px = std::clamp(30.0 + (zoom - kBuildingZoomFadeStart) * 9.0, 28.0, 52.0);
  return s;
}

std::string building_override_key(std::string_view region_id, std::string_view building_id) {
  std::string out;
  out.reserve(region_id.size() + 1 + building_id.size());
  out.append(region_id);
  out.push_back('/');
  out.append(building_id);
  return out;
}

std::vector<LaidOutBuilding> layout_buildings(const std::vector<MapPin>& pins,
                                              const MapView& view,
                                              double viewport_w, double viewport_h,
                                              int plate_w, int plate_h,
                                              const BuildingLayoutOptions& opts) {
  std::vector<LaidOutBuilding> out;
  if (!opts.enabled || plate_w <= 0 || plate_h <= 0 || !std::isfinite(view.zoom) ||
      view.zoom < kBuildingZoomFadeStart) {
    return out;
  }

  const std::string query_lower = to_lower_ascii(opts.search_query);
  const bool cull_viewport = (viewport_w > 0.0 && viewport_h > 0.0);
  const Rect2D vp_padded{-64.0, -64.0, viewport_w + 128.0, viewport_h + 128.0};

  for (const auto& pin : pins) {
    for (const auto& b : pin.buildings) {
      if (opts.undecided_only && !b.is_undecided()) continue;

      const BuildingLayerStyle st = compute_building_layer_style(
          b.placement_confidence, b.coord_confidence, view.zoom, opts.nudge_mode);
      if (!st.visible || st.effective_opacity <= 0.01) continue;

      double bu = b.u;
      double bv = b.v;
      if (!opts.uv_overrides.empty()) {
        auto it = opts.uv_overrides.find(building_override_key(pin.id, b.id));
        if (it == opts.uv_overrides.end() && !pin.region_id.empty() && pin.region_id != pin.id) {
          it = opts.uv_overrides.find(building_override_key(pin.region_id, b.id));
        }
        if (it != opts.uv_overrides.end()) {
          bu = it->second.x;
          bv = it->second.y;
        }
      }

      const Point2D sc = uv_to_screen(view, bu, bv, plate_w, plate_h);
      const double half = st.marker_size_px * 0.5;
      const Rect2D rect{sc.x - half, sc.y - half, st.marker_size_px, st.marker_size_px};
      if (cull_viewport && !rect.intersects(vp_padded)) continue;

      LaidOutBuilding item;
      item.region_id = pin.id;
      item.building_id = b.id;
      item.region_title = pin.title;
      item.title = b.title;
      item.source = b.source;
      item.kind = b.kind;
      item.u = bu;
      item.v = bv;
      item.sx = sc.x;
      item.sy = sc.y;
      item.rect = rect;
      item.opacity = st.effective_opacity;
      item.desaturation = st.desaturation;
      item.sprite_allowed = st.sprite_allowed;
      item.dimmed = !query_lower.empty() && !b.matches_query(query_lower) &&
                    !pin.matches_query(query_lower);
      item.selected = (!opts.selected_building_id.empty() &&
                       opts.selected_building_id == b.id &&
                       (opts.selected_region_id.empty() || opts.selected_region_id == pin.id));
      item.hovered = (!opts.hovered_building_id.empty() &&
                      opts.hovered_building_id == b.id &&
                      (opts.hovered_region_id.empty() || opts.hovered_region_id == pin.id));
      item.placement_confidence = b.placement_confidence;
      item.coord_confidence = b.coord_confidence;
      out.push_back(std::move(item));
    }
  }

  // Paint order: dimmed first, normal middle, selected/hovered last (topmost within L2.5).
  std::stable_sort(out.begin(), out.end(), [](const LaidOutBuilding& a, const LaidOutBuilding& b) {
    if (a.hovered != b.hovered) return a.hovered < b.hovered;
    if (a.selected != b.selected) return a.selected < b.selected;
    if (a.dimmed != b.dimmed) return a.dimmed > b.dimmed;
    if (a.region_id != b.region_id) return a.region_id < b.region_id;
    return a.building_id < b.building_id;
  });
  return out;
}

std::optional<std::size_t> hit_test_buildings(const std::vector<LaidOutBuilding>& buildings,
                                              double sx, double sy,
                                              double extra_hit_pad_px) {
  for (std::size_t k = buildings.size(); k > 0; --k) {
    const std::size_t idx = k - 1;
    if (buildings[idx].rect.expanded(extra_hit_pad_px).contains(sx, sy)) {
      return idx;
    }
  }
  return std::nullopt;
}

// ---------------------------------------------------------------------------
// 5. Zoom-band filtering, clustering, pip-aware priority AABB label declutter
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

  const int max_pips = opts.show_pin_portraits ? max_pin_portrait_pips(view.zoom) : 0;
  const double single_r = opts.show_pin_medallions ? pin_medallion_radius(view.zoom)
                                                   : opts.marker_radius_px;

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
      item.marker_rect = Rect2D{pp.sx - single_r, pp.sy - single_r, 2.0 * single_r, 2.0 * single_r};
      item.dimmed = pp.dimmed;
      item.selected = (!opts.selected_pin_id.empty() && opts.selected_pin_id == pp.pin->id);
      item.hovered = (!opts.hovered_item_id.empty() && opts.hovered_item_id == pp.pin->id);
      item.placement_confidence = pp.pin->placement_confidence;
      item.coord_confidence = pp.pin->coord_confidence;
      item.has_untyped_link = pp.pin->has_untyped_character_link();
      item.priority = pp.pin->priority;

      if (max_pips > 0 && !pp.pin->characters.empty()) {
        std::set<std::string> seen_chars;
        std::vector<std::string> unique_chars;
        for (const auto& ch : pp.pin->characters) {
          const std::string cid = to_lower_ascii(ch.id);
          if (!cid.empty() && seen_chars.insert(cid).second) {
            unique_chars.push_back(cid);
          }
        }
        const int take = std::min(max_pips, static_cast<int>(unique_chars.size()));
        for (int k = 0; k < take; ++k) {
          item.pip_character_ids.push_back(unique_chars[static_cast<std::size_t>(k)]);
        }
        item.pip_overflow_count = std::max(0, static_cast<int>(unique_chars.size()) - take);

        // Bottom-right shoulder footprint for avatar pips (diameter 18 px, step 12 px).
        const double pip_d = 18.0;
        const double pip_step = 12.0;
        const int slots = take + (item.pip_overflow_count > 0 ? 1 : 0);
        const double start_x = pp.sx + single_r * 0.45;
        const double start_y = pp.sy + single_r * 0.35;
        const double foot_w = pip_d + static_cast<double>(std::max(0, slots - 1)) * pip_step;
        item.pip_footprint_rect = Rect2D{start_x, start_y, foot_w, pip_d};
      }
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
      item.priority = max_prio + 5;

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

  // Precompute each item's full occupied marker+pip footprint so no label ever collides
  // with a pin medallion OR its bottom-right character avatar pips!
  std::vector<Rect2D> item_footprints;
  item_footprints.reserve(items.size());
  for (const auto& it : items) {
    Rect2D fp = it.marker_rect.expanded(3.0);
    if (!it.pip_footprint_rect.empty()) {
      fp = fp.united(it.pip_footprint_rect.expanded(2.0));
    }
    item_footprints.push_back(fp);
  }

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
    const double off = r + 7.0;
    const double right_off =
        it.pip_footprint_rect.empty() ? off : std::max(off, it.pip_footprint_rect.right() - it.sx + 6.0);
    const double bottom_off =
        it.pip_footprint_rect.empty() ? off : std::max(off, it.pip_footprint_rect.bottom() - it.sy + 5.0);

    // 8 anchor candidates around the marker (clear of bottom-right avatar pip shoulder):
    // Top, Right, Left, Bottom, Top-Right, Top-Left, Bottom-Left, Bottom-Right.
    const std::array<Rect2D, 8> candidates = {{
        Rect2D{it.sx - lw * 0.5, it.sy - off - lh, lw, lh},               // Top
        Rect2D{it.sx + right_off, it.sy - lh * 0.5, lw, lh},              // Right
        Rect2D{it.sx - off - lw, it.sy - lh * 0.5, lw, lh},               // Left
        Rect2D{it.sx - lw * 0.5, it.sy + bottom_off, lw, lh},             // Bottom
        Rect2D{it.sx + off * 0.7, it.sy - off - lh * 0.85, lw, lh},       // Top-Right
        Rect2D{it.sx - off * 0.7 - lw, it.sy - off - lh * 0.85, lw, lh},  // Top-Left
        Rect2D{it.sx - off * 0.7 - lw, it.sy + bottom_off * 0.85, lw, lh},// Bottom-Left
        Rect2D{it.sx + right_off * 0.8, it.sy + bottom_off * 0.85, lw, lh}, // Bottom-Right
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
        if (cand.intersects(item_footprints[j])) {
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
  // Check markers & avatar pip shoulders first in reverse paint order (topmost wins).
  for (std::size_t k = items.size(); k > 0; --k) {
    const std::size_t idx = k - 1;
    if (items[idx].marker_rect.expanded(extra_hit_pad_px).contains(sx, sy)) {
      return idx;
    }
    if (!items[idx].pip_footprint_rect.empty() &&
        items[idx].pip_footprint_rect.expanded(2.0).contains(sx, sy)) {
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
