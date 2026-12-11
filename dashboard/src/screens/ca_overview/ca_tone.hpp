#pragma once

// Maps a CA screen Tone to a colour of the active theme (core/theme.hpp). MainWindow sets
// the "theme_id" property on the window; a widget outside it (tests, screenshots) can set
// the same property on its own top-level widget. Header-only Qt.

#include <QColor>
#include <QLabel>
#include <QTableWidgetItem>
#include <QVariant>
#include <QWidget>

#include <string>

#include "core/theme.hpp"
#include "screens/ca_overview/ca_common.hpp"

namespace rp::dashboard::ca_overview_ops {

inline const rp::dashboard::ThemePalette& active_palette(const QWidget* widget) {
  std::string id;
  for (const QWidget* w = widget; w; w = w->parentWidget()) {
    const QVariant value = w->property("theme_id");
    if (value.isValid() && !value.toString().isEmpty()) {
      id = value.toString().toStdString();
      break;
    }
  }
  return rp::dashboard::palette_for(id.empty() ? "velvet" : id);
}

// An invalid QColor for Tone::kNormal: keep the stylesheet's text colour.
inline QColor tone_color(const QWidget* widget, Tone tone) {
  const auto& p = active_palette(widget);
  switch (tone) {
    case Tone::kOk:
      return QColor(p.ok);
    case Tone::kWarn:
      return QColor(p.warn);
    case Tone::kError:
      return QColor(p.error);
    case Tone::kMuted:
      return QColor(p.text_muted);
    case Tone::kNormal:
      break;
  }
  return {};
}

inline void set_item_tone(QTableWidgetItem* item, const QWidget* widget, Tone tone) {
  const QColor color = tone_color(widget, tone);
  if (color.isValid()) item->setForeground(color);
}

inline void set_label_tone(QLabel* label, Tone tone) {
  const QColor color = tone_color(label, tone);
  label->setStyleSheet(color.isValid()
                           ? QStringLiteral("color: %1; background: transparent;").arg(color.name())
                           : QString());
}

}  // namespace rp::dashboard::ca_overview_ops
