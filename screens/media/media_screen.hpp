#pragma once

#include "media_core_model.hpp"
#include "../common/layout_store.hpp"
#include "../common/screen_status_strip.hpp"

#include <QNetworkAccessManager>
#include <QWidget>

#include <map>
#include <memory>
#include <string>
#include <vector>

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_MEDIA_HAS_CORE_SCREEN 1
#else
#define RP_MEDIA_HAS_CORE_SCREEN 0
#endif

#if __has_include("dashboard/core/api/api_client.hpp")
#include "dashboard/core/api/api_client.hpp"
#define RP_MEDIA_HAS_API_CLIENT 1
#else
#define RP_MEDIA_HAS_API_CLIENT 0
#endif

class QCheckBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QSpinBox;
class QSplitter;

namespace rp::dashboard::media {

class MediaWidget : public QWidget {
    Q_OBJECT

  public:
    explicit MediaWidget(QWidget* parent = nullptr);

    void set_base_url(const std::string& origin, const std::string& auth_header = "");
#if RP_MEDIA_HAS_API_CLIENT
    void set_api_client(rp::dashboard::ApiClient* api);
#endif

    void refresh_roots_and_list();
    void load_dir(const std::string& root, const std::string& rel = "", const std::string& worktree = "");
    void apply_roots_json(const std::string& body);
    void apply_listing_json(const std::string& body);
    void apply_unreviewed_json(const std::string& body);

    const MediaDirListing& listing() const { return listing_; }
    const std::vector<MediaFileEntry>& visible_files() const { return visible_files_; }
    void reset_layout_state();
    QSplitter* splitter() const { return splitter_; }
    QString current_kind_filter() const;
    bool current_unreviewed_only() const;
    QString current_search_filter() const;
    QString current_sort_order() const;
    void set_filters_and_sort(const QString& kind, bool unreviewed_only, const QString& search,
                              const QString& sort_order);
    QString showing_count_text() const;
    QString empty_state_text() const;
    QString path_text() const;
    QString path_full_text() const;

  signals:
    void open_in_inspect_requested(const QString& ref_a, const QString& worktree);
    void status_message(const QString& msg);

  private slots:
    void on_root_changed();
    void on_up_clicked();
    void on_dir_activated();
    void on_file_selected();
    void on_mark_dir_seen();
    void on_submit_verdict(const QString& verdict);
    void on_send_to_inspect();
    void rebuild_file_list();

  private:
    void build_ui();
    void fetch_file_preview_and_info(const MediaFileEntry& entry);
    void mark_file_seen(const MediaFileEntry& entry);
    void set_status(const QString& msg);
    std::optional<MediaFileEntry> selected_file() const;
    void get_raw(const std::string& path,
                 std::function<void(bool, const QByteArray&, const QString&)> cb);
    void post_json_val(const std::string& path, const JsonValue& payload,
                       std::function<void(bool, const std::string&, const QString&)> cb);

    std::string base_origin_{"http://127.0.0.1:8877"};
    std::string auth_header_;
    std::string current_root_{"concepts"};
    std::string current_dir_;
    std::string worktree_;
    QNetworkAccessManager nam_;
#if RP_MEDIA_HAS_API_CLIENT
    rp::dashboard::ApiClient* api_{nullptr};
#endif

    std::vector<MediaRootStatus> roots_;
    std::map<std::string, int> unreviewed_;
    MediaDirListing listing_;
    std::vector<MediaFileEntry> visible_files_;

    QComboBox* root_combo_{nullptr};
    QPushButton* up_btn_{nullptr};
    QLabel* path_label_{nullptr};
    QLabel* count_label_{nullptr};
    QLabel* empty_label_{nullptr};
    bool listing_ready_{false};
    QComboBox* kind_combo_{nullptr};
    QCheckBox* unrev_check_{nullptr};
    QLineEdit* search_edit_{nullptr};
    QComboBox* sort_combo_{nullptr};
    QSplitter* splitter_{nullptr};
    bool restoring_layout_{false};
    QListWidget* dirs_list_{nullptr};
    QListWidget* files_list_{nullptr};
    QLabel* preview_label_{nullptr};
    QLabel* info_label_{nullptr};
    QSpinBox* score_spin_{nullptr};
    QLineEdit* note_edit_{nullptr};
    QLabel* status_label_{nullptr};
    rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
    int in_flight_ = 0;
};

#if RP_MEDIA_HAS_CORE_SCREEN
class MediaScreen : public rp::dashboard::Screen {
  public:
    explicit MediaScreen(QWidget* parent = nullptr);

    rp::dashboard::ScreenDescriptor descriptor() const override;
    QWidget* widget() override;
    void attach(const rp::dashboard::ScreenContext& ctx) override;
    void on_activated(const rp::dashboard::NavigationRequest& request) override;
    void on_deactivated() override;
    void on_layout_reset() override;
    std::vector<rp::dashboard::ShortcutHint> shortcuts() const override;

    MediaWidget* media_widget() { return widget_; }

  private:
    QWidget* parent_{nullptr};
    MediaWidget* widget_{nullptr};
    rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::media
