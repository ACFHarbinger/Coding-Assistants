#include "extract_screen.hpp"

#include <QApplication>
#include <QStackedWidget>
#include <QWidget>

#include <cassert>
#include <filesystem>
#include <iostream>

#if RP_EXTRACT_HAS_CORE_SCREEN
#include "desk/core/settings_store.hpp"
#endif

using namespace rp::desk::extract;

int main(int argc, char** argv) {
    if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
    }
    QApplication app(argc, argv);

    namespace fs = std::filesystem;
    const fs::path tmp = fs::temp_directory_path() / "rp_extract_screen_gui_smoke";
    fs::remove_all(tmp);
    fs::create_directories(tmp / "episodes");

    // 1. Mount unified ExtractScreen inside a QStackedWidget alongside another screen
    QStackedWidget stack;
    auto* other_screen = new QWidget(&stack);
    stack.addWidget(other_screen);

#if RP_EXTRACT_HAS_CORE_SCREEN
    rp::desk::SettingsStore settings(tmp / "native_settings.json");
    auto screen = create_extract_screen(&stack);
    assert(screen->descriptor().id == "extract");

    std::string navigated_to;
    std::string navigated_inputs;
    rp::desk::ScreenContext ctx;
    ctx.settings = &settings;
    ctx.data_root = tmp.string();
    ctx.navigate = [&](const rp::desk::NavigationRequest& req) {
        navigated_to = req.screen_id;
        auto it = req.params.find("inputs");
        if (it != req.params.end()) navigated_inputs = it->second;
    };
    screen->attach(ctx);

    auto* extract_w = dynamic_cast<ExtractScreenWidget*>(screen->widget());
    assert(extract_w != nullptr);
    stack.addWidget(extract_w);
    stack.setCurrentWidget(extract_w);
    screen->on_activated({"extract", {}});

    // 2. Simulate drag-and-drop of two local video paths (plus an ignored .txt file)
    const QString vid1 = QString::fromStdString((tmp / "ep01.mp4").string());
    const QString vid2 = QString::fromStdString((tmp / "ep02.mkv").string());
    extract_w->open_dropped_paths({vid1, QString::fromStdString((tmp / "notes.txt").string()), vid2});
    assert(extract_w->active_source_path() == vid2);
    assert(extract_w->player()->session().tabs().size() == 2);
    assert(extract_w->options_panel()->options().source == vid2.toStdString());

    // 3. Configure options, settings, right tab, and On Hold queue item
    ExtractOptionsState opts = extract_w->options_panel()->options();
    opts.mode = ExtractMode::MpDecimate;
    opts.interval = 3;
    opts.range = TimeRangeMs{1000, 9000};
    extract_w->options_panel()->set_options(opts);
    extract_w->queue_panel()->add_hold_item(opts, HoldKind::Extract, 30000, "2026-11-25T12:00:00Z");
    extract_w->side_tabs()->setCurrentIndex(2);  // Queue tab

    // 4. CRITICAL PARITY CHECK (#223): switch screens Extract -> Other -> Extract -> Other -> Extract
    //    Selected video, tabs, options, queue, and right tab MUST survive intact!
    screen->on_deactivated();
    stack.setCurrentWidget(other_screen);
    app.processEvents();

    stack.setCurrentWidget(extract_w);
    screen->on_activated({"extract", {}});
    app.processEvents();

    assert(extract_w->active_source_path() == vid2);
    assert(extract_w->player()->session().tabs().size() == 2);
    assert(extract_w->options_panel()->options().mode == ExtractMode::MpDecimate);
    assert(extract_w->options_panel()->options().interval == 3);
    assert(extract_w->queue_panel()->model().hold_items().size() == 1);
    assert(extract_w->side_tabs()->currentIndex() == 2);

    // 5. Verify Send to Stitcher emits ScreenContext::navigate("stitch", {"inputs": ...})
    std::vector<GalleryItem> frames = {
        {"0", 0, "f0.png", "/tmp/f0.png", "", "", 1000, "v0", "image", 100, 1.0, ""},
        {"1", 1, "f1.png", "/tmp/f1.png", "", "", 2000, "v0", "image", 100, 2.0, ""},
    };
    extract_w->gallery_panel()->set_items(frames, "run77");
    emit extract_w->gallery_panel()->send_to_stitch_requested("run77:0,1");
    assert(navigated_to == "stitch");
    assert(navigated_inputs == "run77:0,1");

    // 6. Verify persisted session restores into a brand-new ExtractScreen (app restart simulation)
    assert(screen->can_close());
    rp::desk::SettingsStore reloaded(tmp / "native_settings.json");
    assert(reloaded.load());
    auto screen2 = create_extract_screen();
    rp::desk::ScreenContext ctx2;
    ctx2.settings = &reloaded;
    ctx2.data_root = tmp.string();
    screen2->attach(ctx2);
    auto* extract_w2 = dynamic_cast<ExtractScreenWidget*>(screen2->widget());
    assert(extract_w2->active_source_path() == vid2);
    assert(extract_w2->options_panel()->options().mode == ExtractMode::MpDecimate);
    assert(extract_w2->queue_panel()->model().hold_items().size() == 1);
    assert(extract_w2->side_tabs()->currentIndex() == 2);
#endif

    fs::remove_all(tmp);
    std::cout << "extract_screen_gui_smoke_test: ALL PASSED\n";
    return 0;
}
