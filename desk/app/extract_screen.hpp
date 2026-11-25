#pragma once

#include <QPointer>
#include <QString>
#include <QWidget>

#include "desk/core/screen.h"
#include "desk/screens/extract/export/export_panel.hpp"
#include "desk/screens/extract/gallery/gallery_panel.hpp"
#include "desk/screens/extract/options/options_panel.hpp"
#include "desk/screens/extract/player/extract_player_widget.hpp"
#include "desk/screens/extract/queue/queue_panel.hpp"
#include "desk/screens/extract/recents/recents_panel.hpp"

class QLineEdit;
class QTabWidget;

namespace rp::desk {

// Integrated native Extract screen (#221) implementing `rp::desk::Screen`:
// pairs `#217` ExtractPlayerWidget (libmpv OpenGL, multi-video tabs, scrub bar,
// frame step, A/B loop, shortcuts) on the left with `#218` Extract side panels
// (Options, Export, Queue, Recents, Gallery + Lightbox) on the right.
// Keeps loaded video and tab state alive across screen switches.
class ExtractScreen final : public Screen {
 public:
  explicit ExtractScreen(QWidget* parent = nullptr);
  ~ExtractScreen() override;

  ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return root_.data(); }
  void attach(const ScreenContext& ctx) override;
  void on_activated(const NavigationRequest& request) override;
  void on_deactivated() override;

  void open_video(const QString& path, bool start_paused = true);
  void open_folder(const QString& dir_path);

  extract::ExtractPlayerWidget* player() const { return player_; }
  extract::ExtractOptionsPanel* options_panel() const { return options_; }
  extract::ExtractExportPanel* export_panel() const { return export_; }
  extract::ExtractQueuePanel* queue_panel() const { return queue_; }
  extract::ExtractRecentsPanel* recents_panel() const { return recents_; }
  extract::ExtractGalleryPanel* gallery_panel() const { return gallery_; }

 private:
  void wire_panels();
  void sync_range_and_cuts_to_side();
  void post_json_raw(const QString& path,
                     const QString& raw_json,
                     const QString& ok_prefix,
                     std::function<void(const QByteArray&)> on_ok = {});

  QPointer<QWidget> root_;
  ScreenContext ctx_{};

  QLineEdit* source_edit_ = nullptr;
  QTabWidget* side_tabs_ = nullptr;
  extract::ExtractPlayerWidget* player_ = nullptr;
  extract::ExtractOptionsPanel* options_ = nullptr;
  extract::ExtractExportPanel* export_ = nullptr;
  extract::ExtractQueuePanel* queue_ = nullptr;
  extract::ExtractRecentsPanel* recents_ = nullptr;
  extract::ExtractGalleryPanel* gallery_ = nullptr;
};

}  // namespace rp::desk
