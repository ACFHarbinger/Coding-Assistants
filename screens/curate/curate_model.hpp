// Qt-free C++17 core for the native dashboard Curate screen (#224). Ports the
// decision logic of dashboard/src/screens/Curate.tsx and
// dashboard/src/components/CatalogCurate.tsx so it is unit-testable without
// Qt6. The Qt widgets layer drives this over the existing /sets and
// /catalog/* routes; nothing new is needed server-side.
#pragma once

#include <map>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::curate {

// ---------------------------------------------------------------------------
// Art sets mode (Curate.tsx)

enum class Bucket { Inbox, Kept, Rejected };
std::string bucket_id(Bucket bucket);            // "inbox" | "kept" | "rejected"
std::optional<Bucket> parse_bucket(const std::string& id);

enum class BucketFilter { All, Inbox, Kept, Rejected };
std::optional<BucketFilter> parse_bucket_filter(const std::string& id);
std::string bucket_filter_label(BucketFilter filter);
std::vector<std::pair<Bucket, long long>> sorted_counts(
    const std::map<std::string, long long>& counts);

struct SetImage {
  std::string name;
  Bucket bucket = Bucket::Inbox;
  std::string caption;
  std::vector<std::string> tags;
  long long width = 0;
  long long height = 0;
  std::string sha256;
  bool has_overseer_rating = false;
  int overseer_rating = 0;  // 1..5, valid only when has_overseer_rating
};

struct ArtSet {
  std::string id;
  std::string name;
  std::string created;
  std::map<std::string, long long> counts;
  std::vector<SetImage> images;
};

struct SetSummary {
  std::string id;
  std::string name;
  std::string created;
  std::map<std::string, long long> counts;
};
std::vector<SetSummary> sets_from_json(const std::string& body);
ArtSet art_set_from_json(const std::string& body);
// POST /sets/{id}/image returns the new image record itself (no wrapper).
SetImage set_image_from_json(const std::string& body);

// Bucket filter applied to the set's image list.
std::vector<SetImage> filter_images(const std::vector<SetImage>& images, BucketFilter filter);

struct SetWarning {
  std::string image;
  std::string bucket;
  std::string code;  // missing_caption | duplicate | short_side
  std::string message;
};
std::vector<SetWarning> warnings_from_json(const std::string& body);

struct DiversitySpread {
  std::map<std::string, long long> buckets;
  std::map<std::string, long long> tags;
  long long unique_sha = 0;
  long long images = 0;
};
DiversitySpread diversity_from_json(const std::string& body);
// Web summary line: "3 images, 2 unique, buckets {...}, tags {...}".
std::string diversity_summary(const DiversitySpread& spread);

// Badge tone for a bucket / warning code (bucketBadgeClass in the web).
std::string bucket_badge_class(Bucket bucket);   // "badge badge-ok" | "badge badge-error" | "badge badge-warn"

// Upload file name safety (web: file.name.replace(/[^A-Za-z0-9_.-]/g, "")).
std::string sanitize_upload_name(std::string name);
bool is_valid_rating(int rating);  // 1..5

// ---------------------------------------------------------------------------
// Catalog curation mode (CatalogCurate.tsx)

struct CatalogTag {
  std::string tag;
  std::optional<std::string> category;
  std::optional<double> confidence;
  std::optional<std::string> origin;  // wd14 | site | overseer
};

struct CatalogImage {
  std::string id;
  std::string sha256;
  std::string review_state;
  std::optional<std::string> content_tier;
  std::optional<std::string> source_site;
  std::optional<double> aesthetic_waifu_v3;
  std::optional<double> aesthetic_v25;
  std::optional<std::string> age_signal;
  std::vector<CatalogTag> tags;
  bool quarantined = false;
};
std::vector<CatalogImage> catalog_images_from_json(const std::string& body);

enum class DashboardRole { Overseer, Partner };
DashboardRole dashboard_role_from_json(const std::string& body);

// T1/T2 tiers require the overseer adult-appearance review before export.
bool tier_needs_adult(const CatalogImage& image);
std::string review_state_badge_class(const std::string& state);
std::vector<CatalogTag> tags_by_origin(const CatalogImage& image, const std::string& origin);
// Trigger word preview: rp_<name> ("rp_name" when the field is empty).
std::string trigger_preview(const std::string& trigger_name);

// ---------------------------------------------------------------------------
// URLs and request bodies

std::string url_encode(const std::string& raw);

std::string sets_url();
std::string set_url(const std::string& set_id);
// POST /sets/{id}/image with image/png bytes; the file name travels in the
// x-image-name header (web postPng; the server reads X-Image-Name).
std::string set_image_upload_url(const std::string& set_id);
extern const char kImageNameHeader[];  // "x-image-name"
extern const char kImageNameHeaderTitle[];  // "X-Image-Name" (server-side spelling)
std::string set_image_png_url(const std::string& set_id, const std::string& name, Bucket bucket);
std::string set_warnings_url(const std::string& set_id);
std::string set_diversity_url(const std::string& set_id);

std::string create_set_request_json(const std::string& name);
std::string caption_request_json(const std::string& image, const std::string& text);
std::string tags_request_json(const std::string& image, const std::vector<std::string>& tags);
std::string rating_request_json(const std::string& image, int overseer_rating);
std::string move_request_json(const std::string& image, Bucket to);
std::string promote_request_json(bool adult_confirmed);

std::string catalog_images_url(const std::string& review_state_filter, int limit);
std::string catalog_image_url(const std::string& image_id);
std::string catalog_adult_review_url(const std::string& image_id);
std::string catalog_datasets_url();
std::string adult_review_request_json(const std::string& state);
std::string dataset_export_request_json(const std::vector<std::string>& image_ids,
                                        const std::string& purpose, const std::optional<std::string>& name,
                                        const std::string& trigger, bool adult_confirmed);

}  // namespace rp::dashboard::curate
