// Qt-free ctest for the agent colour map (lane D1, core/agent_colors).

#include <cmath>
#include <cstdlib>
#include <iostream>
#include <string>

#include "core/agent_colors.hpp"

using namespace rp::dashboard;

namespace {

void expect(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

void expect_fill(const std::string& agent, const std::string& fill, const std::string& text) {
  const AgentStyle s = agent_style(agent);
  expect(s.has_fill, agent + " has a fill");
  expect(s.fill == fill, agent + " fill " + s.fill + " != " + fill);
  expect(s.text == text, agent + " text " + s.text + " != " + text);
}

void expect_none(const std::string& agent) {
  const AgentStyle s = agent_style(agent);
  expect(!s.has_fill && s.fill.empty() && s.text.empty(), "'" + agent + "' has no fill");
}

}  // namespace

int main() {
  // normalize_agent mirrors control/src/board/client/config.py.
  expect(normalize_agent("  claude ") == "Claude", "alias claude");
  expect(normalize_agent("GEMINI-A") == "Gemini 1", "alias gemini-a");
  expect(normalize_agent("gemini   2") == "Gemini 2", "collapse whitespace");
  expect(normalize_agent("grok") == "Grok Bot", "alias grok");
  expect(normalize_agent("afonso") == "ACFHarbinger", "alias afonso");
  expect(normalize_agent(" Someone  Else ") == "Someone Else", "unknown kept, cleaned");
  expect(normalize_agent("   ").empty(), "blank in, blank out");

  // Each agent; text colour by WCAG contrast (computed, see contrast checks below).
  expect_fill("grok", "#FFFFFF", "#000000");
  expect_fill("Grok Bot", "#FFFFFF", "#000000");
  expect_fill("cursor", "#000000", "#FFFFFF");
  expect_fill("gemini", "#7E57C2", "#FFFFFF");
  expect_fill("claude", "#E8833A", "#000000");
  expect_fill("codex", "#F2C94C", "#000000");
  expect_fill("kimi", "#3D7DD8", "#000000");
  expect_fill("mistral", "#D64545", "#000000");
  expect_fill("rogue-play", "#1F9E94", "#000000");

  // gemini-* ids, including what normalize_agent and the bus parser emit.
  for (const char* g : {"gemini-1", "gemini-2", "gemini-3", "gemini-4", "Gemini 1", "gemini3",
                        "gemini-c", "GEMINI-B"}) {
    expect(agent_family(g) == "gemini", std::string("gemini family: ") + g);
  }

  // Case and tolerant forms.
  expect(agent_family("CLAUDE") == "claude", "upper case");
  expect(agent_family("Claude Cross") == "claude", "drop the word cross");
  expect(agent_family("Rogue Play") == "rogue-play", "rogue play with a space");
  expect(agent_family("rogueplay") == "rogue-play", "bus parser key rogueplay");
  expect(agent_family("Rogue Play Cross") == "rogue-play", "rogue play cross");
  expect(agent_family("Kimi") == "kimi" && agent_family("Codex") == "codex", "display names");

  // Cross, overseer, human, unknown, empty: no fill.
  for (const char* n : {"Cross", "cross", "overseer", "human", "ACFHarbinger", "afonso", "owner",
                        "unknown", "", "   ", "somebot", "claudette"}) {
    expect_none(n);
  }

  // Contrast arithmetic.
  expect(std::fabs(contrast_ratio("#FFFFFF", "#000000") - 21.0) < 1e-9, "white/black is 21");
  expect(std::fabs(contrast_ratio("#777777", "#777777") - 1.0) < 1e-9, "same colour is 1");
  expect(text_on("#FFFFFF") == "#000000", "white grok gets black text");
  expect(text_on("#000000") == "#FFFFFF", "black cursor gets white text");
  // Near ties: kimi 5.12 black vs 4.10 white; mistral 4.80 vs 4.38.
  expect(contrast_ratio("#3D7DD8", "#000000") > contrast_ratio("#3D7DD8", "#FFFFFF"), "kimi tie");
  expect(contrast_ratio("#D64545", "#000000") > contrast_ratio("#D64545", "#FFFFFF"),
         "mistral tie");
  expect(contrast_ratio("#7E57C2", "#FFFFFF") > contrast_ratio("#7E57C2", "#000000"),
         "gemini white");
  expect(kStaleEdgePx == 3, "stale edge 3 px");

  std::cout << "agent_colors_test OK\n";
  return 0;
}
