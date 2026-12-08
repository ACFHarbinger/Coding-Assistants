#pragma once

// Native Qt 6 Lore Atlas Screen Shell (#264, #275 U3).
//
// Responsibilities:
//   - Registers the "atlas" screen in the native Qt dashboard.
//   - Consumes GET /lore/index asynchronously via ApiClient (zero markdown parsing).
//   - Slim 46 px 3-zone header bar (Map | 2D Graph | 3D Graph pop-out trigger, unified
//     search, Undecided / GDD / Safe Share / Motion toggles, compact Tools menu).
//   - Hosts lane B's map canvas (AtlasMapWidget + AtlasPlatePyramid + PinNudgeWorkbench)
//     and lane D's relationship graph (AtlasGraphWidget).
//   - Collapsible tabbed right drawer (Inspector | Directory | Open Gaps) with smooth
//     OutCubic animations and a single persisted "Motion: ON / OFF" switch.
//   - Side-panel portraits from U1 (/lore/portrait/<id>?size=full|thumb&safe=0|1) with
//     all 4 visual states (T0, T1/T2, server-enforced T0 MASK, missing '?') plus picked
//     region medallions and 36 px linked-cast avatars.
//   - Handles deep links #/atlas?pin=<id> and #/atlas?who=<id> (plus &view=map|graph),
//     dynamic Ctrl+K commands, F1 shortcuts, ScreenStatusStrip, and LayoutStore (#258).

#include <QImage>
#include <QMap>
#include <QPointer>
#include <QString>
#include <QStringList>
#include <QWidget>

#include <filesystem>
#include <functional>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "dashboard/core/screen.h"
#include "dashboard/screens/atlas/shell/atlas_cast_export.hpp"
#include "dashboard/screens/atlas/shell/atlas_changes_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_char_sheet_export.hpp"
#include "dashboard/screens/atlas/shell/atlas_completeness_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_concordance_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_docs_health_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_open_questions_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_saved_views.hpp"
#include "dashboard/screens/common/screen_status_strip.hpp"

class QAction;
class QDialog;
class QFrame;
class QGraphicsOpacityEffect;
class QGroupBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QMenu;
class QPropertyAnimation;
class QPushButton;
class QScrollArea;
class QSplitter;
class QStackedWidget;
class QToolButton;
class QVariantAnimation;
class QVBoxLayout;

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::atlas {
class AtlasMapWidget;
}
namespace rp::dashboard::atlas_scene {
class AtlasSceneViewport;
}

namespace rp::dashboard::atlas_graph {
class AtlasGraphWidget;
}

namespace rp::dashboard::atlas_graph_3d {
class AtlasGraph3DWindow;
}

namespace rp::dashboard::atlas_buildings {
class AtlasBuildingViewerWindow;
}

namespace rp::dashboard::atlas_tiles {
class AtlasPlatePyramid;
class PinNudgeWorkbench;
}

namespace rp::dashboard::atlas_shell {

class AtlasAvatarWidget;
class AtlasChangesPanel;
class AtlasCommitDiffDialog;
class AtlasCompletenessCard;
class AtlasConnectionPanel;
class AtlasDecisionsPanel;
class AtlasDocsHealthPanel;
class AtlasMentionsSection;
class AtlasOpenQuestionsPanel;
class AtlasRetiredNamesPanel;

enum class SelectionKind { None, Region, Building, Character, Faction };
enum class DrawerTab { Inspector = 0, Directory = 1, OpenGaps = 2, Changes = 3, Decisions = 4 };

class AtlasWidget : public QWidget {
  Q_OBJECT

 public:
  explicit AtlasWidget(QWidget* parent = nullptr);
  ~AtlasWidget() override;

  void set_api_client(rp::dashboard::ApiClient* api);
  void set_repo_root(std::filesystem::path repo_root);
  void set_data_root(std::filesystem::path data_root);
  void set_navigate_callback(std::function<void(const rp::dashboard::NavigationRequest&)> cb) {
    navigate_cb_ = std::move(cb);
  }
  void set_status_callback(std::function<void(const std::string&)> cb) {
    status_cb_ = std::move(cb);
  }

  // Hosted sibling views.
  rp::dashboard::atlas_graph::AtlasGraphWidget* graph_widget() const { return graph_widget_; }
  rp::dashboard::atlas::AtlasMapWidget* map_widget() const { return map_widget_; }
  rp::dashboard::atlas_scene::AtlasSceneViewport* scene_viewport() const { return scene_viewport_; }

  // Lane 21: Maps-style continuous zoom into the empty placeholder scene + deep-link.
  void enter_placeholder_scene(const QString& region_id, double u, double v, double zoom = 7.5);
  bool enter_street_view_for_selection();
  void exit_placeholder_scene(double target_zoom = 5.5);
  bool open_scene_deep_link(const QString& uri);
  bool is_in_placeholder_scene() const;

  // §7 Graph "How are they connected?" shortest-path finder (#313).
  void connect_entities(const QString& from_id, const QString& to_id, bool decided_only = false);
  void clear_entity_connection();
  void open_connect_entities_dialog();
  AtlasConnectionPanel* connection_panel() const { return connection_panel_; }

  // Lane U2 (#274): lazy on-demand 3D relationship graph pop-out window (Qt Quick 3D).
  // Opening Atlas never constructs this window (Roadmap Rule 9).
  void open_3d_graph_window();
  void close_3d_graph_window();
  bool is_3d_graph_open() const;
  rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow* graph_3d_window() const;

  // Lane U6 (#278): lazy on-demand 3D glTF building model viewer (Qt Quick 3D).
  // Opening Atlas never constructs this window (Roadmap Rule 9).
  // building_id empty: open the region; otherwise frame that building (U8 #280).
  void open_building_viewer(const QString& region_id, const QString& building_id = {});
  void close_building_viewer();
  bool is_building_viewer_open() const;
  rp::dashboard::atlas_buildings::AtlasBuildingViewerWindow* building_viewer_window() const;

  // Lane B (#263): pin-nudge workbench, plate pyramid, and poster export (#297).
  rp::dashboard::atlas_tiles::PinNudgeWorkbench* nudge_workbench() const { return workbench_; }
  rp::dashboard::atlas_tiles::AtlasPlatePyramid* plate_pyramid() const { return pyramid_; }
  void set_nudge_mode(bool on);
  bool nudge_mode() const;
  void open_poster_export_dialog();

  // Character sheet PNG card export (#309, reusing #297 exporter & Safe Share rules).
  CharacterSheetExportSnapshot capture_character_sheet_snapshot(
      const QString& char_id, bool force_safe_share = false) const;
  void open_character_sheet_export_dialog();
  bool export_character_sheet_button_visible() const;

  // Opens the selected character's statistics profile on the Cast screen.
  bool show_selected_in_cast();
  bool show_in_cast_button_visible() const;

  // Cast batch sheet + contact sheet export (#315, building on #309 & #297).
  std::vector<CharacterSheetExportSnapshot> capture_cast_sheet_snapshots(
      const CastExportFilter& filter = {}, bool force_safe_share = false) const;
  void open_cast_export_dialog();
  QAction* tools_export_cast_action() const { return tools_export_cast_act_; }

  // Data loading: live async fetch from GET /lore/index or direct injection (tests/demo).
  void reload();
  bool load_index_json(const std::string& json_text, std::string* error_out = nullptr);
  void refresh_entity_changes();
  bool load_entity_changes_json(const std::string& json_text, std::string* error_out = nullptr);
  void refresh_concordance();
  bool load_concordance_json(const std::string& json_text, std::string* error_out = nullptr);
  bool concordance_loaded() const { return concordance_loaded_; }
  void refresh_open_questions();
  bool load_open_questions_json(const std::string& json_text, std::string* error_out = nullptr);
  void refresh_docs_health();
  bool load_docs_health_json(const std::string& json_text, std::string* error_out = nullptr);
  bool docs_health_loaded() const { return docs_health_loaded_; }
  bool open_question_source(const QString& file_rel, const QString& anchor, const QString& quote,
                            int line, bool show_dialog = true);
  void open_entity_open_questions(const QString& group_id = {});
  void simulate_fetch_error(int http_status, const QString& message);
  void set_plate_path_override(const QString& path);

  // Navigation & deep links.
  void apply_navigation(const rp::dashboard::NavigationRequest& request);
  bool select_pin(const QString& pin_id, bool focus_map = true);
  bool select_building(const QString& region_id, const QString& building_id, bool focus_map = true);
  bool select_character(const QString& who_id, bool focus_map = true);
  bool select_faction(const QString& faction_id);
  void open_causeway_cluster_list(const QStringList& member_ids = {});
  void close_causeway_cluster_list();

  // View, filter, Safe Share, Motion & Drawer controls (persisted via LayoutStore).
  void set_view_mode(AtlasViewMode mode);
  AtlasViewMode view_mode() const { return view_mode_; }

  void set_undecided_only(bool enabled);
  bool undecided_only() const { return undecided_only_; }

  void set_show_mechanics(bool enabled);
  bool show_mechanics() const { return show_mechanics_; }

  void set_safe_share(bool enabled);
  bool safe_share() const { return safe_share_; }

  void set_animations_enabled(bool enabled);
  bool animations_enabled() const { return animations_enabled_; }

  void set_drawer_collapsed(bool collapsed);
  bool drawer_collapsed() const { return drawer_collapsed_; }

  void set_drawer_tab(DrawerTab tab);
  DrawerTab drawer_tab() const { return drawer_tab_; }

  void set_search_query(const QString& query);
  QString search_query() const;
  void focus_search();
  void focus_active_canvas();
  QLineEdit* search_edit() const { return search_edit_; }
  QPushButton* enter_street_view_button() const { return enter_street_view_btn_; }
  QAction* tools_street_view_action() const { return tools_street_view_act_; }

  void zoom_in();
  void zoom_out();
  void fit_map();

  // Opens the cited source for the active selection in a read-only preview dialog
  // (never modifies markdown). Returns true when a repo-relative file was opened.
  bool open_selected_source(bool show_dialog = true);
  // Opens an arbitrary repo-relative markdown location (e.g. a concordance mention) read-only.
  bool open_source_location(const QString& file_rel, const QString& anchor = {}, int line = 0,
                            bool show_dialog = true);

  // Reset layout/filter state for LayoutStore Reset Layout (#258).
  void reset_layout();

  // Saved Views (#295): persisted via LayoutStore under $ROGUE_PLAY_DATA (never in repo).
  SavedAtlasView capture_current_view(const QString& name) const;
  bool save_current_view(const QString& name, QString* error_out = nullptr);
  bool open_saved_view(const QString& name, QString* notice_out = nullptr);
  bool rename_saved_view(const QString& old_name, const QString& new_name,
                         QString* error_out = nullptr);
  bool delete_saved_view(const QString& name);
  void reload_saved_views();
  void clear_saved_views();
  const std::vector<SavedAtlasView>& saved_views() const { return saved_views_; }
  QString active_saved_view_name() const { return active_saved_view_name_; }
  QString saved_view_deep_link(const QString& name) const;
  QString last_saved_view_notice() const { return last_saved_view_notice_; }
  bool saved_view_notice_visible() const;
  void dismiss_saved_view_notice();
  void open_saved_views_dialog(bool focus_save_input = false);

  // Inspection getters for tests and AtlasScreen::commands().
  const AtlasIndex& index() const { return index_; }
  bool index_loaded() const { return index_loaded_; }
  SelectionKind selection_kind() const { return selection_kind_; }
  QString selected_id() const { return selected_id_; }
  QString active_deep_link() const;
  bool causeway_list_visible() const;
  QStringList causeway_listed_titles() const;
  bool mechanics_section_visible() const;
  QString inspector_title() const;
  QString inspector_confidence_summary() const;
  QString inspector_source_summary() const;
  QString inspector_description() const;
  QString inspector_last_changed_summary() const;
  QString inspector_last_changed_sha() const;
  QString inspector_open_questions_summary() const;
  int open_questions_total_count() const { return open_questions_.total_questions; }
  AtlasOpenQuestionsPanel* open_questions_panel() const { return open_questions_panel_; }
  AtlasDocsHealthPanel* docs_health_panel() const { return docs_health_panel_; }
  AtlasRetiredNamesPanel* retired_names_panel() const { return retired_names_panel_; }
  QStringList directory_item_labels() const;
  bool click_directory_item_at(int row);
  QString selected_building_region_id() const { return selected_building_region_id_; }
  QString last_copied_commit_sha() const { return last_copied_commit_sha_; }
  AtlasChangesPanel* changes_panel() const { return changes_panel_; }
  AtlasCompletenessCard* completeness_card() const { return completeness_card_; }
  AtlasDecisionsPanel* decisions_panel() const { return decisions_panel_; }
  AtlasMentionsSection* mentions_section() const { return mentions_section_; }
  void set_gaps_sort_by_missing(bool enabled);
  bool gaps_sort_by_missing() const { return sort_gaps_by_missing_; }
  QStringList gaps_list_items() const;
  PortraitVisualState hero_portrait_state() const;
  bool hero_portrait_has_image() const;
  int open_gaps_count() const { return open_gaps_count_; }
  int last_drawer_anim_duration_ms() const { return last_drawer_anim_duration_ms_; }
  int last_crossfade_duration_ms() const { return last_crossfade_duration_ms_; }
  QString last_opened_source_file() const { return last_opened_source_file_; }
  int last_opened_source_line() const { return last_opened_source_line_; }
  QDialog* active_source_dialog() const { return active_source_dialog_; }
  AtlasCommitDiffDialog* open_commit_diff_preview(const QString& full_sha,
                                                  const QString& date_iso = {},
                                                  const QString& author = {},
                                                  const QString& subject = {},
                                                  bool trigger_fetch = true);
  AtlasCommitDiffDialog* active_commit_diff_dialog() const { return active_commit_diff_dialog_; }
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }
  QSplitter* main_splitter() const { return main_splitter_; }

 signals:
  void selection_changed(const QString& kind, const QString& id);
  void source_open_requested(const QString& file_rel, const QString& anchor, int line);
  void index_load_completed(bool ok);
  void entity_changes_load_completed(bool ok);
  void concordance_load_completed(bool ok);
  void open_questions_load_completed(bool ok);
  void docs_health_load_completed(bool ok);
  void commit_hash_copied(const QString& full_sha);
  void safe_share_changed(bool enabled);
  void animations_enabled_changed(bool enabled);
  void open_3d_graph_requested();
  void open_building_viewer_requested(const QString& region_id);
  void saved_views_changed();
  void saved_view_opened(const QString& name, const QString& notice);

 protected:
  bool eventFilter(QObject* watched, QEvent* event) override;

 private:
  void build_ui();
  void restore_persisted_filters();
  void load_saved_views_from_store();
  void persist_saved_views_to_store();
  void rebuild_saved_views_menu();
  void show_saved_view_notice(const QString& notice);
  void sync_toolbar_state();
  void sync_drawer_tabs();
  void apply_index_to_views();
  void sync_graph_filters();
  void sync_graph_selection();
  void sync_connection_panel_visibility();
  void on_graph_entity_clicked(const QString& id);
  void refresh_inspector(bool animate_crossfade = false);
  void trigger_inspector_crossfade();
  void apply_drawer_width(int target_width, bool animate);
  // A §7 edge label as shown: lore-only unless Show GDD / Mechanics is on (Rule 4).
  QString edge_text(const std::string& label) const;
  void refresh_directory();
  void refresh_open_gaps();
  void refresh_inspector_open_questions_row();
  void focus_entity_from_open_question(const QString& group_id, const QString& group_label,
                                       const QString& anchor);
  void refresh_last_changed_row();
  void refresh_completeness_card();
  CompletenessFeeds current_completeness_feeds() const;
  void refresh_mentions_section();
  void refresh_retired_names_panel();
  void sync_docs_health_entity_filter();
  void sync_map_change_highlights();
  void sync_changes_panel_selection();
  void copy_commit_sha(const QString& full_sha);
  void populate_causeway_list(const QStringList& member_ids);
  void apply_pending_navigation();
  void resolve_and_load_plate();
  void clear_layout(QVBoxLayout* layout);
  SourceRef primary_source_for_selection() const;
  void show_source_preview_dialog(const std::filesystem::path& abs_path, const SourceRef& ref,
                                  int line);

  // Portrait loading (U1 route via ApiClient::get_bytes + offline local T0/mask fallback).
  void bind_character_avatar(AtlasAvatarWidget* avatar, const AtlasCharacter& ch,
                             const QString& size_token);
  void bind_region_medallion(AtlasAvatarWidget* avatar, const AtlasRegion& r);
  void fetch_portrait_async(const AtlasCharacter& ch, const QString& size_token,
                            QPointer<AtlasAvatarWidget> target);
  QString portrait_cache_key(const std::string& char_id, const QString& size_token) const;

  rp::dashboard::ApiClient* api_ = nullptr;
  std::filesystem::path repo_root_;
  std::filesystem::path data_root_;
  std::function<void(const rp::dashboard::NavigationRequest&)> navigate_cb_;
  std::function<void(const std::string&)> status_cb_;

  AtlasIndex index_;
  bool index_loaded_ = false;
  bool fetch_in_flight_ = false;
  uint64_t fetch_generation_ = 0;
  uint64_t portrait_generation_ = 0;
  LoreEntityChangesFeed entity_changes_;
  bool entity_changes_loaded_ = false;
  bool entity_changes_loading_ = false;
  QString entity_changes_error_;
  uint64_t changes_generation_ = 0;
  LoreConcordance concordance_;
  bool concordance_loaded_ = false;
  bool concordance_loading_ = false;
  QString concordance_error_;
  uint64_t concordance_generation_ = 0;
  OpenQuestionsReport open_questions_;
  bool open_questions_loaded_ = false;
  bool open_questions_loading_ = false;
  QString open_questions_error_;
  uint64_t open_questions_generation_ = 0;
  QString active_open_questions_group_id_;
  DocsHealthReport docs_health_;
  bool docs_health_loaded_ = false;
  bool docs_health_loading_ = false;
  QString docs_health_error_;
  uint64_t docs_health_generation_ = 0;
  QString plate_path_override_;

  AtlasViewMode view_mode_ = AtlasViewMode::Map;
  bool undecided_only_ = false;
  bool show_mechanics_ = false;      // Roadmap Rule 4: ALWAYS defaults OFF.
  bool safe_share_ = false;          // Roadmap Rule 7: safe=1 server-enforced portrait mask.
  bool animations_enabled_ = true;   // U0 §2: Motion ON by default, toggleable to OFF (0 ms).
  bool drawer_collapsed_ = false;
  DrawerTab drawer_tab_ = DrawerTab::Inspector;
  int expanded_drawer_width_ = 430;
  bool restoring_filters_ = false;

  SelectionKind selection_kind_ = SelectionKind::None;
  QString selected_id_;
  QString selected_building_region_id_;
  QString last_changed_full_sha_;
  QString last_copied_commit_sha_;
  std::optional<rp::dashboard::NavigationRequest> pending_nav_;

  int open_gaps_count_ = 0;
  int last_drawer_anim_duration_ms_ = 0;
  int last_crossfade_duration_ms_ = 0;
  QString last_opened_source_file_;
  int last_opened_source_line_ = 0;
  QDialog* active_source_dialog_ = nullptr;
  AtlasCommitDiffDialog* active_commit_diff_dialog_ = nullptr;
  QStringList causeway_titles_;
  std::vector<SavedAtlasView> saved_views_;
  QString active_saved_view_name_;
  QString last_saved_view_notice_;

  // In-memory portrait cache keyed by "<char_id>|<size>|safe=<0|1>".
  QMap<QString, QImage> portrait_cache_;

  // Animations (owned by this widget; cleanly cancelled on user interaction or Motion Off).
  QVariantAnimation* drawer_anim_ = nullptr;
  QGraphicsOpacityEffect* inspector_opacity_ = nullptr;
  QPropertyAnimation* crossfade_anim_ = nullptr;

  // Slim 46 px header bar widgets
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QPushButton* map_view_btn_ = nullptr;
  QPushButton* graph_view_btn_ = nullptr;
  QPushButton* graph_3d_btn_ = nullptr;
  QLineEdit* search_edit_ = nullptr;
  QPushButton* undecided_btn_ = nullptr;
  QPushButton* mechanics_btn_ = nullptr;
  QPushButton* safe_share_btn_ = nullptr;
  QPushButton* motion_btn_ = nullptr;
  QPushButton* nudge_status_btn_ = nullptr;
  QToolButton* views_btn_ = nullptr;
  QMenu* views_menu_ = nullptr;
  QToolButton* tools_btn_ = nullptr;
  QMenu* tools_menu_ = nullptr;
  QAction* tools_street_view_act_ = nullptr;
  QAction* tools_causeway_act_ = nullptr;
  QAction* tools_nudge_act_ = nullptr;
  QAction* tools_drawer_act_ = nullptr;
  QAction* tools_export_act_ = nullptr;
  QAction* tools_export_cast_act_ = nullptr;
  QAction* tools_reload_act_ = nullptr;
  QPushButton* reopen_drawer_btn_ = nullptr;
  QFrame* saved_view_notice_bar_ = nullptr;
  QLabel* saved_view_notice_label_ = nullptr;

  QSplitter* main_splitter_ = nullptr;
  QStackedWidget* view_stack_ = nullptr;

  rp::dashboard::atlas::AtlasMapWidget* map_widget_ = nullptr;
  rp::dashboard::atlas_tiles::AtlasPlatePyramid* pyramid_ = nullptr;
  rp::dashboard::atlas_tiles::PinNudgeWorkbench* workbench_ = nullptr;

  rp::dashboard::atlas_graph::AtlasGraphWidget* graph_widget_ = nullptr;
  rp::dashboard::atlas_scene::AtlasSceneViewport* scene_viewport_ = nullptr;
  QPointer<QWidget> graph_3d_window_;
  QPointer<QWidget> building_viewer_window_;

  // Collapsible tabbed right drawer
  QWidget* drawer_container_ = nullptr;
  QPushButton* tab_inspector_btn_ = nullptr;
  QPushButton* tab_directory_btn_ = nullptr;
  QPushButton* tab_gaps_btn_ = nullptr;
  QPushButton* tab_changes_btn_ = nullptr;
  QPushButton* tab_decisions_btn_ = nullptr;
  QPushButton* collapse_drawer_btn_ = nullptr;
  QStackedWidget* drawer_stack_ = nullptr;

  // Tab 0: Inspector scroll
  QScrollArea* inspector_scroll_ = nullptr;
  QWidget* inspector_body_ = nullptr;
  QGroupBox* causeway_group_ = nullptr;
  QVBoxLayout* causeway_list_layout_ = nullptr;
  AtlasConnectionPanel* connection_panel_ = nullptr;

  QFrame* inspector_card_ = nullptr;
  AtlasCompletenessCard* completeness_card_ = nullptr;
  AtlasAvatarWidget* hero_avatar_ = nullptr;
  QLabel* title_label_ = nullptr;
  QLabel* kind_chip_ = nullptr;
  QPushButton* deeplink_btn_ = nullptr;
  QLabel* primary_conf_chip_ = nullptr;
  QLabel* secondary_conf_chip_ = nullptr;
  QPushButton* inspector_open_questions_btn_ = nullptr;
  QLabel* description_label_ = nullptr;

  QGroupBox* buildings_group_ = nullptr;
  QLabel* buildings_note_ = nullptr;
  QVBoxLayout* buildings_list_layout_ = nullptr;
  QPushButton* enter_street_view_btn_ = nullptr;
  QPushButton* inspect_3d_btn_ = nullptr;

  QGroupBox* links_group_ = nullptr;
  QVBoxLayout* links_layout_ = nullptr;

  QGroupBox* edges_group_ = nullptr;
  QVBoxLayout* edges_layout_ = nullptr;

  QGroupBox* mechanics_group_ = nullptr;
  QLabel* mechanics_body_ = nullptr;

  QGroupBox* source_group_ = nullptr;
  QLabel* source_text_label_ = nullptr;
  QFrame* last_changed_frame_ = nullptr;
  QLabel* last_changed_label_ = nullptr;
  QPushButton* last_changed_sha_btn_ = nullptr;
  QPushButton* last_changed_retry_btn_ = nullptr;
  QPushButton* open_source_btn_ = nullptr;
  QPushButton* open_review_btn_ = nullptr;
  QPushButton* export_char_sheet_btn_ = nullptr;
  QPushButton* show_in_cast_btn_ = nullptr;
  AtlasMentionsSection* mentions_section_ = nullptr;

  // Tab 1: Directory
  QListWidget* directory_list_ = nullptr;

  // Tab 2: Open Gaps (existing lint gaps + #302 Open questions + #307 Docs health + #320 Retired names)
  QSplitter* gaps_splitter_ = nullptr;
  QLabel* lint_gaps_header_label_ = nullptr;
  QPushButton* gaps_sort_missing_btn_ = nullptr;
  bool sort_gaps_by_missing_ = false;
  QListWidget* gaps_list_ = nullptr;
  AtlasOpenQuestionsPanel* open_questions_panel_ = nullptr;
  AtlasDocsHealthPanel* docs_health_panel_ = nullptr;
  AtlasRetiredNamesPanel* retired_names_panel_ = nullptr;

  // Tab 3: Recent lore changes (#296)
  AtlasChangesPanel* changes_panel_ = nullptr;

  // Tab 4: Canon decision ledger (#319)
  AtlasDecisionsPanel* decisions_panel_ = nullptr;
};

class AtlasScreen final : public rp::dashboard::Screen {
 public:
  explicit AtlasScreen(QWidget* parent = nullptr);
  ~AtlasScreen() override = default;

  rp::dashboard::ScreenDescriptor descriptor() const override;
  QWidget* widget() override { return widget_; }
  AtlasWidget* atlas_widget() const { return widget_; }

  void attach(const rp::dashboard::ScreenContext& ctx) override;
  void on_activated(const rp::dashboard::NavigationRequest& request) override;
  std::vector<rp::dashboard::ScreenCommand> commands() override;
  std::vector<rp::dashboard::ShortcutHint> shortcuts() const override;
  void on_layout_reset() override;

 private:
  AtlasWidget* widget_ = nullptr;
  bool activated_once_ = false;
};

}  // namespace rp::dashboard::atlas_shell
