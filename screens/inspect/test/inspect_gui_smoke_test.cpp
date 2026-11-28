#include "inspect_screen.hpp"

#include <QApplication>
#include <QColor>
#include <QImage>
#include <cassert>
#include <clocale>

using namespace rp::dashboard::inspect;

int main(int argc, char** argv) {
    if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
    }
    QApplication app(argc, argv);
    std::setlocale(LC_NUMERIC, "C");

    InspectWidget w;
    w.set_base_url("http://127.0.0.1:1");
    QImage a(32, 32, QImage::Format_RGBA8888);
    QImage b(32, 32, QImage::Format_RGBA8888);
    a.fill(QColor(80, 120, 180));
    b.fill(QColor(100, 120, 180));
    w.load_images_direct(a, b, InspectRef{"concepts", "a.png"}, InspectRef{"concepts", "b.png"});
    assert(w.metrics().has_value());
    assert(w.metrics()->mae > 0.0);

    w.canvas()->set_mode(Mode::Swipe);
    w.canvas()->set_mode(Mode::Diff);
    w.canvas()->set_mode(Mode::Edges);
    w.canvas()->set_mode(Mode::Side);
    return 0;
}
