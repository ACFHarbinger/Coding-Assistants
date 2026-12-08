#include "screens/extract/export/export_panel.hpp"
#include "screens/extract/export/frame_picker_dialog.hpp"
#include "screens/extract/folder/folder_media_grid.hpp"
#include "screens/extract/gallery/gallery_panel.hpp"
#include "screens/extract/gallery/lightbox_dialog.hpp"
#include "screens/extract/image_cutter/image_cutter_panel.hpp"
#include "screens/extract/options/options_panel.hpp"
#include "screens/extract/queue/queue_panel.hpp"
#include "screens/extract/recents/recents_panel.hpp"

#include <QApplication>
#include <QCoreApplication>
#include <QImage>
#include <QKeyEvent>
#include <cassert>
#include <filesystem>
#include <fstream>
#include "support/isolated_settings.hpp"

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

    // FolderMediaGridWidget filter, extracted-only toggle, and thumbnail size smoke (Lane 31)
    {
        namespace fs = std::filesystem;
        const fs::path ftmp = fs::temp_directory_path() / "rp_extract_folder_grid_smoke";
        fs::remove_all(ftmp);
        fs::create_directories(ftmp / "videos");
        fs::create_directories(ftmp / "out" / "ep02");
        fs::create_directories(ftmp / "thumbs");
        {
            std::ofstream(ftmp / "videos" / "ep01.mp4") << "v1";
            std::ofstream(ftmp / "videos" / "ep02.mp4") << "v2";
            std::ofstream(ftmp / "videos" / "bonus_clip.mp4") << "v3";
            std::ofstream(ftmp / "out" / "ep02" / "f001.png") << "img";
        }
        folder_grid.set_folder((ftmp / "videos").string(), (ftmp / "out").string(),
                               (ftmp / "thumbs").string());
        assert(folder_grid.video_count() == 3);
        assert(folder_grid.visible_video_count() == 3);
        folder_grid.set_filter_text("ep");
        assert(folder_grid.visible_video_count() == 2);
        folder_grid.set_extracted_only(true);
        assert(folder_grid.visible_video_count() == 1);
        folder_grid.set_extracted_only(false);
        folder_grid.set_filter_text("");
        assert(folder_grid.visible_video_count() == 3);
        folder_grid.set_thumbnail_width(160);
        assert(folder_grid.thumbnail_width() == 160);
        folder_grid.set_active_video_path(
            QString::fromStdString((ftmp / "videos" / "ep01.mp4").string()));
        fs::remove_all(ftmp);
    }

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
