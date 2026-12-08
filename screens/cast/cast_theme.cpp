#include "dashboard/screens/cast/cast_theme.hpp"

#include <QVariant>

#include <algorithm>
#include <cmath>
#include <array>

#include "dashboard/core/theme.hpp"

namespace rp::dashboard::cast {

Colors theme_colors(const QWidget* widget) {
  const QWidget* window = widget ? widget->window() : nullptr;
  const QString id = window ? window->property("theme_id").toString() : QString();
  const ThemePalette& p = palette_for(id.toStdString());
  Colors out;
  out.bg = QColor(p.bg);
  out.raised = QColor(p.bg_raised);
  out.surface = QColor(p.bg_input);
  out.border = QColor(p.border);
  out.text = QColor(p.text);
  out.muted = QColor(p.text_muted);
  out.accent = QColor(p.accent);
  out.ok = QColor(p.ok);
  out.warn = QColor(p.warn);
  out.error = QColor(p.error);
  out.info = QColor(p.info);
  out.dark = out.bg.lightness() < 128;
  return out;
}

QColor series_color(const Colors& colors, int slot) {
  static const std::array<const char*, 6> kDark = {"#338ced", "#e76624", "#00a888",
                                                   "#d28e05", "#e24d8b", "#0aac23"};
  static const std::array<const char*, 6> kLight = {"#257de0", "#f47230", "#00b894",
                                                    "#f2a600", "#ee7fac", "#008a17"};
  if (slot < 0 || slot >= static_cast<int>(kDark.size())) return colors.muted;
  return QColor((colors.dark ? kDark : kLight)[static_cast<size_t>(slot)]);
}

QColor ramp_color(const Colors& colors, double t) {
  const double k = std::clamp(t, 0.0, 1.0);
  auto mix = [k](int a, int b) { return static_cast<int>(std::lround(a + (b - a) * k)); };
  return QColor(mix(colors.surface.red(), colors.accent.red()),
                mix(colors.surface.green(), colors.accent.green()),
                mix(colors.surface.blue(), colors.accent.blue()));
}

QColor selection_tint(const Colors& colors) {
  QColor tint = colors.accent;
  tint.setAlpha(75);
  return tint;
}

}  // namespace rp::dashboard::cast
