#include "stitch_screen.hpp"
#include "workspace_screen.hpp"

#include <QApplication>
#include <cassert>

using namespace rp::desk::stitch;

int main(int argc, char** argv) {
    qputenv("QT_QPA_PLATFORM", "offscreen");
    QApplication app(argc, argv);

    StitchWidget stitch;
    stitch.apply_inputs_param("#/stitch?inputs=/tmp/a.png,/tmp/b.png&mode=panorama");
    assert(stitch.form_state().inputs.size() == 2);
    assert(stitch.form_state().mode == StitchMode::Panorama);

    StitchWorkspaceWidget ws;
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

    return 0;
}
