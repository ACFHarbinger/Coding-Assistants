#include "image_cutter_model.hpp"

#include "screens/extract/options/options_model.hpp"

#include <algorithm>
#include <cctype>
#include <cstdio>

namespace rp::dashboard::extract {

namespace {

std::string to_lower(std::string s) {
    for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

std::string format_cut_filename(const std::string& stem, int index_1based) {
    char buf[32];
    std::snprintf(buf, sizeof(buf), "_f%03d.png", index_1based);
    return (stem.empty() ? std::string("sheet") : stem) + buf;
}

}  // namespace

std::string to_string(SheetArrangement arr) {
    switch (arr) {
        case SheetArrangement::Vertical: return "vertical";
        case SheetArrangement::Horizontal: return "horizontal";
        case SheetArrangement::Grid: return "grid";
    }
    return "grid";
}

SheetArrangement parse_sheet_arrangement(const std::string& raw) {
    const std::string low = to_lower(raw);
    if (low == "vertical") return SheetArrangement::Vertical;
    if (low == "horizontal") return SheetArrangement::Horizontal;
    return SheetArrangement::Grid;
}

void ImageCutterConfig::sanitize() {
    frame_w = std::clamp(frame_w, 1, 16384);
    frame_h = std::clamp(frame_h, 1, 16384);
    offset_x = std::clamp(offset_x, 0, 16384);
    offset_y = std::clamp(offset_y, 0, 16384);
    spacing_x = std::clamp(spacing_x, 0, 4096);
    spacing_y = std::clamp(spacing_y, 0, 4096);
}

json_util::JsonValue ImageCutterConfig::to_json() const {
    ImageCutterConfig clean = *this;
    clean.sanitize();
    json_util::JsonObject obj;
    obj["source_path"] = clean.source_path;
    obj["out_dir"] = clean.out_dir;
    obj["arrangement"] = to_string(clean.arrangement);
    obj["frame_w"] = clean.frame_w;
    obj["frame_h"] = clean.frame_h;
    obj["offset_x"] = clean.offset_x;
    obj["offset_y"] = clean.offset_y;
    obj["spacing_x"] = clean.spacing_x;
    obj["spacing_y"] = clean.spacing_y;
    obj["include_partial"] = clean.include_partial;
    return json_util::JsonValue(std::move(obj));
}

ImageCutterConfig ImageCutterConfig::from_json(const json_util::JsonValue& v) {
    ImageCutterConfig c;
    if (const auto* f = v.find("source_path")) c.source_path = f->as_string();
    if (const auto* f = v.find("out_dir")) c.out_dir = f->as_string();
    if (const auto* f = v.find("arrangement")) c.arrangement = parse_sheet_arrangement(f->as_string());
    if (const auto* f = v.find("frame_w")) c.frame_w = static_cast<int>(f->as_int(256));
    if (const auto* f = v.find("frame_h")) c.frame_h = static_cast<int>(f->as_int(256));
    if (const auto* f = v.find("offset_x")) c.offset_x = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("offset_y")) c.offset_y = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("spacing_x")) c.spacing_x = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("spacing_y")) c.spacing_y = static_cast<int>(f->as_int(0));
    if (const auto* f = v.find("include_partial")) c.include_partial = f->as_bool(false);
    c.sanitize();
    return c;
}

std::vector<SheetCutRect> compute_sheet_cut_rects(int img_w,
                                                  int img_h,
                                                  const ImageCutterConfig& raw_cfg) {
    std::vector<SheetCutRect> out;
    if (img_w <= 0 || img_h <= 0) return out;

    ImageCutterConfig cfg = raw_cfg;
    cfg.sanitize();
    if (cfg.offset_x >= img_w || cfg.offset_y >= img_h) return out;

    const std::string stem = stem_from_path(cfg.source_path);
    const int step_x = cfg.frame_w + cfg.spacing_x;
    const int step_y = cfg.frame_h + cfg.spacing_y;
    if (step_x <= 0 || step_y <= 0) return out;

    auto try_push = [&](int x, int y) {
        if (x >= img_w || y >= img_h) return;
        const int avail_w = img_w - x;
        const int avail_h = img_h - y;
        const bool is_partial = (avail_w < cfg.frame_w) || (avail_h < cfg.frame_h);
        if (is_partial && !cfg.include_partial) return;
        const int w = std::min(cfg.frame_w, avail_w);
        const int h = std::min(cfg.frame_h, avail_h);
        if (w <= 0 || h <= 0) return;

        SheetCutRect r;
        r.index = static_cast<int>(out.size()) + 1;
        r.x = x;
        r.y = y;
        r.w = w;
        r.h = h;
        r.partial = is_partial;
        r.filename = format_cut_filename(stem, r.index);
        out.push_back(std::move(r));
    };

    if (cfg.arrangement == SheetArrangement::Vertical) {
        for (int y = cfg.offset_y; y < img_h; y += step_y) {
            try_push(cfg.offset_x, y);
        }
    } else if (cfg.arrangement == SheetArrangement::Horizontal) {
        for (int x = cfg.offset_x; x < img_w; x += step_x) {
            try_push(x, cfg.offset_y);
        }
    } else {
        for (int y = cfg.offset_y; y < img_h; y += step_y) {
            for (int x = cfg.offset_x; x < img_w; x += step_x) {
                try_push(x, y);
            }
        }
    }
    return out;
}

}  // namespace rp::dashboard::extract
