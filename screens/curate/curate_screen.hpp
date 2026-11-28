#pragma once

#include "curate_model.hpp"
#include "../common/screen_status_strip.hpp"

#include <QNetworkAccessManager>
#include <QWidget>

#include <memory>
#include <string>
#include <vector>

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_CURATE_HAS_CORE_SCREEN 1
#else
#define RP_CURATE_HAS_CORE_SCREEN 0
#endif

#if __has_include("dashboard/core/api/api_client.hpp")
#include "dashboard/core/api/api_client.hpp"
#define RP_CURATE_HAS_API_CLIENT 1
#else
#define RP_CURATE_HAS_API_CLIENT 0
#endif

class QCheckBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QSpinBox;
class QTabWidget;
class QTableWidget;
class QTextEdit;

namespace rp::dashboard::curate {

class CurateWidget : public QWidget {
    Q_OBJECT

  public:
    explicit CurateWidget(QWidget* parent = nullptr);

    void set_base_url(const std::string& origin, const std::string& auth_header = "");
#if RP_CURATE_HAS_API_CLIENT
    void set_api_client(rp::dashboard::ApiClient* api);
#endif

    void refresh_all();
    void upload_png_file(const QString& local_path);
    void apply_sets_json(const std::string& body);
    void apply_art_set_json(const std::string& body);
    void apply_warnings_json(const std::string& body);
    void apply_diversity_json(const std::string& body);
    void apply_catalog_images_json(const std::string& body);

    const std::vector<SetSummary>& sets() const { return sets_; }
    const std::optional<ArtSet>& current_set() const { return current_set_; }
    const std::vector<CatalogImage>& catalog_images() const { return catalog_images_; }
    QTabWidget* mode_tabs() { return tabs_; }

  signals:
    void status_message(const QString& msg);

  private slots:
    void on_create_set();
    void on_set_selected();
    void on_upload_png();
    void on_image_selected();
    void on_save_caption();
    void on_save_tags();
    void on_save_rating();
    void on_move_bucket(int bucket_idx);
    void on_check_warnings();
    void on_check_diversity();
    void on_promote_set();
    void on_refresh_catalog();
    void on_adult_review(const QString& state);
    void on_export_dataset();

  private:
    void build_ui();
    void rebuild_sets_list();
    void rebuild_images_list();
    void rebuild_catalog_table();
    void load_set_detail(const std::string& set_id);
    void load_image_preview(const SetImage& img);
    void set_status(const QString& msg);
    std::optional<SetImage> selected_image() const;
    void post_json_str(const std::string& path, const std::string& json_body,
                       std::function<void(bool, const std::string&, const QString&)> cb);
    void get_raw(const std::string& path,
                 std::function<void(bool, const QByteArray&, const QString&)> cb);

    std::string base_origin_{"http://127.0.0.1:8877"};
    std::string auth_header_;
    QNetworkAccessManager nam_;
#if RP_CURATE_HAS_API_CLIENT
    rp::dashboard::ApiClient* api_{nullptr};
#endif

    std::vector<SetSummary> sets_;
    std::optional<ArtSet> current_set_;
    std::vector<SetImage> visible_images_;
    std::vector<SetWarning> warnings_;
    std::optional<DiversitySpread> diversity_;
    std::vector<CatalogImage> catalog_images_;
    DashboardRole role_{DashboardRole::Overseer};

    QTabWidget* tabs_{nullptr};

    // Art sets tab
    QLineEdit* new_set_name_{nullptr};
    QListWidget* sets_list_{nullptr};
    QComboBox* bucket_filter_combo_{nullptr};
    QListWidget* images_list_{nullptr};
    QLabel* preview_label_{nullptr};
    QLabel* image_meta_label_{nullptr};
    QTextEdit* caption_edit_{nullptr};
    QLineEdit* tags_edit_{nullptr};
    QSpinBox* rating_spin_{nullptr};
    QCheckBox* promote_adult_check_{nullptr};
    QLabel* analysis_label_{nullptr};
    QLabel* status_label_{nullptr};
    rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
    int in_flight_ = 0;

    // Catalog curate tab
    QLabel* role_label_{nullptr};
    QComboBox* catalog_state_combo_{nullptr};
    QTableWidget* catalog_table_{nullptr};
    QLineEdit* export_name_edit_{nullptr};
    QLineEdit* trigger_edit_{nullptr};
    QLabel* trigger_preview_label_{nullptr};
    QComboBox* purpose_combo_{nullptr};
    QCheckBox* export_adult_check_{nullptr};
    QLabel* catalog_status_label_{nullptr};
};

#if RP_CURATE_HAS_CORE_SCREEN
class CurateScreen : public rp::dashboard::Screen {
  public:
    explicit CurateScreen(QWidget* parent = nullptr);

    rp::dashboard::ScreenDescriptor descriptor() const override;
    QWidget* widget() override;
    void attach(const rp::dashboard::ScreenContext& ctx) override;
    void on_activated(const rp::dashboard::NavigationRequest& request) override;
    void on_deactivated() override;

    CurateWidget* curate_widget() { return widget_; }

  private:
    QWidget* parent_{nullptr};
    CurateWidget* widget_{nullptr};
    rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::curate
