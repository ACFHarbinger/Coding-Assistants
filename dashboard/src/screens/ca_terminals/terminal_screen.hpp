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
#include <string>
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
  Rgb fg, bg;             // resolved through libvterm's palette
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

  void key(Key key, int mods = 0);
  void unichar(char32_t c, int mods = 0);
  void paste(const std::string& utf8);  // bracketed when the program asked for it

  // True once since the screen last changed (the widget repaints then).
  bool take_dirty();

  // libvterm callbacks (C linkage trampolines call these).
  void on_damage();
  void on_cursor(int row, int col, bool visible);
  void on_title_fragment(const std::string& part, bool initial, bool final);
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
  std::string title_;
  std::string title_buffer_;
  bool dirty_ = true;
};

std::string utf8(const std::u32string& text);
std::u32string utf32(const std::string& utf8_text);

}  // namespace rp::dashboard::ca_terminals
