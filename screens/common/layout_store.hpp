#pragma once

// Shared QSettings layout persistence helper (#258).
// Centralizes window geometry/state, last route, splitter sizes, and per-screen
// filter/sort persistence using the canonical Qt-free keys in layout_keys.hpp.

#include <QList>
#include <QSettings>
#include <QString>
#include <QStringList>

#include <memory>
#include <optional>
#include <string>
#include <string_view>

#include "dashboard/core/layout_keys.hpp"
#include "dashboard/core/screen.h"

class QMainWindow;
class QSplitter;

namespace rp::dashboard::common {

class LayoutStore {
 public:
  // Optional INI backing file scoped to $ROGUE_PLAY_DATA/dashboard/layout.ini
  // so sandboxes and tests never touch the user's real QSettings file.
  // Passing an empty string reverts to standard user-scoped QSettings.
  static void set_backing_file(const QString& ini_path);
  static QString backing_file();
  static QString backing_file_for_data_root(const std::string& data_root);
  static std::unique_ptr<QSettings> make_settings();

  // Removes the entire persisted "layout" group (geometry, state, last route,
  // splitters, and all screen filter/sort choices).
  static void clear_all();

  // Main window geometry & state (QMainWindow::saveGeometry / saveState).
  static void save_window(const QMainWindow* window);
  static bool restore_window(QMainWindow* window);

  // Last open screen + safe route arguments.
  static void save_last_route(const rp::dashboard::NavigationRequest& req);
  static std::optional<rp::dashboard::NavigationRequest> load_last_route();

  // Sidebar nav filter.
  static void save_nav_filter(const QString& query);
  static QString load_nav_filter();

  // Splitter sizes via QSplitter::saveState / restoreState.
  static void save_splitter(std::string_view screen_id,
                            std::string_view name,
                            const QSplitter* splitter);
  static bool restore_splitter(std::string_view screen_id,
                               std::string_view name,
                               QSplitter* splitter);
  // Restores saved state if present (else applies default_sizes) and connects
  // QSplitter::splitterMoved to persist future drags automatically.
  static void bind_splitter(std::string_view screen_id,
                            std::string_view name,
                            QSplitter* splitter,
                            const QList<int>& default_sizes = {});

  // Per-screen filter values.
  static void save_filter_string(std::string_view screen_id,
                                 std::string_view name,
                                 const QString& value);
  static QString load_filter_string(std::string_view screen_id,
                                    std::string_view name,
                                    const QString& fallback = {});

  static void save_filter_bool(std::string_view screen_id, std::string_view name, bool value);
  static bool load_filter_bool(std::string_view screen_id,
                               std::string_view name,
                               bool fallback = false);

  static void save_filter_int(std::string_view screen_id, std::string_view name, int value);
  static int load_filter_int(std::string_view screen_id, std::string_view name, int fallback = 0);

  static void save_filter_list(std::string_view screen_id,
                               std::string_view name,
                               const QStringList& values);
  static QStringList load_filter_list(std::string_view screen_id,
                                      std::string_view name,
                                      const QStringList& fallback = {});

  // Per-screen sort choices.
  static void save_sort_string(std::string_view screen_id,
                               std::string_view name,
                               const QString& value);
  static QString load_sort_string(std::string_view screen_id,
                                  std::string_view name,
                                  const QString& fallback = {});

  static void save_sort_int(std::string_view screen_id, std::string_view name, int value);
  static int load_sort_int(std::string_view screen_id, std::string_view name, int fallback = 0);
};

}  // namespace rp::dashboard::common
