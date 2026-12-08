#pragma once

// The dashboard theme as colours for painted widgets. The shell puts the theme id
// on its window ("theme_id"); without one the default theme applies.

#include <QColor>
#include <QWidget>

namespace rp::dashboard::cast {

struct Colors {
  QColor bg;
  QColor raised;
  QColor surface;  // the input background charts are drawn on
  QColor border;
  QColor text;
  QColor muted;
  QColor accent;
  QColor ok;
  QColor warn;
  QColor error;
  QColor info;
  bool dark = true;
};

Colors theme_colors(const QWidget* widget);

// Fixed categorical order (six card categories), stepped for light and dark surfaces.
// A seventh slot and beyond draw muted rather than inventing a hue.
QColor series_color(const Colors& colors, int slot);

// One-hue ramp from the chart surface to the accent, t in [0, 1].
QColor ramp_color(const Colors& colors, double t);

QColor selection_tint(const Colors& colors);

}  // namespace rp::dashboard::cast
