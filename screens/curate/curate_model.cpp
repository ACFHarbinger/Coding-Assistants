// Qt-free C++17 core for the native dashboard Curate screen (#224). See curate_model.hpp.
#include "curate_model.hpp"

#include "json.hpp"

#include <algorithm>
#include <cctype>
#include <sstream>

namespace rp::dashboard::curate {

namespace json = rp::dashboard::review;

using json::JsonValue;
using json::json_parse;
using json::json_stringify;

namespace {

std::vector<std::string> string_list(const JsonValue& raw) {
  std::vector<std::string> out;
  if (!raw.is_array()) return out;
  for (const JsonValue& item : raw.array) {
    if (item.is_string() && !item.str.empty()) out.push_back(item.str);
  }
  return out;
}

std::map<std::string, long long> count_map(const JsonValue& raw) {
  std::map<std::string, long long> out;
  if (!raw.is_object()) return out;
  for (const auto& [key, value] : raw.object) out[key] = value.as_int();
  return out;
}

Bucket bucket_or_inbox(const std::string& id) {
  if (auto parsed = parse_bucket(id)) return *parsed;
  return Bucket::Inbox;
}

SetImage set_image_from_json(const JsonValue& raw) {
  SetImage image;
  image.name = raw.at("name").as_string();
  image.bucket = bucket_or_inbox(raw.at("bucket").as_string());
  image.caption = raw.at("caption").as_string();
  image.tags = string_list(raw.at("tags"));
  image.width = raw.at("width").as_int();
  image.height = raw.at("height").as_int();
  image.sha256 = raw.at("sha256").as_string();
  const JsonValue& rating = raw.at("overseer_rating");
  if (rating.is_number()) {
    image.has_overseer_rating = true;
    image.overseer_rating = static_cast<int>(rating.as_number());
  }
  return image;
}

CatalogImage catalog_image_from_json(const JsonValue& raw) {
  CatalogImage image;
  image.id = raw.at("id").as_string();
  image.sha256 = raw.at("sha256").as_string();
  image.review_state = raw.at("review_state").as_string();
  const JsonValue& tier = raw.at("content_tier");
  if (tier.is_string() && !tier.str.empty()) image.content_tier = tier.str;
  const JsonValue& site = raw.at("source_site");
  if (site.is_string() && !site.str.empty()) image.source_site = site.str;
  const JsonValue& waifu = raw.at("aesthetic_waifu_v3");
  if (waifu.is_number()) image.aesthetic_waifu_v3 = waifu.as_number();
  const JsonValue& aes = raw.at("aesthetic_v25");
  if (aes.is_number()) image.aesthetic_v25 = aes.as_number();
  const JsonValue& age = raw.at("age_signal");
  if (age.is_string() && !age.str.empty()) image.age_signal = age.str;
  const JsonValue& quarantine = raw.at("quarantine_reason");
  if (quarantine.is_string() && !quarantine.str.empty()) image.quarantined = true;
  const JsonValue& tags = raw.at("tags");
  if (tags.is_array()) {
    for (const JsonValue& item : tags.array) {
      CatalogTag tag;
      tag.tag = item.at("tag").as_string();
      const JsonValue& category = item.at("category");
      if (category.is_string() && !category.str.empty()) tag.category = category.str;
      const JsonValue& confidence = item.at("confidence");
      if (confidence.is_number()) tag.confidence = confidence.as_number();
      const JsonValue& origin = item.at("origin");
      if (origin.is_string() && !origin.str.empty()) tag.origin = origin.str;
      image.tags.push_back(std::move(tag));
    }
  }
  return image;
}

JsonValue to_json_array(const std::vector<std::string>& values) {
  JsonValue arr = JsonValue::make_array();
  for (const std::string& value : values) arr.array.push_back(JsonValue::make_string(value));
  return arr;
}

}  // namespace

std::string bucket_id(Bucket bucket) {
  switch (bucket) {
    case Bucket::Inbox: return "inbox";
    case Bucket::Kept: return "kept";
    case Bucket::Rejected: return "rejected";
  }
  return "inbox";
}

std::optional<Bucket> parse_bucket(const std::string& id) {
  if (id == "inbox") return Bucket::Inbox;
  if (id == "kept") return Bucket::Kept;
  if (id == "rejected") return Bucket::Rejected;
  return std::nullopt;
}

std::optional<BucketFilter> parse_bucket_filter(const std::string& id) {
  if (id == "all") return BucketFilter::All;
  if (id == "inbox") return BucketFilter::Inbox;
  if (id == "kept") return BucketFilter::Kept;
  if (id == "rejected") return BucketFilter::Rejected;
  return std::nullopt;
}

std::string bucket_filter_label(BucketFilter filter) {
  switch (filter) {
    case BucketFilter::All: return "all";
    case BucketFilter::Inbox: return "inbox";
    case BucketFilter::Kept: return "kept";
    case BucketFilter::Rejected: return "rejected";
  }
  return "all";
}

std::vector<std::pair<Bucket, long long>> sorted_counts(const std::map<std::string, long long>& counts) {
  std::vector<std::pair<Bucket, long long>> out;
  for (Bucket bucket : {Bucket::Inbox, Bucket::Kept, Bucket::Rejected}) {
    const auto it = counts.find(bucket_id(bucket));
    out.emplace_back(bucket, it != counts.end() ? it->second : 0);
  }
  return out;
}

std::vector<SetSummary> sets_from_json(const std::string& body) {
  std::vector<SetSummary> out;
  JsonValue root;
  if (!json_parse(body, root)) return out;
  const JsonValue& sets = root.at("sets").is_array() ? root.at("sets") : root.at("");
  if (!sets.is_array()) return out;
  for (const JsonValue& item : sets.array) {
    SetSummary summary;
    summary.id = item.at("id").as_string();
    summary.name = item.at("name").as_string();
    summary.created = item.at("created").as_string();
    summary.counts = count_map(item.at("counts"));
    out.push_back(std::move(summary));
  }
  return out;
}

SetImage set_image_from_json(const std::string& body) {
  SetImage image;
  JsonValue root;
  if (!json_parse(body, root)) return image;
  return set_image_from_json(root);
}

ArtSet art_set_from_json(const std::string& body) {
  ArtSet set;
  JsonValue root;
  if (!json_parse(body, root)) return set;
  set.id = root.at("id").as_string();
  set.name = root.at("name").as_string();
  set.created = root.at("created").as_string();
  set.counts = count_map(root.at("counts"));
  const JsonValue& images = root.at("images");
  if (images.is_array()) {
    for (const JsonValue& item : images.array) set.images.push_back(set_image_from_json(item));
  }
  return set;
}

std::vector<SetImage> filter_images(const std::vector<SetImage>& images, BucketFilter filter) {
  if (filter == BucketFilter::All) return images;
  const Bucket wanted = filter == BucketFilter::Inbox   ? Bucket::Inbox
                        : filter == BucketFilter::Kept  ? Bucket::Kept
                                                        : Bucket::Rejected;
  std::vector<SetImage> out;
  for (const SetImage& image : images) {
    if (image.bucket == wanted) out.push_back(image);
  }
  return out;
}

std::vector<SetWarning> warnings_from_json(const std::string& body) {
  std::vector<SetWarning> out;
  JsonValue root;
  if (!json_parse(body, root)) return out;
  const JsonValue& warnings = root.at("warnings");
  if (!warnings.is_array()) return out;
  for (const JsonValue& item : warnings.array) {
    SetWarning warning;
    warning.image = item.at("image").as_string();
    warning.bucket = item.at("bucket").as_string();
    warning.code = item.at("code").as_string();
    warning.message = item.at("message").as_string();
    out.push_back(std::move(warning));
  }
  return out;
}

DiversitySpread diversity_from_json(const std::string& body) {
  DiversitySpread spread;
  JsonValue root;
  if (!json_parse(body, root)) return spread;
  spread.buckets = count_map(root.at("buckets"));
  spread.tags = count_map(root.at("tags"));
  spread.unique_sha = root.at("unique_sha").as_int();
  spread.images = root.at("images").as_int();
  return spread;
}

std::string diversity_summary(const DiversitySpread& spread) {
  std::ostringstream ss;
  ss << spread.images << " images, " << spread.unique_sha << " unique, buckets {";
  bool first = true;
  for (const auto& [key, count] : spread.buckets) {
    if (!first) ss << ", ";
    first = false;
    ss << '"' << key << "\":" << count;
  }
  ss << "}, tags {";
  first = true;
  for (const auto& [key, count] : spread.tags) {
    if (!first) ss << ", ";
    first = false;
    ss << '"' << key << "\":" << count;
  }
  ss << "}";
  return ss.str();
}

std::string bucket_badge_class(Bucket bucket) {
  if (bucket == Bucket::Kept) return "badge badge-ok";
  if (bucket == Bucket::Rejected) return "badge badge-error";
  return "badge badge-warn";
}

std::string sanitize_upload_name(std::string name) {
  std::string out;
  for (char c : name) {
    const bool ok = std::isalnum(static_cast<unsigned char>(c)) || c == '_' || c == '.' || c == '-';
    if (ok) out += c;
  }
  return out;
}

bool is_valid_rating(int rating) { return rating >= 1 && rating <= 5; }

std::vector<CatalogImage> catalog_images_from_json(const std::string& body) {
  std::vector<CatalogImage> out;
  JsonValue root;
  if (!json_parse(body, root)) return out;
  const JsonValue& images = root.at("images");
  if (!images.is_array()) return out;
  for (const JsonValue& item : images.array) out.push_back(catalog_image_from_json(item));
  return out;
}

DashboardRole dashboard_role_from_json(const std::string& body) {
  JsonValue root;
  if (json_parse(body, root) && root.at("role").as_string() == "partner") return DashboardRole::Partner;
  return DashboardRole::Overseer;
}

bool tier_needs_adult(const CatalogImage& image) {
  return image.content_tier.has_value() && (*image.content_tier == "T1" || *image.content_tier == "T2");
}

std::string review_state_badge_class(const std::string& state) {
  if (state == "kept") return "badge badge-ok";
  if (state == "quarantine" || state == "needs_adult_review") return "badge badge-warn";
  if (state == "rejected") return "badge badge-error";
  return "badge";
}

std::vector<CatalogTag> tags_by_origin(const CatalogImage& image, const std::string& origin) {
  std::vector<CatalogTag> out;
  for (const CatalogTag& tag : image.tags) {
    if (tag.origin.has_value() && *tag.origin == origin) out.push_back(tag);
  }
  return out;
}

std::string trigger_preview(const std::string& trigger_name) {
  // Web: `triggerName.trim() || "name"`.
  size_t first = trigger_name.find_first_not_of(" \t\r\n");
  const std::string trimmed = first == std::string::npos ? "" : trigger_name.substr(first);
  return "rp_" + (trimmed.empty() ? "name" : trimmed);
}

std::string url_encode(const std::string& raw) {
  static const char kHex[] = "0123456789ABCDEF";
  std::string out;
  for (unsigned char c : raw) {
    if (std::isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') {
      out += static_cast<char>(c);
    } else {
      out += '%';
      out += kHex[(c >> 4) & 0xF];
      out += kHex[c & 0xF];
    }
  }
  return out;
}

std::string sets_url() { return "/sets"; }
std::string set_url(const std::string& set_id) { return "/sets/" + set_id; }

std::string set_image_upload_url(const std::string& set_id) { return "/sets/" + set_id + "/image"; }

const char kImageNameHeader[] = "x-image-name";
const char kImageNameHeaderTitle[] = "X-Image-Name";

std::string set_image_png_url(const std::string& set_id, const std::string& name, Bucket bucket) {
  return "/sets/" + set_id + "/image?name=" + url_encode(name) + "&bucket=" + bucket_id(bucket);
}

std::string set_warnings_url(const std::string& set_id) { return "/sets/" + set_id + "/warnings"; }
std::string set_diversity_url(const std::string& set_id) { return "/sets/" + set_id + "/diversity"; }

std::string create_set_request_json(const std::string& name) {
  JsonValue body = JsonValue::make_object();
  body.object["name"] = JsonValue::make_string(name);
  return json_stringify(body);
}

std::string caption_request_json(const std::string& image, const std::string& text) {
  JsonValue body = JsonValue::make_object();
  body.object["image"] = JsonValue::make_string(image);
  body.object["text"] = JsonValue::make_string(text);
  return json_stringify(body);
}

std::string tags_request_json(const std::string& image, const std::vector<std::string>& tags) {
  JsonValue body = JsonValue::make_object();
  body.object["image"] = JsonValue::make_string(image);
  body.object["tags"] = to_json_array(tags);
  return json_stringify(body);
}

std::string rating_request_json(const std::string& image, int overseer_rating) {
  JsonValue body = JsonValue::make_object();
  body.object["image"] = JsonValue::make_string(image);
  body.object["overseer_rating"] = JsonValue::make_number(overseer_rating);
  return json_stringify(body);
}

std::string move_request_json(const std::string& image, Bucket to) {
  JsonValue body = JsonValue::make_object();
  body.object["image"] = JsonValue::make_string(image);
  body.object["to"] = JsonValue::make_string(bucket_id(to));
  return json_stringify(body);
}

std::string promote_request_json(bool adult_confirmed) {
  JsonValue body = JsonValue::make_object();
  body.object["adult_confirmed"] = JsonValue::make_bool(adult_confirmed);
  return json_stringify(body);
}

std::string catalog_images_url(const std::string& review_state_filter, int limit) {
  std::string url = "/catalog/images?limit=" + std::to_string(limit);
  if (!review_state_filter.empty()) url += "&review_state=" + url_encode(review_state_filter);
  return url;
}

std::string catalog_image_url(const std::string& image_id) { return "/catalog/images/" + image_id; }
std::string catalog_adult_review_url(const std::string& image_id) {
  return "/catalog/images/" + image_id + "/adult-review";
}
std::string catalog_datasets_url() { return "/catalog/datasets"; }

std::string adult_review_request_json(const std::string& state) {
  JsonValue body = JsonValue::make_object();
  body.object["state"] = JsonValue::make_string(state);
  body.object["notes"] = JsonValue::make_string("");
  return json_stringify(body);
}

std::string dataset_export_request_json(const std::vector<std::string>& image_ids,
                                        const std::string& purpose, const std::optional<std::string>& name,
                                        const std::string& trigger, bool adult_confirmed) {
  JsonValue body = JsonValue::make_object();
  body.object["image_ids"] = to_json_array(image_ids);
  body.object["purpose"] = JsonValue::make_string(purpose);
  if (name.has_value() && !name->empty()) body.object["name"] = JsonValue::make_string(*name);
  body.object["trigger"] = JsonValue::make_string(trigger);
  body.object["adult_confirmed"] = JsonValue::make_bool(adult_confirmed);
  return json_stringify(body);
}

}  // namespace rp::dashboard::curate
