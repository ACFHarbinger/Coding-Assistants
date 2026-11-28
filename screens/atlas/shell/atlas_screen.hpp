#pragma once

// Native Qt 6 Lore Atlas Screen Shell (#264, lane C).
//
// Responsibilities:
//   - Registers the "atlas" screen in the native Qt dashboard.
//   - Consumes GET /lore/index asynchronously via ApiClient (zero markdown parsing).
//   - Hosts lane B's map canvas (AtlasMapWidget) and lane D's relationship graph
//     (AtlasGraphWidget); both are required, there is no fallback copy.
//     as switchable views.
//   - Handles deep links #/atlas?pin=<id> and #/atlas?who=<id> (plus &view=map|graph).
//   - Exposes dynamic Ctrl+K commands (all pins/characters + toggles) and F1 shortcuts.
//   - Renders Click / Inspector panel with typed character links ("?" when untyped),
//     split placement_confidence + coord_confidence, Causeway Island (3) click list,
//     GDD/Mechanics section (default OFF), and read-only "Open source" jump.
//   - Drives shared ScreenStatusStrip (Loading / Empty / Error / Recover) and
//     persists splitters + view/filter state via LayoutStore (#258).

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
#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"
#include "dashboard/screens/common/screen_status_strip.hpp"

class QCheckBox;
class QDialog;
class QFrame;
class QGroupBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QScrollArea;
class QSplitter;
class QStackedWidget;
class QVBoxLayout;

namespace rp::dashboard {
class ApiClient;
}

namespace rp::dashboard::atlas {
class AtlasMapWidget;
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

enum class SelectionKind { None, Region, Character, Faction };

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

  // Lane D (#265) relationship graph hosted in the Graph view.
  rp::dashboard::atlas_graph::AtlasGraphWidget* graph_widget() const { return graph_widget_; }
  rp::dashboard::atlas::AtlasMapWidget* map_widget() const { return map_widget_; }

  // Lane U2 (#274): lazy on-demand 3D relationship graph pop-out window (Qt Quick 3D).
  // Opening Atlas never constructs this window (Roadmap Rule 9).
  void open_3d_graph_window();
  void close_3d_graph_window();
  bool is_3d_graph_open() const;
  rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow* graph_3d_window() const;

  // Lane U6 (#278): lazy on-demand 3D glTF building model viewer (Qt Quick 3D).
  // Opening Atlas never constructs this window (Roadmap Rule 9).
  void open_building_viewer(const QString& region_id);
  void close_building_viewer();
  bool is_building_viewer_open() const;
  rp::dashboard::atlas_buildings::AtlasBuildingViewerWindow* building_viewer_window() const;

  // Lane B (#263): pin-nudge workbench and the plate pyramid.
  rp::dashboard::atlas_tiles::PinNudgeWorkbench* nudge_workbench() const { return workbench_; }
  rp::dashboard::atlas_tiles::AtlasPlatePyramid* plate_pyramid() const { return pyramid_; }
  void set_nudge_mode(bool on);
  bool nudge_mode() const;

  // Data loading: live async fetch from GET /lore/index or direct injection (tests/demo).
  void reload();
  bool load_index_json(const std::string& json_text, std::string* error_out = nullptr);
  void simulate_fetch_error(int http_status, const QString& message);
  void set_plate_path_override(const QString& path);

  // Navigation & deep links.
  void apply_navigation(const rp::dashboard::NavigationRequest& request);
  bool select_pin(const QString& pin_id, bool focus_map = true);
  bool select_character(const QString& who_id, bool focus_map = true);
  bool select_faction(const QString& faction_id);
  void open_causeway_cluster_list(const QStringList& member_ids = {});
  void close_causeway_cluster_list();

  // View & filter state (persisted via LayoutStore; show_mechanics defaults OFF).
  void set_view_mode(AtlasViewMode mode);
  AtlasViewMode view_mode() const { return view_mode_; }

  void set_undecided_only(bool enabled);
  bool undecided_only() const { return undecided_only_; }

  void set_show_mechanics(bool enabled);
  bool show_mechanics() const { return show_mechanics_; }

  void set_safe_share(bool enabled);
  bool safe_share() const { return safe_share_; }

  void set_search_query(const QString& query);
  QString search_query() const;

  void zoom_in();
  void zoom_out();
  void fit_map();

  // Opens the cited source for the active selection in a read-only preview dialog
  // (never modifies markdown). Returns true when a repo-relative file was opened.
  bool open_selected_source(bool show_dialog = true);

  // Reset layout/filter state for LayoutStore Reset Layout (#258).
  void reset_layout();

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
  QString last_opened_source_file() const { return last_opened_source_file_; }
  int last_opened_source_line() const { return last_opened_source_line_; }
  QDialog* active_source_dialog() const { return active_source_dialog_; }
  rp::dashboard::common::ScreenStatusStrip* status_strip() const { return status_strip_; }
  QSplitter* main_splitter() const { return main_splitter_; }

 signals:
  void selection_changed(const QString& kind, const QString& id);
  void source_open_requested(const QString& file_rel, const QString& anchor, int line);
  void index_load_completed(bool ok);
  void safe_share_changed(bool enabled);

 private:
  void build_ui();
  void restore_persisted_filters();
  void sync_toolbar_state();
  void apply_index_to_views();
  void sync_graph_filters();
  void sync_graph_selection();
  void on_graph_entity_clicked(const QString& id);
  void refresh_inspector();
  // A §7 edge label as shown: lore-only unless Show GDD / Mechanics is on (Rule 4).
  QString edge_text(const std::string& label) const;
  void refresh_directory();
  void populate_causeway_list(const QStringList& member_ids);
  void apply_pending_navigation();
  void resolve_and_load_plate();
  void clear_layout(QVBoxLayout* layout);
  SourceRef primary_source_for_selection() const;
  void show_source_preview_dialog(const std::filesystem::path& abs_path, const SourceRef& ref,
                                  int line);

  rp::dashboard::ApiClient* api_ = nullptr;
  std::filesystem::path repo_root_;
  std::filesystem::path data_root_;
  std::function<void(const rp::dashboard::NavigationRequest&)> navigate_cb_;
  std::function<void(const std::string&)> status_cb_;

  AtlasIndex index_;
  bool index_loaded_ = false;
  bool fetch_in_flight_ = false;
  uint64_t fetch_generation_ = 0;
  QString plate_path_override_;

  AtlasViewMode view_mode_ = AtlasViewMode::Map;
  bool undecided_only_ = false;
  bool show_mechanics_ = false;  // Roadmap Rule 4: ALWAYS defaults OFF.
  bool safe_share_ = false;      // Roadmap Rule 7: safe=1 server-enforced portrait masking.
  bool restoring_filters_ = false;

  SelectionKind selection_kind_ = SelectionKind::None;
  QString selected_id_;
  std::optional<rp::dashboard::NavigationRequest> pending_nav_;

  QString last_opened_source_file_;
  int last_opened_source_line_ = 0;
  QDialog* active_source_dialog_ = nullptr;
  QStringList causeway_titles_;

  // Widgets
  rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
  QPushButton* map_view_btn_ = nullptr;
  QPushButton* graph_view_btn_ = nullptr;
  QPushButton* graph_3d_btn_ = nullptr;
  QLineEdit* search_edit_ = nullptr;
  QCheckBox* undecided_check_ = nullptr;
  QCheckBox* mechanics_check_ = nullptr;
  QPushButton* causeway_btn_ = nullptr;
  QPushButton* reload_btn_ = nullptr;

  QSplitter* main_splitter_ = nullptr;
  QStackedWidget* view_stack_ = nullptr;

  rp::dashboard::atlas::AtlasMapWidget* map_widget_ = nullptr;
  rp::dashboard::atlas_tiles::AtlasPlatePyramid* pyramid_ = nullptr;
  rp::dashboard::atlas_tiles::PinNudgeWorkbench* workbench_ = nullptr;
  QPushButton* nudge_btn_ = nullptr;

  rp::dashboard::atlas_graph::AtlasGraphWidget* graph_widget_ = nullptr;
  QPointer<QWidget> graph_3d_window_;
  QPointer<QWidget> building_viewer_window_;
  QPushButton* inspect_3d_buildings_btn_ = nullptr;

  QScrollArea* inspector_scroll_ = nullptr;
  QGroupBox* causeway_group_ = nullptr;
  QVBoxLayout* causeway_list_layout_ = nullptr;

  QFrame* inspector_card_ = nullptr;
  QLabel* title_label_ = nullptr;
  QLabel* kind_chip_ = nullptr;
  QPushButton* deeplink_btn_ = nullptr;
  QLabel* primary_conf_chip_ = nullptr;
  QLabel* secondary_conf_chip_ = nullptr;
  QLabel* description_label_ = nullptr;

  QGroupBox* links_group_ = nullptr;
  QVBoxLayout* links_layout_ = nullptr;

  QGroupBox* edges_group_ = nullptr;
  QVBoxLayout* edges_layout_ = nullptr;

  QGroupBox* mechanics_group_ = nullptr;
  QLabel* mechanics_body_ = nullptr;

  QGroupBox* source_group_ = nullptr;
  QLabel* source_text_label_ = nullptr;
  QPushButton* open_source_btn_ = nullptr;

  QGroupBox* directory_group_ = nullptr;
  QListWidget* directory_list_ = nullptr;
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
