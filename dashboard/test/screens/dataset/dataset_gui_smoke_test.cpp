#include "screens/dataset/dataset_screen.hpp"

#include <QApplication>
#include <cassert>
#include <clocale>
#include "support/isolated_settings.hpp"

using namespace rp::dashboard::dataset;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
    if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
    }
    QApplication app(argc, argv);
    std::setlocale(LC_NUMERIC, "C");

    rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
        rp::dashboard::validate_control_url("http://127.0.0.1:1").url, {}});
    DatasetWidget w;
    w.set_api_client(&api);
    const bool ok = w.apply_stats_json(R"({
      "route": "/catalog/stats",
      "images": 120,
      "by_review_state": {"approved": 90, "pending": 30},
      "by_content_tier": {"T0": 80, "T1": 40},
      "by_media_type": {"still": 100, "stitch": 20},
      "tag_histogram": [{"tag": "1girl", "count": 115}],
      "missing_captions": 3,
      "near_dup_clusters": 2,
      "widths": [512, 1920],
      "aesthetic_waifu_v3": {"min": 0.4, "max": 0.9, "mean": 0.72},
      "filter_pass_rate": 0.85,
      "blocking_tags": [{"tag": "blurry", "count": 5}],
      "allowlist_as_blocker": ["ribbon"],
      "skip_log_by_rule": {"short_side": 4},
      "list_version": "v2"
    })");
    assert(ok && w.has_stats());
    assert(w.stats().images == 120);
    assert(pass_rate_below_alarm(w.stats().filter_pass_rate));
    assert(has_allowlist_defect(w.stats()));
    return 0;
}
