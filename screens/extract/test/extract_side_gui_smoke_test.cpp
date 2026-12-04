#include "export/export_panel.hpp"
#include "export/frame_picker_dialog.hpp"
#include "folder/folder_media_grid.hpp"
#include "gallery/gallery_panel.hpp"
#include "gallery/lightbox_dialog.hpp"
#include "image_cutter/image_cutter_panel.hpp"
#include "options/options_panel.hpp"
#include "queue/queue_panel.hpp"
#include "recents/recents_panel.hpp"

#include <QApplication>
#include <QCoreApplication>
#include <QImage>
#include <QKeyEvent>
#include <cassert>
#include <filesystem>
#include "dashboard/util/isolated_settings.hpp"

using namespace rp::dashboard::extract;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
    qputenv("QT_QPA_PLATFORM", "offscreen");
    QApplication app(argc, argv);

    ExtractOptionsPanel options_panel;
    ExtractExportPanel export_panel;
    ExtractQueuePanel queue_panel;
    ExtractRecentsPanel recents_panel;
    ExtractGalleryPanel gallery_panel;
    LightboxDialog lightbox;
    FolderMediaGridWidget folder_grid;
    ImageCutterPanel image_cutter;

    ExtractSettings settings;
    settings.gif_colors = 64;
    settings.thumb_size = 192;
    options_panel.set_settings(settings);
    export_panel.set_settings(settings);
    gallery_panel.set_thumbnail_size(settings.thumb_size);
    assert(gallery_panel.thumbnail_size() == 192);

    // Queue execution mode smoke (row 85)
    queue_panel.set_execution_mode(QueueExecutionMode::Parallel, 3);
    assert(queue_panel.model().execution_mode() == QueueExecutionMode::Parallel);
    assert(queue_panel.model().parallel_workers() == 3);

    // Gallery compare signal smoke (row 108)
    std::vector<GalleryItem> items = {
        {"0", 0, "frame_01.png", "/tmp/frame_01.png", "", "", 1000, "v0", "image", 123, 1.0, ""},
        {"1", 1, "frame_02.png", "/tmp/frame_02.png", "", "", 2000, "v0", "image", 456, 2.0, ""},
    };
    gallery_panel.set_items(items, "run-smoke");
    assert(gallery_panel.visible_items().size() == 2);
    QString cmp_a, cmp_b;
    QObject::connect(&gallery_panel, &ExtractGalleryPanel::compare_selected_requested,
                     [&](const QString& a, const QString& b) { cmp_a = a; cmp_b = b; });
    gallery_panel.select_indices({0, 1});
    gallery_panel.trigger_compare_selected();
    assert(cmp_a == "/tmp/frame_01.png" && cmp_b == "/tmp/frame_02.png");

    lightbox.open_items(items, 0);
    assert(lightbox.state().total_count == 2);
    // Image-Toolkit preview is a non-modal Window; Esc exits fullscreen first.
    assert(lightbox.is_independent_window());
    {
      QKeyEvent f_press(QEvent::KeyPress, Qt::Key_F, Qt::NoModifier);
      QCoreApplication::sendEvent(&lightbox, &f_press);
      assert(lightbox.state().fullscreen);
      QKeyEvent esc_press(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
      QCoreApplication::sendEvent(&lightbox, &esc_press);
      assert(!lightbox.state().fullscreen);
    }

    // Frame picker dialog smoke (row 60)
    FramePickerDialog picker("", 10000, 24.0, 2000);
    assert(picker.selected_frame_index() == 48);
    picker.set_frame_index(72);
    assert(picker.selected_time_ms() == 3000);

    // Image sheet cutter smoke (row 115)
    namespace fs = std::filesystem;
    const fs::path tmp = fs::temp_directory_path() / "rp_extract_gui_smoke_sheet";
    fs::remove_all(tmp);
    fs::create_directories(tmp);
    const fs::path sheet_png = tmp / "sprite_sheet.png";
    QImage sheet(200, 100, QImage::Format_RGBA8888);
    sheet.fill(Qt::blue);
    assert(sheet.save(QString::fromStdString(sheet_png.string()), "PNG"));
    ImageCutterConfig ic;
    ic.source_path = sheet_png.string();
    ic.out_dir = (tmp / "out").string();
    ic.arrangement = SheetArrangement::Horizontal;
    ic.frame_w = 100;
    ic.frame_h = 100;
    image_cutter.set_config(ic);
    assert(image_cutter.planned_rect_count() == 2);
    fs::remove_all(tmp);

    return 0;
}
