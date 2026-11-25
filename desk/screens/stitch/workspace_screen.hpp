#pragma once

#include "workspace_model.hpp"

#include <QWidget>

#if __has_include("desk/core/screen.h")
#include "desk/core/screen.h"
#define RP_DESK_WS_HAS_CORE_SCREEN 1
#else
#define RP_DESK_WS_HAS_CORE_SCREEN 0
#endif

class QLabel;
class QLineEdit;
class QPushButton;
class QScrollArea;
class QTableWidget;

namespace rp::desk::stitch {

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

class StitchWorkspaceWidget : public QWidget {
    Q_OBJECT

  public:
    explicit StitchWorkspaceWidget(QWidget* parent = nullptr);

    void set_path_draft(const QString& path);
    void apply_workspace_json(const std::string& json_text);
    void apply_saved_adjustments_json(const std::string& json_text);
    void apply_rerun_json(const std::string& json_text);

    const WorkspaceData& data() const { return data_; }
    EditValidationResult current_validation() const;

  signals:
    void load_workspace_requested(const QString& output_path);
    void save_adjustments_requested(const QString& json_body);
    void rerun_requested(const QString& json_body);
    void inspect_ab_requested(const QString& target);
    void status_message(const QString& msg);

  private slots:
    void on_browse_output();
    void on_load_clicked();
    void on_edge_toggled(const QString& key);
    void on_table_cell_changed(int row, int column);
    void on_reset_all();
    void on_save_and_rerun();
    void on_open_ab();

  private:
    void rebuild_graph();
    void rebuild_table();
    void update_validation_ui();

    WorkspaceData data_;
    FrameEditsMap edits_;
    std::set<std::string> disabled_edges_;
    std::optional<SavedAdjustmentsResult> saved_;
    std::optional<RerunResult> rerun_;
    bool syncing_table_{false};

    QLineEdit* path_edit_{nullptr};
    QLabel* summary_label_{nullptr};
    QScrollArea* graph_scroll_{nullptr};
    MatchGraphWidget* graph_widget_{nullptr};
    QTableWidget* frames_table_{nullptr};
    QLabel* validation_label_{nullptr};
    QLabel* result_label_{nullptr};
    QPushButton* rerun_btn_{nullptr};
    QPushButton* ab_btn_{nullptr};
};

#if RP_DESK_WS_HAS_CORE_SCREEN
class StitchWorkspaceScreen : public rp::desk::Screen {
  public:
    rp::desk::ScreenDescriptor descriptor() const override;
    QWidget* widget() override;
    void attach(const rp::desk::ScreenContext& ctx) override;
    void on_activated(const rp::desk::NavigationRequest& req) override;
    void on_deactivated() override;

  private:
    StitchWorkspaceWidget* widget_{nullptr};
    rp::desk::ScreenContext ctx_{};
};

std::unique_ptr<rp::desk::Screen> create_stitch_workspace_screen(QWidget* parent = nullptr);
#endif

}  // namespace rp::desk::stitch
