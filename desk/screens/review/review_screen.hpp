// Qt 6 Widgets layer for the native desk Review screen (#219).
// ReviewWidget is the drop-in widget (works standalone and under the #216 shell);
// ReviewScreen adapts it to rp::desk::Screen when desk/core/screen.h is present
// (same __has_include pattern as #218). Decision logic lives in review_model
// (Qt-free); this file only fetches, renders and posts.
#pragma once

#include "review_model.hpp"

#include <set>

#include <QWidget>

class QCheckBox;
class QComboBox;
class QGridLayout;
class QKeyEvent;
class QLabel;
class QLineEdit;
class QNetworkAccessManager;
class QNetworkReply;
class QPlainTextEdit;
class QPushButton;
class QScrollArea;
class QSlider;
class QStackedWidget;
class QToolButton;
class QTreeWidget;
class QTreeWidgetItem;

#if __has_include("desk/core/screen.h")
#include "desk/core/screen.h"
#define RP_DESK_HAS_CORE_SCREEN 1
#else
#define RP_DESK_HAS_CORE_SCREEN 0
#endif

namespace rp::desk::review {

class MetaPanelWidget;
class ClipPlayerWidget;

// Ports dashboard/src/screens/Review.tsx: library tabs, folder tree with lazy
// subfolder expansion, thumbnails grid, mark read / mark all read (buttons and
// right-click), keyboard review flow, verdict form (keep/maybe/reject + note +
// watched + score). Deferred to follow-ups: MetaPanel tag editing, GlbViewer 3D
// preview, embedded video playback (the Extract player lane owns mpv).
class ReviewWidget : public QWidget {
  Q_OBJECT

 public:
  explicit ReviewWidget(QWidget* parent = nullptr);

  void set_base_url(const QString& base_url);
  QString base_url() const { return base_url_; }

  // Deep-link entry (#/review?library=...&type=...&dir=...&paths=...&...).
  void apply_nav(const ReviewNav& nav);
  void apply_nav_string(const std::string& hash);

  // State accessors (also used by the offscreen GUI smoke test).
  Library current_library() const { return library_; }
  TypeFilter current_type_filter() const { return type_filter_; }
  std::string current_dir() const { return dir_; }
  int thumb_px() const { return thumb_px_; }
  const std::vector<GridItem>& filtered_items() const { return filtered_; }
  std::string open_key() const { return open_key_; }
  bool has_clip_player() const { return primary_clip_ != nullptr; }
  const std::string& compare_key() const { return compare_key_; }

 signals:
  void status_message(const QString& msg);

 protected:
  void keyPressEvent(QKeyEvent* event) override;

 private slots:
  void on_reload();
  void on_mark_folder_read();

 private:
  void build_ui();
  void refresh_all();      // roots + unreviewed + listing + verdicts + meta
  void refresh_listing();
  void rebuild_library_tabs();
  void rebuild_type_tabs();
  void rebuild_breadcrumbs();
  void rebuild_folder_tree();
  void rebuild_folder_tree_with(const std::vector<std::string>& dirs);
  void rebuild_grid();
  void rebuild_viewer();
  void rebuild_clip_area();       // embedded clip playback + blind compare (#224)
  void apply_filter_and_rebuild();
  void open_item(const std::string& key);
  void close_item();
  void step_open(int delta);
  void submit_verdict(const std::string& verdict);
  void submit_compare_verdict(const std::string& verdict);
  void sync_group_step(int delta_frames);
  void mark_seen_local(const GridItem& item);
  void post_seen(const GridItem& item);
  void post_mark_dir(const std::string& dir_rel, bool recursive, Library root);
  void get_json(const QString& path, std::function<void(const QString& body)> on_ok,
                std::function<void(const QString& error)> on_fail = {});
  void post_json(const QString& path, const std::string& body,
                 std::function<void(const QString& body)> on_ok,
                 std::function<void(const QString& error)> on_fail = {});
  void set_error(const QString& msg);
  void set_notice(const QString& msg);

  QString base_url_ = QStringLiteral("http://127.0.0.1:8877");
  QNetworkAccessManager* nam_ = nullptr;

  Library library_ = Library::Packs;
  TypeFilter type_filter_ = TypeFilter::All;
  std::string dir_;
  std::string query_;
  bool unreviewed_only_ = false;
  bool include_subfolders_ = false;
  int thumb_px_ = 185;
  int tick_ = 0;
  std::string open_key_;
  std::optional<double> zoom_;  // nullopt = fit
  std::vector<LinkedPath> linked_;
  std::vector<std::string> linked_worktrees_;

  std::vector<std::pair<std::string, bool>> roots_;
  UnreviewedCount unreviewed_;
  std::vector<GridItem> items_;
  std::vector<GridItem> filtered_;
  VerdictIndex verdicts_;
  std::map<std::string, MetaBadge> badges_;
  std::set<std::string> seen_local_;    // opened this session (web seenKeys)
  std::set<std::string> marking_seen_;  // in-flight /media/seen posts
  int listing_generation_ = 0;  // stale-response guard for async listings

  // Widgets (owned by layouts).
  QLabel* error_label_ = nullptr;
  QLabel* notice_label_ = nullptr;
  QLabel* count_label_ = nullptr;
  QWidget* library_tabs_ = nullptr;
  QWidget* type_tabs_ = nullptr;
  QTreeWidget* folder_tree_ = nullptr;
  QScrollArea* grid_scroll_ = nullptr;
  QGridLayout* grid_layout_ = nullptr;
  QCheckBox* unreviewed_check_ = nullptr;
  QCheckBox* include_sub_check_ = nullptr;
  QLineEdit* search_edit_ = nullptr;
  QSlider* thumb_slider_ = nullptr;
  QWidget* viewer_ = nullptr;
  QLabel* viewer_title_ = nullptr;
  QLabel* viewer_image_ = nullptr;
  QStackedWidget* viewer_stack_ = nullptr;  // page 0 image/model, page 1 clips
  QPlainTextEdit* note_edit_ = nullptr;
  QCheckBox* watched_check_ = nullptr;
  QLabel* last_verdict_label_ = nullptr;
  QPlainTextEdit* record_view_ = nullptr;
  std::vector<QPushButton*> score_buttons_;

  // #224: MetaPanel tag editor under the image viewer.
  MetaPanelWidget* meta_panel_ = nullptr;
  // #224: embedded clip playback + blind compare (page 1 of viewer_stack_).
  QComboBox* compare_combo_ = nullptr;
  QPushButton* play_both_btn_ = nullptr;
  QPushButton* pause_both_btn_ = nullptr;
  QPushButton* step_back_btn_ = nullptr;
  QPushButton* step_fwd_btn_ = nullptr;
  QWidget* clip_players_host_ = nullptr;
  ClipPlayerWidget* primary_clip_ = nullptr;
  ClipPlayerWidget* compare_clip_ = nullptr;
  QPlainTextEdit* compare_note_edit_ = nullptr;
  QCheckBox* compare_watched_check_ = nullptr;
  double clip_fps_ = 16.0;
  std::string compare_key_;
  SyncedClipGroup sync_group_;
};

#if RP_DESK_HAS_CORE_SCREEN
class ReviewScreen : public rp::desk::Screen {
 public:
  ReviewScreen();
  rp::desk::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return &widget_; }
  void attach(const rp::desk::ScreenContext& ctx) override;
  void on_activated(const rp::desk::NavigationRequest& request) override;

 private:
  ReviewWidget widget_;
};
#endif

}  // namespace rp::desk::review
