#include "screens/stitch/stitch_screen.hpp"
#include "screens/stitch/workspace_screen.hpp"

#include <QApplication>
#include <QTabWidget>
#include <cassert>
#include <clocale>
#include "support/isolated_settings.hpp"

using namespace rp::dashboard::stitch;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
    qputenv("QT_QPA_PLATFORM", "offscreen");
    QApplication app(argc, argv);
    std::setlocale(LC_NUMERIC, "C");

    rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
        rp::dashboard::validate_control_url("http://127.0.0.1:1").url, {}});
    StitchWidget stitch;
    stitch.set_api_client(&api);
    stitch.apply_inputs_param("#/stitch?inputs=/tmp/a.png,/tmp/b.png&mode=panorama");
    assert(stitch.form_state().inputs.size() == 2);
    assert(stitch.form_state().mode == StitchMode::Panorama);

    StitchWorkspaceWidget ws;
    ws.set_api_client(&api);
    assert(ws.feature_tabs()->count() == 5);
    ws.apply_workspace_json(R"({
      "output_path": "/tmp/pan_stitch1.png",
      "adjustments": {
        "frames": [
          {"index": 0, "path": "/tmp/f0.png", "enabled": true, "base_tx": 0, "base_ty": 0, "base_scale": 1, "dtx": 0, "dty": 0, "dscale": 0},
          {"index": 1, "path": "/tmp/f1.png", "enabled": true, "base_tx": 100, "base_ty": 0, "base_scale": 1, "dtx": 0, "dty": 0, "dscale": 0}
        ]
      },
      "match_graph": {
        "edges": [
          {"src_index": 0, "dst_index": 1, "span": 1, "ncc_peak": 0.91, "valid": true, "inlier": true}
        ]
      }
    })");
    assert(ws.data().frames.size() == 2);
    assert(ws.current_validation().ok());
    ws.start_blind_ab("/tmp/pan_stitch1.png", "/tmp/pan_stitch2.png", false);
    assert(ws.blind_ab().active && !ws.blind_ab().revealed);
    ws.record_blind_ab_rating("A", 4, 2, false, false, false, false, "crisp");
    ws.reveal_blind_ab();
    assert(ws.blind_ab().revealed && ws.blind_ab().winner_identity() == "pan_stitch1.png");

    return 0;
}
