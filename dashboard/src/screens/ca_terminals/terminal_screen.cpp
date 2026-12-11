#include "terminal_screen.hpp"

#ifdef CA_TERMINALS_HAS_VTERM
#include <vterm.h>
#endif

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdlib>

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
  } else if (prop == VTERM_PROP_MOUSE) {
    self(user)->on_mouse_mode(val->number != VTERM_PROP_MOUSE_NONE);
  } else if (prop == VTERM_PROP_ALTSCREEN) {
    self(user)->on_alt_screen(val->boolean != 0);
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
  // The index before it becomes RGB: the view maps the 16 ANSI colours per theme at paint time.
  if (VTERM_COLOR_IS_INDEXED(&vc.fg) && vc.fg.indexed.idx < 16) c.fg_index = vc.fg.indexed.idx;
  if (VTERM_COLOR_IS_INDEXED(&vc.bg) && vc.bg.indexed.idx < 16) c.bg_index = vc.bg.indexed.idx;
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

void TerminalScreen::feed(const std::string& bytes) {
  DecModes modes{mouse_reporting_, alt_screen_};
  apply_dec_private_modes(bytes, modes);
  mouse_reporting_ = modes.mouse;
  alt_screen_ = modes.alt;
}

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

void TerminalScreen::wheel_report(bool up, int row, int col, int mods) {
  if (!mouse_reporting_) return;
  const auto mod = static_cast<VTermModifier>(mods & VTERM_ALL_MODS_MASK);
  vterm_mouse_move(vt_, std::clamp(row, 0, rows_ - 1), std::clamp(col, 0, cols_ - 1), mod);
  vterm_mouse_button(vt_, up ? 4 : 5, true, mod);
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

void TerminalScreen::wheel_report(bool, int, int, int) {}  // no encoder: the view sends arrows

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
      // An ANSI colour goes back as its index, so a line popped back on resize still maps per theme.
      if (c.fg_index >= 0) {
        vterm_color_indexed(&vc.fg, static_cast<uint8_t>(c.fg_index));
      } else {
        vterm_color_rgb(&vc.fg, c.fg.r, c.fg.g, c.fg.b);
      }
      if (c.bg_index >= 0) {
        vterm_color_indexed(&vc.bg, static_cast<uint8_t>(c.bg_index));
      } else {
        vterm_color_rgb(&vc.bg, c.bg.r, c.bg.g, c.bg.b);
      }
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

// ---- the 16 ANSI colours per theme ----------------------------------------------------------

namespace {

// Indexes 0-7 then 8-15 (bright), tuned per theme; ca_terminals_core_tests checks every one
// against core/theme.hpp's bg_input for that theme.
const char* const kVelvetAnsi[16] = {
    "#8f837b", "#ef6f62", "#6fcf7f", "#e8c25a", "#7aa2f0", "#d68ad8", "#5fc6c6", "#d9cbbd",
    "#a89a8e", "#ff8f80", "#8fe39c", "#ffd97a", "#9cbcff", "#eaa6ec", "#84dede", "#f7ede2"};
const char* const kObsidianAnsi[16] = {
    "#7f8aa0", "#f0707e", "#5fd38f", "#e6c45c", "#6f9cf5", "#c98af7", "#4fc9d6", "#cdd5e3",
    "#9ea9bd", "#ff8c98", "#85e6ab", "#ffd97a", "#93b6ff", "#dcabff", "#7adbe6", "#f2f5fa"};
// A light background: "white" and "bright white" are dark warm greys so they stay readable.
const char* const kParchmentAnsi[16] = {
    "#261911", "#b3261e", "#176b35", "#7a5600", "#2f55b0", "#9b2f9b", "#0d6670", "#5f5348",
    "#6b5d50", "#b83c2c", "#1e7d44", "#946800", "#3d62c4", "#a3369f", "#127a85", "#4a3f36"};

AnsiPalette make_palette(const char* const (&hex)[16]) {
  AnsiPalette p;
  for (int i = 0; i < 16; ++i) p.colors[i] = parse_hex_rgb(hex[i]);
  return p;
}

int hex_digit(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

double channel(uint8_t v) {
  const double c = v / 255.0;
  return c <= 0.04045 ? c / 12.92 : std::pow((c + 0.055) / 1.055, 2.4);
}

}  // namespace

Rgb parse_hex_rgb(const std::string& hex) {
  const std::string h = !hex.empty() && hex.front() == '#' ? hex.substr(1) : hex;
  if (h.size() != 6) return {};
  uint8_t out[3];
  for (int i = 0; i < 3; ++i) {
    const int hi = hex_digit(h[static_cast<std::size_t>(2 * i)]);
    const int lo = hex_digit(h[static_cast<std::size_t>(2 * i + 1)]);
    if (hi < 0 || lo < 0) return {};
    out[i] = static_cast<uint8_t>(hi * 16 + lo);
  }
  return {out[0], out[1], out[2]};
}

const AnsiPalette& ansi_palette_for(std::string_view theme_id) {
  static const AnsiPalette velvet = make_palette(kVelvetAnsi);
  static const AnsiPalette obsidian = make_palette(kObsidianAnsi);
  static const AnsiPalette parchment = make_palette(kParchmentAnsi);
  if (theme_id == "obsidian") return obsidian;
  if (theme_id == "parchment") return parchment;
  return velvet;
}

double relative_luminance(const Rgb& c) {
  return 0.2126 * channel(c.r) + 0.7152 * channel(c.g) + 0.0722 * channel(c.b);
}

double contrast_ratio(const Rgb& a, const Rgb& b) {
  const double la = relative_luminance(a);
  const double lb = relative_luminance(b);
  return (std::max(la, lb) + 0.05) / (std::min(la, lb) + 0.05);
}

std::optional<Rgb> cell_foreground(const Cell& cell, const AnsiPalette& palette) {
  if (cell.default_fg) return std::nullopt;
  if (cell.default_bg && cell.fg_index >= 0 && cell.fg_index < 16) return palette.colors[cell.fg_index];
  return cell.fg;
}

// ---- the mouse wheel ----------------------------------------------------------------------

WheelAction wheel_action(const WheelInput& in) {
  if (!in.focused) return WheelAction::kIgnore;
  // Grok's Ratatui viewport honours arrow keys even when it ignores mouse CSI (React's note).
  if (in.session_id.rfind("harness-terminal:grok:", 0) == 0) return WheelAction::kArrowKeys;
  if (in.mouse_reporting) return in.can_report_mouse ? WheelAction::kMouseReport : WheelAction::kArrowKeys;
  if (in.alt_screen) return WheelAction::kArrowKeys;
  return WheelAction::kScrollback;
}

int wheel_delta_y(int angle_delta_y) {
  return static_cast<int>(std::lround(-angle_delta_y * 100.0 / 120.0));
}

int wheel_steps(int delta_y) {
  const long steps = std::lround(std::abs(delta_y) / 30.0);
  return static_cast<int>(std::clamp<long>(steps == 0 ? 1 : steps, 1, 12));
}

std::string wheel_arrow_bytes(int delta_y) {
  const std::string one = delta_y < 0 ? "\x1b[A" : "\x1b[B";
  std::string out;
  for (int i = 0; i < wheel_steps(delta_y); ++i) out += one;
  return out;
}

int wheel_notches(int angle_delta_y) {
  return std::clamp(std::abs(angle_delta_y) / 120, 1, 12);
}

int wheel_scroll_lines(int angle_delta_y) { return angle_delta_y / 40; }

void apply_dec_private_modes(const std::string& chunk, DecModes& modes) {
  // CSI ? <digits and ;> h|l, as React's /\x1b\[\?([\d;]+)([hl])/g.
  for (std::size_t i = 0; (i = chunk.find("\x1b[?", i)) != std::string::npos;) {
    std::size_t j = i + 3;
    while (j < chunk.size() && (std::isdigit(static_cast<unsigned char>(chunk[j])) || chunk[j] == ';')) ++j;
    if (j == i + 3 || j >= chunk.size() || (chunk[j] != 'h' && chunk[j] != 'l')) {
      i += 3;
      continue;
    }
    const bool on = chunk[j] == 'h';
    std::size_t start = i + 3;
    while (start <= j) {
      std::size_t end = chunk.find(';', start);
      if (end == std::string::npos || end > j) end = j;
      const std::string mode = chunk.substr(start, end - start);
      if (mode == "1000" || mode == "1002" || mode == "1003" || mode == "1006" || mode == "1015" ||
          mode == "1016") {
        modes.mouse = on;
      }
      if (mode == "1049" || mode == "1047" || mode == "47") modes.alt = on;
      start = end + 1;
    }
    i = j + 1;
  }
}

}  // namespace rp::dashboard::ca_terminals
