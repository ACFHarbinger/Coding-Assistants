#pragma once

// The terminal emulator of the ca-terminals screen (plan D4): a Qt-free wrapper over libvterm
// (MIT). PTY bytes go in through feed(); the widget paints cells(); keys go out through the
// output callback, which the widget writes to the PTY. libvterm answers terminal queries
// (cursor position, device attributes) through that same callback, so it must be wired.
//
// libvterm was chosen over qtermwidget: qtermwidget is mainly GPL-2+, which would keep the
// dashboard off Rogue Play's commercial track (plan §10), and it brings its own PTY, which
// would bypass the pty.rs port in pty_session.hpp.

#include <cstddef>
#include <cstdint>
#include <deque>
#include <functional>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

struct VTerm;
struct VTermScreen;

namespace rp::dashboard::ca_terminals {

struct Rgb {
  uint8_t r = 0, g = 0, b = 0;
  bool operator==(const Rgb& o) const { return r == o.r && g == o.g && b == o.b; }
};

struct Cell {
  std::u32string chars;   // empty for a blank cell
  int width = 1;          // 2 for a wide glyph; the next cell is then a 0-width continuation
  Rgb fg, bg;             // resolved through libvterm's stock palette
  int fg_index = -1;      // 0..15 for one of the 16 ANSI colours (SGR 30-37, 90-97), else -1
  int bg_index = -1;      // the same for the background (SGR 40-47, 100-107)
  bool default_fg = true;  // paint with the theme's text colour instead of `fg`
  bool default_bg = true;  // paint with the theme's background instead of `bg`
  bool bold = false, italic = false, underline = false, reverse = false, strike = false;
};

enum class Key {
  kEnter, kTab, kBackspace, kEscape, kUp, kDown, kLeft, kRight, kInsert, kDelete, kHome, kEnd,
  kPageUp, kPageDown, kF1, kF2, kF3, kF4, kF5, kF6, kF7, kF8, kF9, kF10, kF11, kF12,
};

// Modifier bits, as libvterm numbers them.
inline constexpr int kModShift = 0x01;
inline constexpr int kModAlt = 0x02;
inline constexpr int kModCtrl = 0x04;

// What a pane shows when the dashboard was built without libvterm (CA_TERMINALS_HAS_VTERM unset).
inline constexpr const char* kNoTerminalEmulator =
    "This dashboard was built without libvterm (apt libvterm-dev), so terminal output cannot be shown.";

class TerminalScreen {
 public:
  // False when built without libvterm: feed() is ignored and the screen shows kNoTerminalEmulator.
  static bool emulates();

  TerminalScreen(int rows, int cols, std::size_t scrollback_lines = 2000);
  ~TerminalScreen();
  TerminalScreen(const TerminalScreen&) = delete;
  TerminalScreen& operator=(const TerminalScreen&) = delete;

  // Bytes the terminal sends back to the program: typed keys and replies to queries.
  void set_output(std::function<void(const std::string&)> output) { output_ = std::move(output); }

  void feed(const std::string& bytes);
  void resize(int rows, int cols);
  int rows() const { return rows_; }
  int cols() const { return cols_; }

  // A visible cell; row 0 is the top of the screen.
  Cell cell(int row, int col) const;
  // A scrollback line; 0 is the newest (just above the screen).
  const std::vector<Cell>& scrollback_line(std::size_t index) const { return scrollback_[index]; }
  std::size_t scrollback_size() const { return scrollback_.size(); }

  std::string row_text(int row) const;  // UTF-8, trailing blanks trimmed
  std::string text() const;             // every visible row, "\n"-joined, trailing blank rows dropped

  int cursor_row() const { return cursor_row_; }
  int cursor_col() const { return cursor_col_; }
  bool cursor_visible() const { return cursor_visible_; }
  const std::string& title() const { return title_; }

  // What the program asked for: mouse reporting (DECSET 1000/1002/1003) and the alternate
  // screen (1047/1049/47). Without libvterm they come from apply_dec_private_modes().
  bool mouse_reporting() const { return mouse_reporting_; }
  bool alt_screen() const { return alt_screen_; }
  // One wheel notch as a mouse report at (row, col): button 4 (up) or 5 (down), encoded the
  // way the program asked (X10, UTF-8, SGR 1006 or urxvt 1015). Sends nothing while mouse
  // reporting is off or without libvterm.
  void wheel_report(bool up, int row, int col, int mods = 0);

  void key(Key key, int mods = 0);
  void unichar(char32_t c, int mods = 0);
  void paste(const std::string& utf8);  // bracketed when the program asked for it

  // True once since the screen last changed (the widget repaints then).
  bool take_dirty();

  // libvterm callbacks (C linkage trampolines call these).
  void on_damage();
  void on_cursor(int row, int col, bool visible);
  void on_title_fragment(const std::string& part, bool initial, bool final);
  void on_mouse_mode(bool reporting) { mouse_reporting_ = reporting; }
  void on_alt_screen(bool on) { alt_screen_ = on; }
  void on_pushline(int cols, const void* cells);
  bool on_popline(int cols, void* cells);
  void on_output(const char* s, std::size_t len);

 private:
  Cell convert(const void* vterm_cell) const;

  VTerm* vt_ = nullptr;
  VTermScreen* screen_ = nullptr;
  int rows_;
  int cols_;
  std::size_t scrollback_cap_;
  std::deque<std::vector<Cell>> scrollback_;
  std::function<void(const std::string&)> output_;
  int cursor_row_ = 0;
  int cursor_col_ = 0;
  bool cursor_visible_ = true;
  bool mouse_reporting_ = false;
  bool alt_screen_ = false;
  std::string title_;
  std::string title_buffer_;
  bool dirty_ = true;
};

std::string utf8(const std::u32string& text);
std::u32string utf32(const std::string& utf8_text);

// ---- the 16 ANSI colours per theme ----------------------------------------------------------
// libvterm's stock palette is unreadable on light themes (SGR 93 on Parchment's #fcf8f2 is
// 1.01:1). Each theme maps the 16 colours so every one has a WCAG contrast of at least
// kMinAnsiContrast against that theme's terminal background (core/theme.hpp's bg_input).
// Rule: an indexed foreground on the default background paints with the theme colour; a cell
// with its own background keeps libvterm's stock colours for both, as the program chose that
// pair (black on cyan, white on blue).

inline constexpr double kMinAnsiContrast = 4.5;

struct AnsiPalette {
  Rgb colors[16];
};

// "velvet", "obsidian" or "parchment"; anything else is Velvet (core/theme.hpp's default).
const AnsiPalette& ansi_palette_for(std::string_view theme_id);
// "#rrggbb" (or "rrggbb"); black when it does not parse.
Rgb parse_hex_rgb(const std::string& hex);
// WCAG 2 relative luminance and contrast ratio (1..21).
double relative_luminance(const Rgb& c);
double contrast_ratio(const Rgb& a, const Rgb& b);

// The colour a cell's text is painted in (before reverse video), or nullopt for the theme's
// text colour.
std::optional<Rgb> cell_foreground(const Cell& cell, const AnsiPalette& palette);

// ---- the mouse wheel (React EmbeddedTerminal.tsx attachCustomWheelEventHandler) ---------
// A focused pane gives the wheel to the program when it is Grok (its fullscreen TUI), when
// the program turned mouse reporting on, or on the alternate screen; otherwise the wheel
// scrolls the local scrollback. An unfocused pane does nothing (React returns false).

enum class WheelAction { kIgnore, kScrollback, kArrowKeys, kMouseReport };

struct WheelInput {
  bool focused = false;
  std::string session_id;
  bool mouse_reporting = false;
  bool alt_screen = false;
  bool can_report_mouse = false;  // libvterm is there to encode the report
};

WheelAction wheel_action(const WheelInput& input);
// React's deltaY in pixels from Qt's angleDelta().y() (120 per notch, positive = up): a notch
// is about 100 px, and down is positive.
int wheel_delta_y(int angle_delta_y);
// React's wheelToPtyData: round(|deltaY| / 30) arrow keys, 1..12, ESC[A up and ESC[B down.
int wheel_steps(int delta_y);
std::string wheel_arrow_bytes(int delta_y);
// Mouse reports per wheel event: one per notch, 1..12.
int wheel_notches(int angle_delta_y);
// Lines the local scrollback moves for one wheel event (positive = back in history).
int wheel_scroll_lines(int angle_delta_y);

// React's applyDecPrivateModes: CSI ? <modes> h|l in a chunk of output. Used when the
// dashboard is built without libvterm (libvterm reports the modes itself).
struct DecModes {
  bool mouse = false;
  bool alt = false;
};
void apply_dec_private_modes(const std::string& chunk, DecModes& modes);

}  // namespace rp::dashboard::ca_terminals
