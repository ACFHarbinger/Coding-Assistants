// Qt 6 Widgets layer for the native dashboard Review screen (#219).
// ReviewWidget is the drop-in widget (works standalone and under the #216 shell);
// ReviewScreen adapts it to rp::dashboard::Screen when dashboard/core/screen.h is present
// (same __has_include pattern as #218). Decision logic lives in review_model
// (Qt-free); this file only fetches, renders and posts.
#pragma once

#include "review_model.hpp"
#include "../common/screen_status_strip.hpp"
#include "review_thumb_provider.hpp"

#include <set>

#include <QHash>
#include <QPointer>
#include <QWidget>

class QCheckBox;
class QComboBox;
class QEvent;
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

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DASHBOARD_HAS_CORE_SCREEN 1
#else
#define RP_DASHBOARD_HAS_CORE_SCREEN 0
#endif

namespace rp::dashboard::review {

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
  // #240: data dir for the thumbnail disk cache + the meta tag index; repo
  // root for local media root resolution (both empty = HTTP fallback only).
  void set_data_root(const QString& dir);
  void set_repo_root(const QString& dir);

  // Last-refresh thumbnail timing (ms), for the #240 perf report.
  struct ThumbPerf {
    long long listing_to_first_thumb_ms = -1;
    long long listing_to_all_thumbs_ms = -1;
    int thumbs_ready = 0;
    int thumbs_total = 0;
  };
  ThumbPerf last_thumb_perf() const;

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

  // Public wrappers for command-palette actions (#250).
  void reload_now() { on_reload(); }
  void mark_shown_read_now() { mark_shown_read(); }
  void mark_folder_read_now() { on_mark_folder_read(); }
  void toggle_unreviewed_only();

  // "3 of 12" for the filtered set. Empty when the label is not built.
  QString position_text() const;
  QString keyboard_hint_text() const;
  int reload_tick() const { return tick_; }
  // Offline grid (tests). Does not call the control API; drops in-flight listings.
  void show_grid_items(std::vector<GridItem> items);
  // Open the 1-based index in the filtered set. No-op when out of range.
  void open_filtered_index(int index_1based);

  QSize minimumSizeHint() const override;

 signals:
  void status_message(const QString& msg);

 protected:
  void keyPressEvent(QKeyEvent* event) override;
  bool eventFilter(QObject* watched, QEvent* event) override;

 private slots:
  void on_reload();
  void on_mark_folder_read();

 private:
  void build_ui();
  void on_thumb_ready(const QString& key, const QImage& image);
  void on_library_tab_clicked(Library lib);
  void expand_subfolders_bfs(std::vector<std::string> top_subs, int generation);
  void reload_meta_index();
  void save_library_state();
  void restore_session();
  void mark_shown_read();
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
  void update_position_readout();
  void watch_keys(QWidget* root);
  // Escape leaves a text field or combo before it closes the viewer. True when handled.
  bool defer_escape(QWidget* target);

  QString base_url_ = QStringLiteral("http://127.0.0.1:8877");
  QNetworkAccessManager* nam_ = nullptr;
  // #240 thumbnail pipeline.
  ThumbnailProvider* thumbs_ = nullptr;
  QHash<QString, QList<QPointer<QToolButton>>> thumb_cells_;
  QString data_root_;
  QString repo_root_;
  ItemMetaText meta_text_;
  QString meta_file_;
  long long meta_file_mtime_ = -1;
  QTimer* meta_reload_debounce_ = nullptr;
  QTimer* tag_debounce_ = nullptr;
  // Per-library remembered position (#240).
  struct LibraryState {
    std::string dir;
    std::string open_key;
    int thumb_px = 185;
    bool unreviewed_only = false;
  };
  std::map<std::string, LibraryState> library_state_;
  bool session_restored_ = false;
  // Perf instrumentation.
  qint64 listing_applied_at_ = 0;
  qint64 thumbs_requested_at_ = 0;
  qint64 first_thumb_ready_at_ = 0;
  qint64 all_thumbs_ready_at_ = 0;
  int thumbs_ready_count_ = 0;
  int thumbs_total_count_ = 0;

  Library library_ = Library::Packs;
  TypeFilter type_filter_ = TypeFilter::All;
  std::string dir_;
  std::string query_;
  bool unreviewed_only_ = false;
  bool include_subfolders_ = false;
  VerdictFilter verdict_filter_ = VerdictFilter::All;
  std::string tag_query_;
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
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  int in_flight_ = 0;
  QLabel* notice_label_ = nullptr;
  QLabel* count_label_ = nullptr;
  QLabel* keyboard_hint_ = nullptr;
  bool listing_truncated_ = false;
  QWidget* library_tabs_ = nullptr;
  std::map<Library, QPushButton*> library_buttons_;
  QWidget* type_tabs_ = nullptr;
  QTreeWidget* folder_tree_ = nullptr;
  QScrollArea* grid_scroll_ = nullptr;
  QGridLayout* grid_layout_ = nullptr;
  QCheckBox* unreviewed_check_ = nullptr;
  QCheckBox* include_sub_check_ = nullptr;
  QLineEdit* search_edit_ = nullptr;
  QComboBox* verdict_combo_ = nullptr;
  QLineEdit* tag_edit_ = nullptr;
  QPushButton* mark_shown_btn_ = nullptr;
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

#if RP_DASHBOARD_HAS_CORE_SCREEN
class ReviewScreen : public rp::dashboard::Screen {
 public:
  ReviewScreen();
  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return &widget_; }
  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;
  std::vector<rp::dashboard::ShortcutHint> shortcuts() const override;

 private:
  ReviewWidget widget_;
};
#endif

}  // namespace rp::dashboard::review
