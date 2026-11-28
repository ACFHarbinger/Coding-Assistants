#pragma once

#include "studio_model.hpp"
#include "../common/screen_status_strip.hpp"

#include <QNetworkAccessManager>
#include <QWidget>

#include <memory>
#include <string>
#include <vector>

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_STUDIO_HAS_CORE_SCREEN 1
#else
#define RP_STUDIO_HAS_CORE_SCREEN 0
#endif

#if __has_include("dashboard/core/api/api_client.hpp")
#include "dashboard/core/api/api_client.hpp"
#define RP_STUDIO_HAS_API_CLIENT 1
#else
#define RP_STUDIO_HAS_API_CLIENT 0
#endif

class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QSpinBox;
class QTextEdit;

namespace rp::dashboard::studio {

class StudioWidget : public QWidget {
    Q_OBJECT

  public:
    explicit StudioWidget(QWidget* parent = nullptr);

    void set_base_url(const std::string& origin, const std::string& auth_header = "");
#if RP_STUDIO_HAS_API_CLIENT
    void set_api_client(rp::dashboard::ApiClient* api);
#endif

    void refresh_all();
    void apply_workflows_json(const std::string& body);
    void apply_boards_json(const std::string& body);

    const std::vector<std::string>& workflows() const { return workflows_; }
    const std::vector<StudioBoard>& boards() const { return boards_; }
    const std::string& selected_board_id() const { return selected_board_id_; }

  signals:
    void status_message(const QString& msg);

  private slots:
    void on_randomize_seed();
    void on_save_board();
    void on_save_variant();
    void on_assist();
    void on_accept_variant(bool queue);
    void on_board_selected();
    void on_variant_selected();
    void on_filter_changed();

  private:
    void build_ui();
    void rebuild_workflows_combo();
    void rebuild_boards_list();
    void rebuild_variants_list();
    void update_buttons();
    void set_status(const QString& msg, bool is_error = false);
    void get_raw(const std::string& path,
                 std::function<void(bool, const QByteArray&, const QString&)> cb);
    void post_json_val(const std::string& path, const JsonValue& payload,
                       std::function<void(bool, const std::string&, const QString&)> cb);

    std::string base_origin_{"http://127.0.0.1:8877"};
    std::string auth_header_;
    QNetworkAccessManager nam_;
#if RP_STUDIO_HAS_API_CLIENT
    rp::dashboard::ApiClient* api_{nullptr};
#endif

    std::vector<std::string> workflows_;
    std::vector<StudioBoard> boards_;
    std::vector<StudioBoard> filtered_boards_;
    std::string selected_board_id_;
    std::string selected_variant_id_;

    QLineEdit* asset_edit_{nullptr};
    QComboBox* workflow_combo_{nullptr};
    QTextEdit* brief_edit_{nullptr};
    QSpinBox* seed_spin_{nullptr};
    QTextEdit* prompt_edit_{nullptr};
    QPushButton* save_board_btn_{nullptr};
    QPushButton* save_var_btn_{nullptr};
    QPushButton* assist_btn_{nullptr};
    QPushButton* accept_btn_{nullptr};
    QPushButton* accept_queue_btn_{nullptr};
    QLabel* job_label_{nullptr};
    QLabel* status_label_{nullptr};
    rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
    int in_flight_ = 0;
    QString pending_status_;

    QLineEdit* filter_edit_{nullptr};
    QListWidget* boards_list_{nullptr};
    QListWidget* variants_list_{nullptr};
};

#if RP_STUDIO_HAS_CORE_SCREEN
class StudioScreen : public rp::dashboard::Screen {
  public:
    explicit StudioScreen(QWidget* parent = nullptr);

    rp::dashboard::ScreenDescriptor descriptor() const override;
    QWidget* widget() override;
    void attach(const rp::dashboard::ScreenContext& ctx) override;
    void on_activated(const rp::dashboard::NavigationRequest& request) override;
    void on_deactivated() override;

    StudioWidget* studio_widget() { return widget_; }

  private:
    QWidget* parent_{nullptr};
    StudioWidget* widget_{nullptr};
    rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::studio
