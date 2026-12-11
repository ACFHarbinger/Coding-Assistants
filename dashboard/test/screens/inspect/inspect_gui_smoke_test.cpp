#include "screens/inspect/inspect_screen.hpp"

#include <QApplication>
#include <QColor>
#include <QEventLoop>
#include <QImage>
#include <QMouseEvent>
#include <QTimer>
#include <cassert>
#include <clocale>
#include <cmath>
#include "support/isolated_settings.hpp"

using namespace rp::dashboard::inspect;

namespace {

QImage grab_canvas(InspectCanvasWidget* canvas) {
    QApplication::processEvents();
    return canvas->grab().toImage().convertToFormat(QImage::Format_RGBA8888);
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
    if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
    }
    QApplication app(argc, argv);
    std::setlocale(LC_NUMERIC, "C");

    rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
        rp::dashboard::validate_control_url("http://127.0.0.1:1").url, {}});
    InspectWidget w;
    w.set_api_client(&api);
    w.resize(640, 480);
    w.show();
    QApplication::processEvents();

    // Differing synthetic pair:
    // Image A: rich warm red background + white square in upper-left (y=12..36, x=15..45).
    // Image B: rich cool blue background + white square in upper-right (y=12..36, x=75..105).
    // The lower band (y=48..72) is pure solid red in A and pure solid blue in B.
    QImage a(120, 80, QImage::Format_RGBA8888);
    QImage b(120, 80, QImage::Format_RGBA8888);
    a.fill(QColor(210, 45, 40));
    b.fill(QColor(40, 85, 220));
    for (int y = 12; y < 36; ++y) {
        for (int x = 15; x < 45; ++x) a.setPixelColor(x, y, QColor(245, 245, 245));
        for (int x = 75; x < 105; ++x) b.setPixelColor(x, y, QColor(245, 245, 245));
    }

    w.load_images_direct(a, b, InspectRef{"concepts", "a.png"}, InspectRef{"concepts", "b.png"});
    assert(w.metrics().has_value());
    assert(w.metrics()->mae > 50.0);

    auto* canvas = w.canvas();
    const int cw = canvas->width();
    const int ch = canvas->height();
    assert(cw >= 320 && ch >= 200);
    // Sample Y in the pure solid lower band (avoids badges at top and white squares in upper half).
    const int sample_y = static_cast<int>(ch * 0.72);

    // 1. Side-by-side: left panel shows warm red (A), right panel shows cool blue (B).
    w.set_mode(Mode::Side);
    {
        const QImage snap = grab_canvas(canvas);
        const QColor left_px = snap.pixelColor(cw / 4, sample_y);
        const QColor right_px = snap.pixelColor((cw * 3) / 4, sample_y);
        assert(left_px.red() > left_px.blue() + 100);
        assert(right_px.blue() > right_px.red() + 100);
    }

    // 2. Swipe: left of divider shows A (red), right of divider shows B (blue),
    //    and dragging the divider on the canvas actually moves split_x & updates pixels!
    w.set_mode(Mode::Swipe);
    canvas->set_swipe_ratio(0.5);
    {
        const QImage snap = grab_canvas(canvas);
        const QColor left_px = snap.pixelColor(cw / 4, sample_y);
        const QColor right_px = snap.pixelColor((cw * 3) / 4, sample_y);
        assert(left_px.red() > left_px.blue() + 100);
        assert(right_px.blue() > right_px.red() + 100);
    }
    {
        // Drag divider from 50% to 75% using real QMouseEvent press/move/release.
        const QPointF start(canvas->swipe_split_x(), ch / 2.0);
        const QPointF end(cw * 0.75, ch / 2.0);
        QMouseEvent press(QEvent::MouseButtonPress, start, start, Qt::LeftButton, Qt::LeftButton, Qt::NoModifier);
        QMouseEvent move(QEvent::MouseMove, end, end, Qt::NoButton, Qt::LeftButton, Qt::NoModifier);
        QMouseEvent release(QEvent::MouseButtonRelease, end, end, Qt::LeftButton, Qt::NoButton, Qt::NoModifier);
        QApplication::sendEvent(canvas, &press);
        QApplication::sendEvent(canvas, &move);
        QApplication::sendEvent(canvas, &release);
        assert(std::fabs(canvas->swipe_ratio() - 0.75) < 0.03);
        const QImage snap = grab_canvas(canvas);
        // At 62% width (between old 50% and new 75%), pixel must now be A (red), not B (blue)!
        const QColor mid_right = snap.pixelColor(static_cast<int>(cw * 0.62), sample_y);
        assert(mid_right.red() > mid_right.blue() + 100);
    }

    // 3. Blink: set_mode(Mode::Blink) starts the interval timer and automatically flips pixels between A and B.
    w.set_blink_interval_ms(100);
    w.set_mode(Mode::Blink);
    assert(w.blink_timer_active());
    canvas->set_blink_show_b(false);
    const QColor blink_a = grab_canvas(canvas).pixelColor(cw / 2, sample_y);
    assert(blink_a.red() > blink_a.blue() + 100);
    {
        // Wait for the real QTimer interval to fire and flip Blink from A -> B.
        QEventLoop loop;
        QObject::connect(canvas, &InspectCanvasWidget::blink_toggled, &loop, &QEventLoop::quit);
        QTimer::singleShot(1000, &loop, &QEventLoop::quit);
        loop.exec();
    }
    assert(canvas->blink_show_b());
    const QColor blink_b = grab_canvas(canvas).pixelColor(cw / 2, sample_y);
    assert(blink_b.blue() > blink_b.red() + 100);
    w.pause_for_deactivation();
    assert(!w.blink_timer_active());
    w.resume_for_activation();
    assert(w.blink_timer_active());

    // 4. Difference: both Heatmap and Amplified Abs Diff produce hot non-background diff pixels.
    w.set_mode(Mode::Diff);
    assert(!w.blink_timer_active());
    w.set_diff_style(DiffStyle::Heatmap);
    w.set_diff_gain(4);
    {
        const QImage snap = grab_canvas(canvas);
        const QColor center = snap.pixelColor(cw / 2, sample_y);
        // Large RGB diff (|210-40|=170, |40-220|=180) at 4x gain saturates red!
        assert(center.red() > 220 && center.blue() < 30);
    }
    w.set_diff_style(DiffStyle::AbsDiff);
    w.set_diff_gain(1);
    {
        const QImage snap = grab_canvas(canvas);
        const QColor center = snap.pixelColor(cw / 2, sample_y);
        // |210-40|=170 R, |45-85|=40 G, |40-220|=180 B at 1x gain.
        assert(center.red() > 140 && center.blue() > 150 && center.green() < 80);
    }

    // 5. Edges: Overlay shows cyan on A's square edge and coral on B's square edge.
    w.set_mode(Mode::Edges);
    w.set_edge_style(EdgeStyle::Overlay);
    {
        const QImage snap = grab_canvas(canvas);
        int cyan_hits = 0;
        int coral_hits = 0;
        for (int y = 40; y < ch - 20; y += 2) {
            for (int x = 10; x < cw - 10; x += 2) {
                const QColor c = snap.pixelColor(x, y);
                if (c.blue() > c.red() + 80 && c.green() > c.red() + 80) ++cyan_hits;
                if (c.red() > c.green() + 80 && c.red() > c.blue() + 60) ++coral_hits;
            }
        }
        assert(cyan_hits > 10 && coral_hits > 10);
    }

    w.set_mode(Mode::Side);
    return 0;
}
