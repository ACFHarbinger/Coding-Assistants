#pragma once

// Agent colours (lane D1): the one place an agent id maps to a fill colour.
// Qt-free; widgets wrap the hex strings in QColor. Cross / overseer / unknown
// ids get no fill and keep the theme background.

#include <string>
#include <string_view>

namespace rp::dashboard {

struct AgentStyle {
  bool has_fill = false;  // false: paint nothing, the theme background shows
  std::string fill;       // "#RRGGBB" when has_fill
  std::string text;       // "#000000" or "#FFFFFF" when has_fill (WCAG 2.x contrast pick)
};

// Mirrors control/src/board/client/config.py normalize_agent: trim, collapse
// whitespace, map known aliases ("gemini-a" -> "Gemini 1", "grok" -> "Grok Bot",
// "afonso" -> "ACFHarbinger", ...); anything else is returned cleaned. Empty in, empty out.
std::string normalize_agent(std::string_view agent);

// Colour family for an agent id after normalize_agent, matched case-insensitively on a
// tolerant key (the word "cross" and non-alphanumerics dropped, so the bus parser's
// "rogueplay" / "gemini3" match too): "grok", "cursor", "gemini", "claude", "codex",
// "kimi", "mistral", "rogue-play"; "" for Cross, overseer, unknown or empty.
std::string agent_family(std::string_view agent);

// Fill and text colour for an agent id.
AgentStyle agent_style(std::string_view agent);

// WCAG 2.x contrast ratio between two "#RRGGBB" colours (1.0 .. 21.0).
double contrast_ratio(std::string_view hex_a, std::string_view hex_b);

// "#000000" or "#FFFFFF", whichever has the higher contrast against `fill_hex`.
std::string text_on(std::string_view fill_hex);

// Stale marking: the 3 px left edge and the "STALE" badge background.
inline constexpr int kStaleEdgePx = 3;
inline constexpr const char* kStaleEdge = "#E0102A";
inline constexpr const char* kStaleBadgeText = "#FFFFFF";

}  // namespace rp::dashboard
