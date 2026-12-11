// Unit tests for the Curate core (curate_model.cpp). Mirrors Curate.tsx and
// CatalogCurate.tsx behaviours: parsing, bucket filters, badges, request
// bodies and upload-name safety.
#include "screens/curate/curate_model.hpp"

#include <iostream>
#include <string>

namespace {

int failures = 0;

void expect(bool condition, const std::string& name) {
  if (!condition) {
    std::cerr << "FAIL: " << name << "\n";
    failures++;
  }
}

}  // namespace

int main() {
  using namespace rp::dashboard::curate;

  // Buckets and filters.
  expect(bucket_id(Bucket::Kept) == "kept", "bucket id");
  expect(parse_bucket("rejected") == Bucket::Rejected, "parse bucket");
  expect(!parse_bucket("nope").has_value(), "parse bucket unknown");
  expect(parse_bucket_filter("all") == BucketFilter::All, "parse filter");
  expect(!parse_bucket_filter("kept-ish").has_value(), "parse filter unknown");
  expect(bucket_filter_label(BucketFilter::Inbox) == "inbox", "filter label");
  expect(bucket_badge_class(Bucket::Kept) == "badge badge-ok", "kept badge");
  expect(bucket_badge_class(Bucket::Rejected) == "badge badge-error", "rejected badge");
  expect(bucket_badge_class(Bucket::Inbox) == "badge badge-warn", "inbox badge");

  // /sets listing parse.
  {
    const std::string body =
        "{\"sets\":[{\"id\":\"card-art\",\"name\":\"Card art\",\"created\":\"2026-11-25\","
        "\"counts\":{\"inbox\":2,\"kept\":3,\"rejected\":1}}]}";
    std::vector<SetSummary> sets = sets_from_json(body);
    expect(sets.size() == 1, "sets list size");
    expect(sets[0].id == "card-art" && sets[0].name == "Card art", "sets fields");
    expect(sets[0].counts.at("kept") == 3, "sets counts");
    expect(sets_from_json("junk").empty(), "sets junk empty");
  }

  // Set detail parse.
  {
    const std::string body =
        "{\"id\":\"s1\",\"name\":\"S\",\"created\":\"t\",\"counts\":{},\"images\":["
        "{\"name\":\"a.png\",\"bucket\":\"inbox\",\"caption\":\"cap\",\"tags\":[\"wood\",\"dummy\"],"
        "\"width\":512,\"height\":768,\"sha256\":\"abc\",\"overseer_rating\":4},"
        "{\"name\":\"b.png\",\"bucket\":\"kept\",\"caption\":\"\",\"tags\":[],"
        "\"width\":null,\"height\":null,\"sha256\":\"\",\"overseer_rating\":null}]}";
    ArtSet set = art_set_from_json(body);
    expect(set.images.size() == 2, "set images size");
    expect(set.images[0].bucket == Bucket::Inbox && set.images[1].bucket == Bucket::Kept, "image buckets");
    expect(set.images[0].tags.size() == 2 && set.images[0].tags[1] == "dummy", "image tags");
    expect(set.images[0].width == 512 && set.images[0].height == 768, "image dims");
    expect(set.images[0].has_overseer_rating && set.images[0].overseer_rating == 4, "image rating");
    expect(!set.images[1].has_overseer_rating, "null rating absent");
    expect(set.images[1].width == 0, "null dims become 0");
  }

  // Bucket filter.
  {
    std::vector<SetImage> images(3);
    images[0].bucket = Bucket::Inbox;
    images[1].bucket = Bucket::Kept;
    images[2].bucket = Bucket::Kept;
    expect(filter_images(images, BucketFilter::All).size() == 3, "filter all");
    expect(filter_images(images, BucketFilter::Kept).size() == 2, "filter kept");
    expect(filter_images(images, BucketFilter::Rejected).empty(), "filter rejected empty");
  }

  // Warnings + diversity.
  {
    auto warnings = warnings_from_json(
        "{\"warnings\":[{\"image\":\"a.png\",\"bucket\":\"inbox\",\"code\":\"missing_caption\","
        "\"message\":\"caption is empty\"}]}");
    expect(warnings.size() == 1 && warnings[0].code == "missing_caption", "warnings parse");
    DiversitySpread spread = diversity_from_json(
        "{\"buckets\":{\"inbox\":1,\"kept\":2,\"rejected\":0},\"tags\":{\"wood\":2},\"unique_sha\":2,"
        "\"images\":3}");
    expect(spread.images == 3 && spread.unique_sha == 2, "diversity counts");
    expect(spread.buckets.at("kept") == 2 && spread.tags.at("wood") == 2, "diversity maps");
    const std::string summary = diversity_summary(spread);
    expect(summary.find("3 images, 2 unique") == 0, "diversity summary head");
    expect(summary.find("\"wood\":2") != std::string::npos, "diversity summary tags");
  }

  // Upload name safety + rating validity.
  expect(sanitize_upload_name("my pic (1).png") == "mypic1.png", "sanitize upload name");
  expect(sanitize_upload_name("日本.png") == ".png", "sanitize strips non-ascii");
  expect(is_valid_rating(1) && is_valid_rating(5), "valid ratings");
  expect(!is_valid_rating(0) && !is_valid_rating(6), "invalid ratings");

  // Catalog mode.
  {
    const std::string body =
        "{\"route\":\"/catalog/images\",\"images\":["
        "{\"id\":\"img1\",\"sha256\":\"deadbeef\",\"review_state\":\"kept\",\"content_tier\":\"T1\","
        "\"source_site\":\"site-a\",\"aesthetic_waifu_v3\":0.71,\"aesthetic_v25\":null,"
        "\"age_signal\":\"soft\",\"tags\":[{\"tag\":\"1girl\",\"origin\":\"wd14\",\"confidence\":0.9},"
        "{\"tag\":\"hero\",\"origin\":\"overseer\"}],\"quarantine_reason\":null},"
        "{\"id\":\"img2\",\"sha256\":\"feed\",\"review_state\":\"quarantine\",\"content_tier\":null,"
        "\"tags\":[],\"quarantine_reason\":\"review outputs\"}]}";
    auto images = catalog_images_from_json(body);
    expect(images.size() == 2, "catalog size");
    expect(images[0].content_tier.has_value() && *images[0].content_tier == "T1", "catalog tier");
    expect(images[0].aesthetic_waifu_v3.has_value(), "catalog waifu");
    expect(!images[0].aesthetic_v25.has_value(), "catalog aes null");
    expect(images[0].tags.size() == 2 && images[0].tags[0].origin == "wd14", "catalog tags");
    expect(!images[0].quarantined && images[1].quarantined, "quarantine flag");
    expect(tier_needs_adult(images[0]) && !tier_needs_adult(images[1]), "tier needs adult");
    expect(review_state_badge_class("kept") == "badge badge-ok", "state badge kept");
    expect(review_state_badge_class("quarantine") == "badge badge-warn", "state badge quarantine");
    expect(review_state_badge_class("rejected") == "badge badge-error", "state badge rejected");
    expect(tags_by_origin(images[0], "overseer").size() == 1, "tags by origin");
  }

  // Role, trigger preview.
  expect(dashboard_role_from_json("{\"role\":\"partner\"}") == DashboardRole::Partner, "partner role");
  expect(dashboard_role_from_json("{\"role\":\"overseer\"}") == DashboardRole::Overseer, "overseer role");
  expect(dashboard_role_from_json("junk") == DashboardRole::Overseer, "role default overseer");
  expect(trigger_preview("charlotte") == "rp_charlotte", "trigger preview");
  expect(trigger_preview("") == "rp_name", "trigger preview empty");
  expect(trigger_preview("  ") == "rp_name", "trigger preview blank");

  // URLs.
  expect(sets_url() == "/sets", "sets url");
  expect(set_url("card-art") == "/sets/card-art", "set url");
  expect(set_image_upload_url("s1") == "/sets/s1/image", "upload url");
  expect(std::string(kImageNameHeader) == "x-image-name", "image name header");
  expect(set_image_png_url("s1", "a.png", Bucket::Kept) == "/sets/s1/image?name=a.png&bucket=kept",
         "png url");
  expect(set_warnings_url("s1") == "/sets/s1/warnings", "warnings url");
  expect(set_diversity_url("s1") == "/sets/s1/diversity", "diversity url");
  expect(catalog_images_url("", 80) == "/catalog/images?limit=80", "catalog list url");
  expect(catalog_images_url("kept", 80).find("review_state=kept") != std::string::npos,
         "catalog filter url");
  expect(catalog_image_url("img1") == "/catalog/images/img1", "catalog detail url");
  expect(catalog_adult_review_url("img1") == "/catalog/images/img1/adult-review", "adult review url");
  expect(catalog_datasets_url() == "/catalog/datasets", "datasets url");

  // Request bodies.
  expect(create_set_request_json("Card art") == "{\"name\":\"Card art\"}", "create set body");
  expect(caption_request_json("a.png", "hi") == "{\"image\":\"a.png\",\"text\":\"hi\"}", "caption body");
  expect(tags_request_json("a.png", {"wood", "dummy"}) ==
             "{\"image\":\"a.png\",\"tags\":[\"wood\",\"dummy\"]}",
         "tags body");
  expect(rating_request_json("a.png", 4) == "{\"image\":\"a.png\",\"overseer_rating\":4}", "rating body");
  expect(move_request_json("a.png", Bucket::Rejected) == "{\"image\":\"a.png\",\"to\":\"rejected\"}",
         "move body");
  expect(promote_request_json(true) == "{\"adult_confirmed\":true}", "promote body");
  expect(promote_request_json(false) == "{\"adult_confirmed\":false}", "promote body false");
  {
    const std::string body = adult_review_request_json("passed");
    expect(body.find("\"state\":\"passed\"") != std::string::npos &&
               body.find("\"notes\":\"\"") != std::string::npos,
           "adult review body");
  }
  {
    const std::string body =
        dataset_export_request_json({"img1", "img2"}, "character-charlotte", "v1", "rp_charlotte", true);
    expect(body.find("\"image_ids\":[\"img1\",\"img2\"]") != std::string::npos, "export ids");
    expect(body.find("\"purpose\":\"character-charlotte\"") != std::string::npos, "export purpose");
    expect(body.find("\"name\":\"v1\"") != std::string::npos, "export name");
    expect(body.find("\"trigger\":\"rp_charlotte\"") != std::string::npos, "export trigger");
    expect(body.find("\"adult_confirmed\":true") != std::string::npos, "export confirmed");
    const std::string unnamed = dataset_export_request_json({}, "p", std::nullopt, "rp_x", false);
    expect(unnamed.find("\"name\"") == std::string::npos, "export omits empty name");
  }

  if (failures > 0) {
    std::cerr << failures << " curate core test(s) failed\n";
    return 1;
  }
  std::cout << "curate core tests passed\n";
  return 0;
}
