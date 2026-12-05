#pragma once

#include "gallery_core_model.hpp"
#include "../common/layout_store.hpp"
#include "../common/screen_status_strip.hpp"

#include <QNetworkAccessManager>
#include <QWidget>

#include <memory>
#include <string>

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_GALLERY_HAS_CORE_SCREEN 1
#else
#define RP_GALLERY_HAS_CORE_SCREEN 0
#endif

#if __has_include("dashboard/core/api/api_client.hpp")
#include "dashboard/core/api/api_client.hpp"
#define RP_GALLERY_HAS_API_CLIENT 1
#else
#define RP_GALLERY_HAS_API_CLIENT 0
#endif

class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QSplitter;

namespace rp::dashboard::gallery {

class GalleryWidget : public QWidget {
    Q_OBJECT

  public:
    explicit GalleryWidget(QWidget* parent = nullptr);

    void set_base_url(const std::string& origin, const std::string& auth_header = "");
#if RP_GALLERY_HAS_API_CLIENT
    void set_api_client(rp::dashboard::ApiClient* api);
#endif

    void load_dir(const std::string& rel = "", const std::string& worktree = "");
    void apply_listing_json(const std::string& body);
    const GalleryBrowserState& browser() const { return browser_; }
    void reset_layout_state();
    QSplitter* splitter() const { return splitter_; }
    QString current_search_filter() const;
    QString current_sort_order() const;
    void set_filter_and_sort(const QString& search, const QString& sort_order);
    QString showing_count_text() const;
    QString empty_state_text() const;
    QString breadcrumb_text() const;
    QString breadcrumb_full_text() const;

  signals:
    void status_message(const QString& msg);

  private slots:
    void on_up_clicked();
    void on_dir_activated();
    void on_image_selected();
    void on_prev_image();
    void on_next_image();
    void on_query_changed(const QString& text);

  private:
    void build_ui();
    void rebuild_views();
    void refresh_current();
    void fetch_current_image();
    void set_status(const QString& msg);

    std::string base_origin_{"http://127.0.0.1:8877"};
    std::string auth_header_;
    std::string worktree_;
    QNetworkAccessManager nam_;
#if RP_GALLERY_HAS_API_CLIENT
    rp::dashboard::ApiClient* api_{nullptr};
#endif

    GalleryBrowserState browser_;
    std::vector<GalleryImageEntry> displayed_images_;
    bool listing_ready_{false};
    QLabel* breadcrumb_label_{nullptr};
    QLabel* count_label_{nullptr};
    QLabel* empty_label_{nullptr};
    QPushButton* up_btn_{nullptr};
    QLineEdit* search_edit_{nullptr};
    QComboBox* sort_combo_{nullptr};
    QSplitter* splitter_{nullptr};
    bool restoring_layout_{false};
    QListWidget* dirs_list_{nullptr};
    QListWidget* images_list_{nullptr};
    QLabel* viewer_label_{nullptr};
    QLabel* viewer_meta_{nullptr};
    QLabel* status_label_{nullptr};
    rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
    int in_flight_ = 0;
};

#if RP_GALLERY_HAS_CORE_SCREEN
class GalleryScreen : public rp::dashboard::Screen {
  public:
    explicit GalleryScreen(QWidget* parent = nullptr);

    rp::dashboard::ScreenDescriptor descriptor() const override;
    QWidget* widget() override;
    void attach(const rp::dashboard::ScreenContext& ctx) override;
    void on_activated(const rp::dashboard::NavigationRequest& request) override;
    void on_deactivated() override;
    void on_layout_reset() override;
    std::vector<rp::dashboard::ShortcutHint> shortcuts() const override;

    GalleryWidget* gallery_widget() { return widget_; }

  private:
    QWidget* parent_{nullptr};
    GalleryWidget* widget_{nullptr};
    rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::gallery
