#pragma once

#include "workspace_model.hpp"
#include "../common/screen_status_strip.hpp"

#include <QImage>
#include <QNetworkAccessManager>
#include <QWidget>

#include <functional>
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <vector>

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DASHBOARD_WS_HAS_CORE_SCREEN 1
#else
#define RP_DASHBOARD_WS_HAS_CORE_SCREEN 0
#endif

#if __has_include("dashboard/core/api/api_client.hpp")
#include "dashboard/core/api/api_client.hpp"
#define RP_WS_HAS_API_CLIENT 1
#else
#define RP_WS_HAS_API_CLIENT 0
#endif

class QCheckBox;
class QComboBox;
class QDoubleSpinBox;
class QLabel;
class QLineEdit;
class QPushButton;
class QScrollArea;
class QSpinBox;
class QTabWidget;
class QTableWidget;

namespace rp::dashboard::stitch {

// Interactive QPainter Match Graph widget: dynamic unclipped height for span >= 4,
// haloed edge labels, color-coded inlier/weak/disabled dashed edges, clickable toggle.
class MatchGraphWidget : public QWidget {
    Q_OBJECT

  public:
    explicit MatchGraphWidget(QWidget* parent = nullptr);

    void set_layout_data(const MatchGraphLayout& layout);
    const MatchGraphLayout& layout_data() const { return layout_; }
    QSize sizeHint() const override;

  signals:
    void edge_toggled(const QString& edge_key);

  protected:
    void paintEvent(QPaintEvent* event) override;
    void mousePressEvent(QMouseEvent* event) override;

  private:
    MatchGraphLayout layout_;
};

// Interactive Hybrid HITL overlap canvas: draws Reference frame + Target frame
// at their effective poses with Onion-Skin / Difference / Checkerboard modes
// and drag-to-nudge dtx/dty feedback.
class HitlOverlayWidget : public QWidget {
    Q_OBJECT

  public:
    enum class BlendMode { OnionSkin, Difference, Checkerboard };

    explicit HitlOverlayWidget(QWidget* parent = nullptr);

    void set_pair(const QImage& ref_img, double ref_tx, double ref_ty, double ref_scale,
                  const QImage& tgt_img, double tgt_tx, double tgt_ty, double tgt_scale);
    void set_blend_mode(BlendMode mode);
    void set_alpha(double alpha);

  signals:
    void nudged_delta(double dx_px, double dy_px);

  protected:
    void paintEvent(QPaintEvent* event) override;
    void mousePressEvent(QMouseEvent* event) override;
    void mouseMoveEvent(QMouseEvent* event) override;
    void mouseReleaseEvent(QMouseEvent* event) override;

  private:
    QImage ref_img_;
    QImage tgt_img_;
    double ref_tx_{0.0}, ref_ty_{0.0}, ref_scale_{1.0};
    double tgt_tx_{0.0}, tgt_ty_{0.0}, tgt_scale_{1.0};
    BlendMode blend_{BlendMode::OnionSkin};
    double alpha_{0.5};
    double last_scale_fit_{1.0};
    bool dragging_{false};
    QPointF last_pos_;
};

// Renders the overlap region of two frames with detected foreground animation clusters.
class ClusterPreviewWidget : public QWidget {
    Q_OBJECT

  public:
    explicit ClusterPreviewWidget(QWidget* parent = nullptr);

    void set_cluster_view(const QImage& base_img, const QImage& diff_overlay,
                          const std::vector<MotionClusterBox>& clusters,
                          int overlap_x, int overlap_y);

  protected:
    void paintEvent(QPaintEvent* event) override;

  private:
    QImage base_img_;
    QImage diff_overlay_;
    std::vector<MotionClusterBox> clusters_;
    int overlap_x_{0};
    int overlap_y_{0};
};

class StitchWorkspaceWidget : public QWidget {
    Q_OBJECT

  public:
    explicit StitchWorkspaceWidget(QWidget* parent = nullptr);

    void set_base_url(const std::string& origin, const std::string& auth_header = "");
#if RP_WS_HAS_API_CLIENT
    void set_api_client(rp::dashboard::ApiClient* api);
#endif

    void set_path_draft(const QString& path);
    void load_workspace(const QString& output_path);
    // Reloads the path currently in the box (health re-activation), or shows
    // the empty state when nothing has been loaded yet (#252).
    void reload_current();
    void apply_workspace_json(const std::string& json_text);
    void apply_saved_adjustments_json(const std::string& json_text);
    void apply_rerun_json(const std::string& json_text);

    // Programmatic accessors for verification & testing
    const WorkspaceData& data() const { return data_; }
    const std::optional<RerunResult>& rerun_result() const { return rerun_; }
    const std::vector<FramePairMotionSummary>& motion_summaries() const { return motion_summaries_; }
    const BlindAbSession& blind_ab() const { return blind_ab_; }
    QTabWidget* feature_tabs() { return tabs_; }
    EditValidationResult current_validation() const;

    void set_frame_delta(int frame_index, double dtx, double dty, double dscale = 0.0,
                         std::optional<bool> enabled = std::nullopt,
                         std::optional<std::string> note = std::nullopt);
    void save_and_rerun();
    void analyze_animation_clusters();
    void start_blind_ab(const QString& path_x, const QString& path_y,
                        std::optional<bool> force_swap = std::nullopt);
    void record_blind_ab_rating(const QString& preference, int score_a, int score_b,
                                bool a_torn_face, bool a_dup_body,
                                bool b_torn_face, bool b_dup_body,
                                const QString& note);
    void reveal_blind_ab();

  signals:
    void load_workspace_requested(const QString& output_path);
    void save_adjustments_requested(const QString& json_body);
    void rerun_requested(const QString& json_body);
    void inspect_ab_requested(const QString& target);
    void open_blind_packs_requested();
    void status_message(const QString& msg);

  private slots:
    void on_browse_output();
    void on_load_clicked();
    void on_edge_toggled(const QString& key);
    void on_edge_table_changed(int row, int column);
    void on_table_cell_changed(int row, int column);
    void on_reset_all();
    void on_save_and_rerun();
    void on_load_rerun_output();
    void on_open_ab();

    // Hybrid HITL slots
    void on_hitl_selection_changed();
    void on_hitl_jump_worst();
    void on_hitl_nudge(double dx, double dy, double dscale);
    void on_hitl_toggle_enabled();

    // Animation Clusters slots
    void on_cluster_pair_selected();
    void on_cluster_disable_frame();
    void on_cluster_annotate_frame();

    // Blind A/B slots
    void on_ab_browse_x();
    void on_ab_browse_y();
    void on_ab_find_sibling();
    void on_ab_start_clicked();
    void on_ab_view_mode_changed();
    void on_ab_record_clicked();
    void on_ab_reveal_clicked();
    void on_ab_open_inspect_clicked();

  private:
    void build_match_graph_tab();
    void build_adjustments_tab();
    void build_hitl_tab();
    void build_clusters_tab();
    void build_blind_ab_tab();

    void rebuild_graph();
    void rebuild_edge_table();
    void rebuild_table();
    void update_validation_ui();
    void update_adjustment_previews();
    void rebuild_hitl_combos();
    void refresh_hitl_canvas();
    void refresh_blind_ab_ui();
    void set_status(const QString& msg);

    void get_raw(const std::string& path,
                 std::function<void(bool, const QByteArray&, const QString&)> cb);
    void post_json_raw(const std::string& path, const std::string& body,
                       std::function<void(bool, const std::string&, const QString&)> cb);

    std::string base_origin_{"http://127.0.0.1:8877"};
    std::string auth_header_;
    QNetworkAccessManager nam_;
#if RP_WS_HAS_API_CLIENT
    rp::dashboard::ApiClient* api_{nullptr};
#endif

    WorkspaceData data_;
    FrameEditsMap edits_;
    std::set<std::string> disabled_edges_;
    std::optional<SavedAdjustmentsResult> saved_;
    std::optional<RerunResult> rerun_;
    std::vector<FramePairMotionSummary> motion_summaries_;
    BlindAbSession blind_ab_;
    std::vector<std::string> blind_history_;

    bool syncing_table_{false};
    bool syncing_edges_{false};

    // Shared header
    QLineEdit* path_edit_{nullptr};
    QLabel* summary_label_{nullptr};
    QLabel* status_label_{nullptr};
    rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
    int in_flight_ = 0;
    QTabWidget* tabs_{nullptr};

    // Tab 1: Match Graph
    QScrollArea* graph_scroll_{nullptr};
    MatchGraphWidget* graph_widget_{nullptr};
    QTableWidget* edges_table_{nullptr};

    // Tab 2: Adjustments
    QTableWidget* frames_table_{nullptr};
    QLabel* validation_label_{nullptr};
    QLabel* versions_label_{nullptr};
    QLabel* orig_preview_label_{nullptr};
    QLabel* rerun_preview_label_{nullptr};
    QLabel* result_label_{nullptr};
    QPushButton* rerun_btn_{nullptr};
    QPushButton* load_rerun_btn_{nullptr};
    QPushButton* ab_btn_{nullptr};

    // Tab 3: Hybrid HITL
    QComboBox* hitl_ref_combo_{nullptr};
    QComboBox* hitl_tgt_combo_{nullptr};
    QComboBox* hitl_blend_combo_{nullptr};
    HitlOverlayWidget* hitl_canvas_{nullptr};
    QLabel* hitl_pose_label_{nullptr};
    QLineEdit* hitl_note_edit_{nullptr};

    // Tab 4: Animation Clusters
    QSpinBox* cluster_thresh_spin_{nullptr};
    QLabel* cluster_summary_label_{nullptr};
    QTableWidget* cluster_table_{nullptr};
    ClusterPreviewWidget* cluster_preview_{nullptr};

    // Tab 5: Blind A/B
    QLineEdit* ab_x_edit_{nullptr};
    QLineEdit* ab_y_edit_{nullptr};
    QComboBox* ab_view_combo_{nullptr};
    QLabel* ab_img_a_label_{nullptr};
    QLabel* ab_img_b_label_{nullptr};
    QLabel* ab_title_a_label_{nullptr};
    QLabel* ab_title_b_label_{nullptr};
    QComboBox* ab_pref_combo_{nullptr};
    QSpinBox* ab_score_a_spin_{nullptr};
    QSpinBox* ab_score_b_spin_{nullptr};
    QCheckBox* ab_a_torn_chk_{nullptr};
    QCheckBox* ab_a_dup_chk_{nullptr};
    QCheckBox* ab_b_torn_chk_{nullptr};
    QCheckBox* ab_b_dup_chk_{nullptr};
    QLineEdit* ab_note_edit_{nullptr};
    QPushButton* ab_record_btn_{nullptr};
    QPushButton* ab_reveal_btn_{nullptr};
    QPushButton* ab_inspect_btn_{nullptr};
    QLabel* ab_result_label_{nullptr};
};

#if RP_DASHBOARD_WS_HAS_CORE_SCREEN
class StitchWorkspaceScreen : public rp::dashboard::Screen {
  public:
    rp::dashboard::ScreenDescriptor descriptor() const override;
    QWidget* widget() override;
    void attach(const rp::dashboard::ScreenContext& ctx) override;
    void on_activated(const rp::dashboard::NavigationRequest& req) override;
    void on_deactivated() override;

  private:
    StitchWorkspaceWidget* widget_{nullptr};
    rp::dashboard::ScreenContext ctx_{};
};

std::unique_ptr<rp::dashboard::Screen> create_stitch_workspace_screen(QWidget* parent = nullptr);
#endif

}  // namespace rp::dashboard::stitch
