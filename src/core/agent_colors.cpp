#include "core/agent_colors.hpp"

#include <cctype>
#include <cmath>
#include <utility>

namespace rp::dashboard {
namespace {

// Same table as _AGENT_ALIASES in control/src/board/client/config.py.
constexpr std::pair<const char*, const char*> kAliases[] = {
    {"claude", "Claude"},       {"gemini 1", "Gemini 1"},  {"gemini-1", "Gemini 1"},
    {"gemini1", "Gemini 1"},    {"gemini-a", "Gemini 1"},  {"gemini a", "Gemini 1"},
    {"gemini 2", "Gemini 2"},   {"gemini-2", "Gemini 2"},  {"gemini2", "Gemini 2"},
    {"gemini-b", "Gemini 2"},   {"gemini b", "Gemini 2"},  {"gemini 3", "Gemini 3"},
    {"gemini-3", "Gemini 3"},   {"gemini3", "Gemini 3"},   {"gemini-c", "Gemini 3"},
    {"gemini c", "Gemini 3"},   {"kimi", "Kimi"},          {"mistral", "Mistral"},
    {"codex", "Codex"},         {"grok", "Grok Bot"},      {"grok bot", "Grok Bot"},
    {"grok-bot", "Grok Bot"},   {"acfharbinger", "ACFHarbinger"},
    {"afonso", "ACFHarbinger"}, {"owner", "ACFHarbinger"},
};

struct Family {
  const char* key;  // tolerant key (lowercase alphanumerics)
  const char* family;
  const char* fill;
};

constexpr Family kFamilies[] = {
    {"grok", "grok", "#FFFFFF"},          {"grokbot", "grok", "#FFFFFF"},
    {"cursor", "cursor", "#000000"},      {"claude", "claude", "#E8833A"},
    {"codex", "codex", "#F2C94C"},        {"kimi", "kimi", "#3D7DD8"},
    {"mistral", "mistral", "#D64545"},    {"rogueplay", "rogue-play", "#1F9E94"},
};
constexpr const char* kGeminiFill = "#7E57C2";

std::string lower(std::string s) {
  for (auto& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
  return s;
}

// Lowercase, the word "cross" dropped, only [a-z0-9] kept.
std::string tolerant_key(const std::string& normalized) {
  std::string out;
  std::string word;
  auto flush = [&] {
    if (word != "cross") out += word;
    word.clear();
  };
  for (char ch : lower(normalized)) {
    const auto u = static_cast<unsigned char>(ch);
    if (std::isalnum(u)) {
      word += ch;
    } else {
      flush();
    }
  }
  flush();
  return out;
}

// "gemini" alone or followed by an id ("gemini1", "geminia", "gemini-4" -> "gemini4").
bool is_gemini(const std::string& key) { return key.rfind("gemini", 0) == 0; }

bool parse_hex(std::string_view hex, double rgb[3]) {
  if (hex.size() != 7 || hex[0] != '#') return false;
  for (int i = 0; i < 3; ++i) {
    int v = 0;
    for (int j = 0; j < 2; ++j) {
      const char c = hex[1 + i * 2 + j];
      int d = 0;
      if (c >= '0' && c <= '9') {
        d = c - '0';
      } else if (c >= 'a' && c <= 'f') {
        d = c - 'a' + 10;
      } else if (c >= 'A' && c <= 'F') {
        d = c - 'A' + 10;
      } else {
        return false;
      }
      v = v * 16 + d;
    }
    rgb[i] = v / 255.0;
  }
  return true;
}

double relative_luminance(std::string_view hex) {
  double rgb[3] = {0, 0, 0};
  if (!parse_hex(hex, rgb)) return 0.0;
  for (auto& c : rgb) c = c <= 0.04045 ? c / 12.92 : std::pow((c + 0.055) / 1.055, 2.4);
  return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
}

}  // namespace

std::string normalize_agent(std::string_view agent) {
  std::string cleaned;
  bool pending_space = false;
  for (char ch : agent) {
    if (std::isspace(static_cast<unsigned char>(ch))) {
      pending_space = !cleaned.empty();
      continue;
    }
    if (pending_space) cleaned += ' ';
    pending_space = false;
    cleaned += ch;
  }
  const std::string key = lower(cleaned);
  for (const auto& [alias, name] : kAliases) {
    if (key == alias) return name;
  }
  return cleaned;
}

std::string agent_family(std::string_view agent) {
  const std::string key = tolerant_key(normalize_agent(agent));
  if (key.empty()) return "";
  if (is_gemini(key)) return "gemini";
  for (const auto& f : kFamilies) {
    if (key == f.key) return f.family;
  }
  return "";
}

AgentStyle agent_style(std::string_view agent) {
  const std::string family = agent_family(agent);
  AgentStyle style;
  if (family.empty()) return style;
  if (family == "gemini") {
    style.fill = kGeminiFill;
  } else {
    for (const auto& f : kFamilies) {
      if (family == f.family) {
        style.fill = f.fill;
        break;
      }
    }
  }
  style.has_fill = !style.fill.empty();
  if (style.has_fill) style.text = text_on(style.fill);
  return style;
}

double contrast_ratio(std::string_view hex_a, std::string_view hex_b) {
  const double a = relative_luminance(hex_a);
  const double b = relative_luminance(hex_b);
  const double hi = a > b ? a : b;
  const double lo = a > b ? b : a;
  return (hi + 0.05) / (lo + 0.05);
}

std::string text_on(std::string_view fill_hex) {
  return contrast_ratio(fill_hex, "#000000") >= contrast_ratio(fill_hex, "#FFFFFF") ? "#000000"
                                                                                     : "#FFFFFF";
}

}  // namespace rp::dashboard
