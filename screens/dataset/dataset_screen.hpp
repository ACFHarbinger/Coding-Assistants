#pragma once

#include "dataset_model.hpp"
#include "../common/screen_status_strip.hpp"

#include <QNetworkAccessManager>
#include <QWidget>

#include <memory>
#include <string>

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_DATASET_HAS_CORE_SCREEN 1
#else
#define RP_DATASET_HAS_CORE_SCREEN 0
#endif

#if __has_include("dashboard/core/api/api_client.hpp")
#include "dashboard/core/api/api_client.hpp"
#define RP_DATASET_HAS_API_CLIENT 1
#else
#define RP_DATASET_HAS_API_CLIENT 0
#endif

class QLabel;
class QLineEdit;
class QTableWidget;

namespace rp::dashboard::dataset {

class DatasetWidget : public QWidget {
    Q_OBJECT

  public:
    explicit DatasetWidget(QWidget* parent = nullptr);

    void set_base_url(const std::string& origin, const std::string& auth_header = "");
#if RP_DATASET_HAS_API_CLIENT
    void set_api_client(rp::dashboard::ApiClient* api);
#endif

    void refresh();
    bool apply_stats_json(const std::string& body);
    const CatalogStats& stats() const { return stats_; }
    bool has_stats() const { return has_stats_; }

  signals:
    void status_message(const QString& msg);

  private slots:
    void on_refresh_clicked();

  private:
    void build_ui();
    void render_stats();
    static void fill_count_table(QTableWidget* table,
                                 const std::vector<std::pair<std::string, long long>>& rows);
    static void fill_tag_table(QTableWidget* table, const std::vector<TagCount>& rows);

    std::string base_origin_{"http://127.0.0.1:8877"};
    std::string auth_header_;
    QNetworkAccessManager nam_;
#if RP_DATASET_HAS_API_CLIENT
    rp::dashboard::ApiClient* api_{nullptr};
#endif

    CatalogStats stats_;
    bool has_stats_{false};

    QLineEdit* dataset_edit_{nullptr};
    QLabel* scope_label_{nullptr};
    QLabel* pass_rate_banner_{nullptr};
    QLabel* allowlist_banner_{nullptr};
    QLabel* summary_label_{nullptr};
    QTableWidget* review_table_{nullptr};
    QTableWidget* tier_table_{nullptr};
    QTableWidget* media_table_{nullptr};
    QTableWidget* tags_table_{nullptr};
    QTableWidget* blockers_table_{nullptr};
    QTableWidget* skip_table_{nullptr};
    QLabel* status_label_{nullptr};
    rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
    int in_flight_ = 0;
};

#if RP_DATASET_HAS_CORE_SCREEN
class DatasetScreen : public rp::dashboard::Screen {
  public:
    explicit DatasetScreen(QWidget* parent = nullptr);

    rp::dashboard::ScreenDescriptor descriptor() const override;
    QWidget* widget() override;
    void attach(const rp::dashboard::ScreenContext& ctx) override;
    void on_activated(const rp::dashboard::NavigationRequest& request) override;
    void on_deactivated() override;

    DatasetWidget* dataset_widget() { return widget_; }

  private:
    QWidget* parent_{nullptr};
    DatasetWidget* widget_{nullptr};
    rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::dataset
