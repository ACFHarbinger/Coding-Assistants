#include "terminal_screen.hpp"

#ifdef CA_TERMINALS_HAS_VTERM
#include <vterm.h>
#endif

#include <algorithm>

namespace rp::dashboard::ca_terminals {

#ifdef CA_TERMINALS_HAS_VTERM
namespace {

TerminalScreen* self(void* user) { return static_cast<TerminalScreen*>(user); }

int cb_damage(VTermRect, void* user) {
  self(user)->on_damage();
  return 1;
}
int cb_moverect(VTermRect, VTermRect, void* user) {
  self(user)->on_damage();
  return 1;
}
int cb_movecursor(VTermPos pos, VTermPos, int visible, void* user) {
  self(user)->on_cursor(pos.row, pos.col, visible != 0);
  return 1;
}

int cb_settermprop(VTermProp prop, VTermValue* val, void* user) {
  if (prop == VTERM_PROP_TITLE) {  // libvterm 0.3 hands the title over in fragments
    self(user)->on_title_fragment(std::string(val->string.str, val->string.len),
                                  val->string.initial, val->string.final);
  }
  self(user)->on_damage();
  return 1;
}
int cb_bell(void*) { return 1; }
int cb_resize(int, int, void* user) {
  self(user)->on_damage();
  return 1;
}
int cb_pushline(int cols, const VTermScreenCell* cells, void* user) {
  self(user)->on_pushline(cols, cells);
  return 1;
}
int cb_popline(int cols, VTermScreenCell* cells, void* user) {
  return self(user)->on_popline(cols, cells) ? 1 : 0;
}
int cb_sb_clear(void*) { return 1; }

const VTermScreenCallbacks kCallbacks = {
    cb_damage, cb_moverect, cb_movecursor, cb_settermprop, cb_bell, cb_resize,
    cb_pushline, cb_popline, cb_sb_clear,
};

void output_trampoline(const char* s, size_t len, void* user) { self(user)->on_output(s, len); }

VTermKey to_vterm(Key key) {
  switch (key) {
    case Key::kEnter: return VTERM_KEY_ENTER;
    case Key::kTab: return VTERM_KEY_TAB;
    case Key::kBackspace: return VTERM_KEY_BACKSPACE;
    case Key::kEscape: return VTERM_KEY_ESCAPE;
    case Key::kUp: return VTERM_KEY_UP;
    case Key::kDown: return VTERM_KEY_DOWN;
    case Key::kLeft: return VTERM_KEY_LEFT;
    case Key::kRight: return VTERM_KEY_RIGHT;
    case Key::kInsert: return VTERM_KEY_INS;
    case Key::kDelete: return VTERM_KEY_DEL;
    case Key::kHome: return VTERM_KEY_HOME;
    case Key::kEnd: return VTERM_KEY_END;
    case Key::kPageUp: return VTERM_KEY_PAGEUP;
    case Key::kPageDown: return VTERM_KEY_PAGEDOWN;
    default:
      return static_cast<VTermKey>(VTERM_KEY_FUNCTION(1 + static_cast<int>(key) -
                                                     static_cast<int>(Key::kF1)));
  }
}

}  // namespace
#endif

std::string utf8(const std::u32string& text) {
  std::string out;
  for (char32_t c : text) {
    if (c < 0x80) {
      out += static_cast<char>(c);
    } else if (c < 0x800) {
      out += static_cast<char>(0xC0 | (c >> 6));
      out += static_cast<char>(0x80 | (c & 0x3F));
    } else if (c < 0x10000) {
      out += static_cast<char>(0xE0 | (c >> 12));
      out += static_cast<char>(0x80 | ((c >> 6) & 0x3F));
      out += static_cast<char>(0x80 | (c & 0x3F));
    } else {
      out += static_cast<char>(0xF0 | (c >> 18));
      out += static_cast<char>(0x80 | ((c >> 12) & 0x3F));
      out += static_cast<char>(0x80 | ((c >> 6) & 0x3F));
      out += static_cast<char>(0x80 | (c & 0x3F));
    }
  }
  return out;
}

std::u32string utf32(const std::string& s) {
  std::u32string out;
  for (std::size_t i = 0; i < s.size();) {
    const auto b = static_cast<unsigned char>(s[i]);
    int len = b < 0x80 ? 1 : (b >> 5) == 6 ? 2 : (b >> 4) == 14 ? 3 : (b >> 3) == 30 ? 4 : 0;
    if (len == 0 || i + len > s.size()) {
      out += U'�';
      ++i;
      continue;
    }
    char32_t c = len == 1 ? b : len == 2 ? (b & 0x1F) : len == 3 ? (b & 0x0F) : (b & 0x07);
    for (int k = 1; k < len; ++k) c = (c << 6) | (static_cast<unsigned char>(s[i + k]) & 0x3F);
    out += c;
    i += static_cast<std::size_t>(len);
  }
  return out;
}

#ifdef CA_TERMINALS_HAS_VTERM
bool TerminalScreen::emulates() { return true; }

TerminalScreen::TerminalScreen(int rows, int cols, std::size_t scrollback_lines)
    : rows_(std::max(1, rows)), cols_(std::max(1, cols)), scrollback_cap_(scrollback_lines) {
  vt_ = vterm_new(rows_, cols_);
  vterm_set_utf8(vt_, 1);
  vterm_output_set_callback(vt_, output_trampoline, this);
  screen_ = vterm_obtain_screen(vt_);
  vterm_screen_set_callbacks(screen_, &kCallbacks, this);
  vterm_screen_set_damage_merge(screen_, VTERM_DAMAGE_SCROLL);
  vterm_screen_enable_altscreen(screen_, 1);
  vterm_screen_enable_reflow(screen_, true);
  // As xterm does: bold text in one of the 8 base colours uses the bright variant.
  vterm_state_set_bold_highbright(vterm_obtain_state(vt_), 1);
  vterm_screen_reset(screen_, 1);
}

TerminalScreen::~TerminalScreen() { vterm_free(vt_); }

void TerminalScreen::feed(const std::string& bytes) {
  if (bytes.empty()) return;
  vterm_input_write(vt_, bytes.data(), bytes.size());
  vterm_screen_flush_damage(screen_);
}

void TerminalScreen::resize(int rows, int cols) {
  rows = std::max(1, rows);
  cols = std::max(1, cols);
  if (rows == rows_ && cols == cols_) return;
  rows_ = rows;
  cols_ = cols;
  vterm_set_size(vt_, rows, cols);
  vterm_screen_flush_damage(screen_);
  dirty_ = true;
}

Cell TerminalScreen::convert(const void* raw) const {
  VTermScreenCell vc = *static_cast<const VTermScreenCell*>(raw);
  Cell c;
  // The cell after a wide glyph holds (uint32_t)-1: it is covered, so it has no width.
  const bool covered = vc.chars[0] == static_cast<uint32_t>(-1);
  for (int i = 0; !covered && i < VTERM_MAX_CHARS_PER_CELL && vc.chars[i]; ++i) c.chars += vc.chars[i];
  c.width = covered ? 0 : vc.width;
  c.default_fg = VTERM_COLOR_IS_DEFAULT_FG(&vc.fg);
  c.default_bg = VTERM_COLOR_IS_DEFAULT_BG(&vc.bg);
  vterm_screen_convert_color_to_rgb(screen_, &vc.fg);
  vterm_screen_convert_color_to_rgb(screen_, &vc.bg);
  c.fg = {vc.fg.rgb.red, vc.fg.rgb.green, vc.fg.rgb.blue};
  c.bg = {vc.bg.rgb.red, vc.bg.rgb.green, vc.bg.rgb.blue};
  c.bold = vc.attrs.bold;
  c.italic = vc.attrs.italic;
  c.underline = vc.attrs.underline != 0;
  c.reverse = vc.attrs.reverse;
  c.strike = vc.attrs.strike;
  return c;
}

Cell TerminalScreen::cell(int row, int col) const {
  VTermScreenCell vc{};
  if (vterm_screen_get_cell(screen_, VTermPos{row, col}, &vc) == 0) return Cell{};
  return convert(&vc);
}
#else
// Built without libvterm: the pane cannot interpret what the program prints, so it shows
// kNoTerminalEmulator instead. Typed text and keys still reach the PTY as plain bytes.
bool TerminalScreen::emulates() { return false; }

TerminalScreen::TerminalScreen(int rows, int cols, std::size_t scrollback_lines)
    : rows_(std::max(1, rows)), cols_(std::max(1, cols)), scrollback_cap_(scrollback_lines) {
  cursor_visible_ = false;
}

TerminalScreen::~TerminalScreen() = default;

void TerminalScreen::feed(const std::string&) {}

void TerminalScreen::resize(int rows, int cols) {
  rows_ = std::max(1, rows);
  cols_ = std::max(1, cols);
  dirty_ = true;
}

Cell TerminalScreen::convert(const void*) const { return Cell{}; }

Cell TerminalScreen::cell(int row, int col) const {
  static const std::u32string notice = utf32(kNoTerminalEmulator);
  const std::size_t at = static_cast<std::size_t>(row) * static_cast<std::size_t>(cols_) +
                         static_cast<std::size_t>(col);
  Cell c;
  if (row >= 0 && col >= 0 && col < cols_ && at < notice.size()) c.chars = notice.substr(at, 1);
  return c;
}
#endif

std::string TerminalScreen::row_text(int row) const {
  std::u32string line;
  for (int col = 0; col < cols_; ++col) {
    const Cell c = cell(row, col);
    if (c.width == 0) continue;
    line += c.chars.empty() ? std::u32string(U" ") : c.chars;
  }
  while (!line.empty() && line.back() == U' ') line.pop_back();
  return utf8(line);
}

std::string TerminalScreen::text() const {
  std::vector<std::string> lines;
  for (int row = 0; row < rows_; ++row) lines.push_back(row_text(row));
  while (!lines.empty() && lines.back().empty()) lines.pop_back();
  std::string out;
  for (std::size_t i = 0; i < lines.size(); ++i) out += (i ? "\n" : "") + lines[i];
  return out;
}

#ifdef CA_TERMINALS_HAS_VTERM
void TerminalScreen::key(Key key, int mods) {
  vterm_keyboard_key(vt_, to_vterm(key), static_cast<VTermModifier>(mods & VTERM_ALL_MODS_MASK));
}

void TerminalScreen::unichar(char32_t c, int mods) {
  vterm_keyboard_unichar(vt_, static_cast<uint32_t>(c),
                         static_cast<VTermModifier>(mods & VTERM_ALL_MODS_MASK));
}

void TerminalScreen::paste(const std::string& text) {
  vterm_keyboard_start_paste(vt_);
  for (char32_t c : utf32(text)) {
    if (c == U'\n') c = U'\r';
    vterm_keyboard_unichar(vt_, static_cast<uint32_t>(c), VTERM_MOD_NONE);
  }
  vterm_keyboard_end_paste(vt_);
}
#else
void TerminalScreen::key(Key key, int) {
  static const char* const kBytes[] = {"\r", "\t", "\x7f", "\x1b", "\x1b[A", "\x1b[B", "\x1b[D", "\x1b[C",
                                       "\x1b[2~", "\x1b[3~", "\x1b[H", "\x1b[F", "\x1b[5~", "\x1b[6~"};
  const auto index = static_cast<std::size_t>(key);
  if (index < sizeof(kBytes) / sizeof(kBytes[0])) on_output(kBytes[index], std::char_traits<char>::length(kBytes[index]));
}

void TerminalScreen::unichar(char32_t c, int mods) {
  if ((mods & kModCtrl) && c >= U'@' && c <= U'~') c &= 0x1F;
  const std::string bytes = utf8(std::u32string(1, c));
  on_output(bytes.data(), bytes.size());
}

void TerminalScreen::paste(const std::string& text) {
  std::string bytes = text;
  std::replace(bytes.begin(), bytes.end(), '\n', '\r');
  on_output(bytes.data(), bytes.size());
}
#endif

bool TerminalScreen::take_dirty() {
  const bool was = dirty_;
  dirty_ = false;
  return was;
}

void TerminalScreen::on_damage() { dirty_ = true; }

void TerminalScreen::on_cursor(int row, int col, bool visible) {
  cursor_row_ = row;
  cursor_col_ = col;
  cursor_visible_ = visible;
  dirty_ = true;
}

void TerminalScreen::on_title_fragment(const std::string& part, bool initial, bool final) {
  if (initial) title_buffer_.clear();
  title_buffer_ += part;
  if (final) title_ = title_buffer_;
}

#ifdef CA_TERMINALS_HAS_VTERM
void TerminalScreen::on_pushline(int cols, const void* raw) {
  if (scrollback_cap_ == 0) return;
  const auto* cells = static_cast<const VTermScreenCell*>(raw);
  std::vector<Cell> line;
  line.reserve(static_cast<std::size_t>(cols));
  for (int i = 0; i < cols; ++i) line.push_back(convert(&cells[i]));
  scrollback_.push_front(std::move(line));
  if (scrollback_.size() > scrollback_cap_) scrollback_.pop_back();
  dirty_ = true;
}

bool TerminalScreen::on_popline(int cols, void* raw) {
  if (scrollback_.empty()) return false;
  auto* cells = static_cast<VTermScreenCell*>(raw);
  const std::vector<Cell>& line = scrollback_.front();
  for (int i = 0; i < cols; ++i) {
    VTermScreenCell vc{};
    vc.width = 1;
    vterm_color_rgb(&vc.fg, 0, 0, 0);
    vterm_color_rgb(&vc.bg, 0, 0, 0);
    vc.fg.type |= VTERM_COLOR_DEFAULT_FG;
    vc.bg.type |= VTERM_COLOR_DEFAULT_BG;
    if (static_cast<std::size_t>(i) < line.size()) {
      const Cell& c = line[static_cast<std::size_t>(i)];
      for (std::size_t k = 0; k < c.chars.size() && k < VTERM_MAX_CHARS_PER_CELL; ++k) {
        vc.chars[k] = static_cast<uint32_t>(c.chars[k]);
      }
      vc.width = static_cast<char>(c.width == 0 ? 1 : c.width);
      if (c.width == 0) vc.chars[0] = static_cast<uint32_t>(-1);  // covered by a wide glyph
      vterm_color_rgb(&vc.fg, c.fg.r, c.fg.g, c.fg.b);
      vterm_color_rgb(&vc.bg, c.bg.r, c.bg.g, c.bg.b);
      if (c.default_fg) vc.fg.type |= VTERM_COLOR_DEFAULT_FG;
      if (c.default_bg) vc.bg.type |= VTERM_COLOR_DEFAULT_BG;
      vc.attrs.bold = c.bold;
      vc.attrs.italic = c.italic;
      vc.attrs.underline = c.underline ? 1 : 0;
      vc.attrs.reverse = c.reverse;
      vc.attrs.strike = c.strike;
    }
    cells[i] = vc;
  }
  scrollback_.pop_front();
  dirty_ = true;
  return true;
}
#else
void TerminalScreen::on_pushline(int, const void*) {}
bool TerminalScreen::on_popline(int, void*) { return false; }
#endif

void TerminalScreen::on_output(const char* s, std::size_t len) {
  if (output_) output_(std::string(s, len));
}

}  // namespace rp::dashboard::ca_terminals
