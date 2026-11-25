#include "export/export_panel.hpp"
#include "gallery/gallery_panel.hpp"
#include "gallery/lightbox_dialog.hpp"
#include "options/options_panel.hpp"
#include "queue/queue_panel.hpp"
#include "recents/recents_panel.hpp"

#include <QApplication>
#include <cassert>

using namespace rp::desk::extract;

int main(int argc, char** argv) {
    qputenv("QT_QPA_PLATFORM", "offscreen");
    QApplication app(argc, argv);

    ExtractOptionsPanel options_panel;
    ExtractExportPanel export_panel;
    ExtractQueuePanel queue_panel;
    ExtractRecentsPanel recents_panel;
    ExtractGalleryPanel gallery_panel;
    LightboxDialog lightbox;

    ExtractSettings settings;
    settings.gif_colors = 64;
    settings.thumb_size = 192;
    options_panel.set_settings(settings);
    export_panel.set_settings(settings);
    gallery_panel.set_thumbnail_size(settings.thumb_size);
    assert(gallery_panel.thumbnail_size() == 192);

    std::vector<GalleryItem> items = {
        {"0", 0, "frame_01.png", "/tmp/frame_01.png", "", "", 1000, "v0", "image", 123, 1.0, ""},
        {"1", 1, "frame_02.png", "/tmp/frame_02.png", "", "", 2000, "v0", "image", 456, 2.0, ""},
    };
    gallery_panel.set_items(items, "run-smoke");
    assert(gallery_panel.visible_items().size() == 2);
    lightbox.open_items(items, 0);
    assert(lightbox.state().total_count == 2);

    return 0;
}
