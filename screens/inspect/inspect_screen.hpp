#pragma once

#include "inspect_model.hpp"
#include "../common/screen_status_strip.hpp"

#include <QImage>
#include <QNetworkAccessManager>
#include <QWidget>

#include <memory>
#include <optional>
#include <string>

#if __has_include("dashboard/core/screen.h")
#include "dashboard/core/screen.h"
#define RP_INSPECT_HAS_CORE_SCREEN 1
#else
#define RP_INSPECT_HAS_CORE_SCREEN 0
#endif

#if __has_include("dashboard/core/api/api_client.hpp")
#include "dashboard/core/api/api_client.hpp"
#define RP_INSPECT_HAS_API_CLIENT 1
#else
#define RP_INSPECT_HAS_API_CLIENT 0
#endif

class QComboBox;
class QLabel;
class QLineEdit;
class QSlider;
class QSpinBox;
class QTimer;

namespace rp::dashboard::inspect {

class InspectCanvasWidget : public QWidget {
    Q_OBJECT

  public:
    explicit InspectCanvasWidget(QWidget* parent = nullptr);

    void set_images(const QImage& a, const QImage& b);
    void set_mode(Mode mode);
    void set_swipe_ratio(double ratio);  // 0..1
    void set_diff_gain(double gain);     // 1..16
    void fit_to_viewport();
    void zoom_actual();
    void toggle_blink();

    Mode mode() const { return mode_; }
    const View& view() const { return view_; }
    const std::optional<DiffMetrics>& metrics() const { return metrics_; }

  signals:
    void pixel_probed(const QString& text);
    void metrics_updated(const QString& text);

  protected:
    void paintEvent(QPaintEvent* event) override;
    void wheelEvent(QWheelEvent* event) override;
    void mousePressEvent(QMouseEvent* event) override;
    void mouseMoveEvent(QMouseEvent* event) override;
    void mouseReleaseEvent(QMouseEvent* event) override;
    void resizeEvent(QResizeEvent* event) override;

  private:
    static Img to_core_img(const QImage& qimg);
    static QImage from_core_img(const Img& img);
    void recompute_derived();

    QImage img_a_;
    QImage img_b_;
    Img core_a_;
    Img core_b_;
    QImage diff_img_;
    QImage edges_img_;
    std::optional<DiffMetrics> metrics_;

    Mode mode_{Mode::Side};
    View view_{};
    double swipe_ratio_{0.5};
    double diff_gain_{4.0};
    bool blink_show_b_{false};
    bool dragging_{false};
    QPointF last_mouse_;
};

class InspectWidget : public QWidget {
    Q_OBJECT

  public:
    explicit InspectWidget(QWidget* parent = nullptr);

    void set_base_url(const std::string& origin, const std::string& auth_header = "");
#if RP_INSPECT_HAS_API_CLIENT
    void set_api_client(rp::dashboard::ApiClient* api);
#endif

    void load_local_pair(const QString& path_a, const QString& path_b);
    void load_images_direct(const QImage& a, const QImage& b,
                            const std::optional<InspectRef>& ref_a = std::nullopt,
                            const std::optional<InspectRef>& ref_b = std::nullopt);
    void apply_navigation_params(const std::optional<InspectRef>& a,
                                 const std::optional<InspectRef>& b,
                                 const std::string& worktree);
    // Re-applies the stored refs (health re-activation), or shows the empty
    // state when no comparison has been loaded yet (#252).
    void reload_current();
    void set_mode(Mode mode);

    InspectCanvasWidget* canvas() { return canvas_; }
    const std::optional<DiffMetrics>& metrics() const { return canvas_->metrics(); }

  signals:
    void status_message(const QString& msg);

  protected:
    void keyPressEvent(QKeyEvent* event) override;

  private slots:
    void on_browse_a();
    void on_browse_b();
    void on_load_refs();
    void on_submit_verdict(const QString& verdict);

  private:
    void build_ui();
    void fetch_ref(bool is_a, const InspectRef& ref);
    void set_status(const QString& msg);

    std::string base_origin_{"http://127.0.0.1:8877"};
    std::string auth_header_;
    std::string worktree_;
    QNetworkAccessManager nam_;
#if RP_INSPECT_HAS_API_CLIENT
    rp::dashboard::ApiClient* api_{nullptr};
#endif

    std::optional<InspectRef> ref_a_;
    std::optional<InspectRef> ref_b_;
    QImage img_a_;
    QImage img_b_;

    QLineEdit* a_edit_{nullptr};
    QLineEdit* b_edit_{nullptr};
    QComboBox* mode_combo_{nullptr};
    QSlider* swipe_slider_{nullptr};
    QSpinBox* gain_spin_{nullptr};
    QTimer* blink_timer_{nullptr};
    InspectCanvasWidget* canvas_{nullptr};
    QLabel* metrics_label_{nullptr};
    QLabel* probe_label_{nullptr};
    QComboBox* score_combo_{nullptr};
    QLineEdit* note_edit_{nullptr};
    QLabel* status_label_{nullptr};
    rp::dashboard::common::ScreenStatusStrip* status_strip_ = nullptr;
    int in_flight_ = 0;
};

#if RP_INSPECT_HAS_CORE_SCREEN
class InspectScreen : public rp::dashboard::Screen {
  public:
    explicit InspectScreen(QWidget* parent = nullptr);

    rp::dashboard::ScreenDescriptor descriptor() const override;
    QWidget* widget() override;
    void attach(const rp::dashboard::ScreenContext& ctx) override;
    void on_activated(const rp::dashboard::NavigationRequest& request) override;
    void on_deactivated() override;

    InspectWidget* inspect_widget() { return widget_; }

  private:
    QWidget* parent_{nullptr};
    InspectWidget* widget_{nullptr};
    rp::dashboard::ScreenContext ctx_{};
};
#endif

}  // namespace rp::dashboard::inspect
