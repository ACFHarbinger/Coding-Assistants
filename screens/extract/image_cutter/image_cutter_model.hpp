#pragma once

#include "dashboard/core/json/json_util.hpp"

#include <string>
#include <vector>

namespace rp::dashboard::extract {

enum class SheetArrangement {
    Vertical,
    Horizontal,
    Grid,
};

struct ImageCutterConfig {
    std::string source_path;
    std::string out_dir;
    SheetArrangement arrangement{SheetArrangement::Grid};
    int frame_w{256};
    int frame_h{256};
    int offset_x{0};
    int offset_y{0};
    int spacing_x{0};
    int spacing_y{0};
    bool include_partial{false};

    void sanitize();
    json_util::JsonValue to_json() const;
    static ImageCutterConfig from_json(const json_util::JsonValue& v);
};

struct SheetCutRect {
    int index{0};       // 1-based output frame index
    int x{0};
    int y{0};
    int w{0};
    int h{0};
    bool partial{false};
    std::string filename;  // "{stem}_f{NNN}.png"
};

std::string to_string(SheetArrangement arr);
SheetArrangement parse_sheet_arrangement(const std::string& raw);

// Computes all cut rectangles on a strip or grid image (parity row 115).
std::vector<SheetCutRect> compute_sheet_cut_rects(int img_w,
                                                  int img_h,
                                                  const ImageCutterConfig& cfg);

}  // namespace rp::dashboard::extract
