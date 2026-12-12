// Qt-free C++17 core for the native dashboard Review screen (#219). See review_model.hpp.
#include "review_model.hpp"

#include <algorithm>
#include <cctype>
#include <regex>

namespace rp::dashboard::review {

namespace {

std::string lower(std::string value) {  std::transform(value.begin(), value.end(), value.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  return value;
}

std::optional<std::string> optional_string(const JsonValue& v) {
  if (!v.is_string() || v.str.empty()) return std::nullopt;
  return v.str;
}

Kind kind_for_type_filter(TypeFilter filter) {
  switch (filter) {
    case TypeFilter::Video: return Kind::Video;
    case TypeFilter::Model: return Kind::Model;
    case TypeFilter::Image:
    case TypeFilter::All: return Kind::Image;
  }
  return Kind::Image;
}

Kind kind_from_server(const std::string& raw) {
  if (raw == "video") return Kind::Video;
  if (raw == "model") return Kind::Model;
  return Kind::Image;
}

Verdict verdict_from_json(const JsonValue& v) {
  Verdict out;
  out.verdict = v.at("verdict").as_string();
  out.note = v.at("note").as_string();
  out.watched_all = v.at("watched_all").as_bool();
  out.ts = v.at("ts").as_int();
  const JsonValue& score = v.at("score");
  if (score.is_number()) {
    out.has_score = true;
    out.score = static_cast<int>(score.as_int());
  }
  return out;
}

}  // namespace

const std::vector<Library>& all_libraries() {
  static const std::vector<Library> kOrder = {Library::Packs,  Library::Concepts, Library::Ui,
                                              Library::Clips,  Library::Models,   Library::ArtModels,
                                              Library::Outfits};
  return kOrder;
}

std::string library_id(Library lib) {
  switch (lib) {
    case Library::Packs: return "packs";
    case Library::Concepts: return "concepts";
    case Library::Ui: return "ui";
    case Library::Clips: return "clips";
    case Library::Models: return "models";
    case Library::ArtModels: return "art_models";
    case Library::Outfits: return "outfits";
  }
  return "";
}

std::optional<Library> parse_library(const std::string& id) {
  for (Library lib : all_libraries()) {
    if (library_id(lib) == id) return lib;
  }
  return std::nullopt;
}

std::string library_label(Library lib) {
  switch (lib) {
    case Library::Packs: return "Packs (game/build/art_samples)";
    case Library::Concepts: return "Stills (game/art/concepts)";
    case Library::Ui: return "UI assets (game/art/ui)";
    case Library::Clips: return "Clips (temp/renders/clips)";
    case Library::Models: return "3D models (temp/renders/models)";
    case Library::ArtModels: return "3D art models (game/art/models)";
    case Library::Outfits: return "Outfit batches (outfit-mining, outside the repo)";
  }
  return "";
}

std::optional<VerdictFilter> parse_verdict_filter(const std::string& id) {
  for (VerdictFilter filter : {VerdictFilter::All, VerdictFilter::Keep, VerdictFilter::Maybe,
                               VerdictFilter::Reject, VerdictFilter::Unrated}) {
    if (verdict_filter_id(filter) == id) return filter;
  }
  return std::nullopt;
}

std::string verdict_filter_id(VerdictFilter filter) {
  switch (filter) {
    case VerdictFilter::All: return "all";
    case VerdictFilter::Keep: return "keep";
    case VerdictFilter::Maybe: return "maybe";
    case VerdictFilter::Reject: return "reject";
    case VerdictFilter::Unrated: return "unrated";
  }
  return "all";
}

std::string verdict_filter_label(VerdictFilter filter) {
  switch (filter) {
    case VerdictFilter::All: return "All verdicts";
    case VerdictFilter::Keep: return "Keep";
    case VerdictFilter::Maybe: return "Maybe";
    case VerdictFilter::Reject: return "Reject";
    case VerdictFilter::Unrated: return "Unrated";
  }
  return "All verdicts";
}

bool is_shared_root(Library lib) { return lib == Library::Outfits; }
bool is_pack_root(Library lib) { return lib == Library::Packs; }

Kind kind_from_name(const std::string& name) {
  const size_t dot = name.find_last_of('.');
  const std::string ext = dot == std::string::npos ? "" : lower(name.substr(dot));
  if (ext == ".ogv" || ext == ".mp4" || ext == ".webm") return Kind::Video;
  if (ext == ".glb") return Kind::Model;
  return Kind::Image;
}

std::string kind_string(Kind kind) {
  switch (kind) {
    case Kind::Video: return "video";
    case Kind::Image: return "image";
    case Kind::Model: return "model";
  }
  return "image";
}

std::optional<TypeFilter> parse_type_filter(const std::string& id) {
  if (id == "all") return TypeFilter::All;
  if (id == "image") return TypeFilter::Image;
  if (id == "video") return TypeFilter::Video;
  if (id == "model") return TypeFilter::Model;
  return std::nullopt;
}

std::string type_filter_label(TypeFilter filter) {
  switch (filter) {
    case TypeFilter::All: return "All";
    case TypeFilter::Image: return "Images";
    case TypeFilter::Video: return "Clips";
    case TypeFilter::Model: return "Models";
  }
  return "All";
}

Library default_library_for_type(TypeFilter kind, Library current) {
  if (kind == TypeFilter::Video) return Library::Clips;
  if (kind == TypeFilter::Model) return current == Library::ArtModels ? Library::ArtModels : Library::Models;
  if (kind == TypeFilter::Image &&
      (current == Library::Clips || current == Library::Models || current == Library::ArtModels))
    return Library::Packs;
  return current;
}

MediaListing merge_listings(const std::vector<MediaListing>& listings) {
  MediaListing out;
  std::vector<std::string> seen_dirs;
  for (const MediaListing& one : listings) {
    if (out.root.empty()) out.root = one.root;
    if (out.path.empty()) out.path = one.path;
    for (const std::string& dir : one.dirs) {
      if (std::find(seen_dirs.begin(), seen_dirs.end(), dir) == seen_dirs.end()) {
        seen_dirs.push_back(dir);
        out.dirs.push_back(dir);
      }
    }
    out.files.insert(out.files.end(), one.files.begin(), one.files.end());
    out.truncated = out.truncated || one.truncated;
  }
  return out;
}

std::string verdict_key(const std::string& path, const std::optional<std::string>& worktree) {
  return worktree.has_value() ? *worktree + "::" + path : path;
}

VerdictIndex index_verdicts(const JsonValue& payload) {
  VerdictIndex out;
  const JsonValue& raw = payload.at("verdicts");
  const JsonValue& rows = raw.is_null() ? payload : raw;
  if (rows.is_array()) {
    for (const JsonValue& row : rows.array) {
      const std::string path = row.at("path").as_string();
      if (path.empty()) continue;
      const std::optional<std::string> tree = optional_string(row.at("worktree"));
      Verdict verdict = verdict_from_json(row);
      out[verdict_key(path, tree)] = verdict;
      if (!tree.has_value() && out.count(path) == 0) out[path] = verdict;
    }
    return out;
  }
  if (rows.is_object()) {
    for (const auto& [path, value] : rows.object) out[path] = verdict_from_json(value);
  }
  return out;
}

std::string badge_key(const std::string& rel, const std::optional<std::string>& worktree) {
  return worktree.has_value() ? *worktree + "::" + rel : rel;
}

std::map<std::string, MetaBadge> index_meta_badges(const JsonValue& payload) {
  std::map<std::string, MetaBadge> out;
  const JsonValue& files = payload.at("files");
  if (!files.is_array()) return out;
  for (const JsonValue& row : files.array) {
    MetaBadge badge;
    badge.name = row.at("name").as_string();
    badge.path = row.at("path").as_string();
    badge.worktree = optional_string(row.at("worktree"));
    badge.tier = row.at("tier").as_string();
    badge.tier_source = row.at("tier_source").as_string();
    badge.school_flag = row.at("school_flag").as_bool();
    const JsonValue& warnings = row.at("warnings");
    if (warnings.is_array())
      for (const JsonValue& w : warnings.array) badge.warnings.push_back(w.as_string());
    const JsonValue& manual = row.at("manual_fields");
    if (manual.is_array())
      for (const JsonValue& m : manual.array) badge.manual_fields.push_back(m.as_string());
    if (!badge.path.empty()) out[badge_key(badge.path, badge.worktree)] = badge;
  }
  return out;
}

std::string item_key(const GridItem& item) {
  const std::string lib = library_id(item.library);
  return item.worktree.has_value() ? lib + "::" + *item.worktree + "::" + item.name : lib + "::" + item.name;
}

std::string item_rel(const GridItem& item, const std::string& dir) {
  if (!item.rel.empty()) return item.rel;
  return dir.empty() ? item.name : dir + "/" + item.name;
}

const Verdict* find_verdict(const VerdictIndex& verdicts, const std::string& rel,
                            const std::optional<std::string>& worktree) {
  auto it = verdicts.end();
  if (worktree.has_value()) it = verdicts.find(verdict_key(rel, worktree));
  if (it == verdicts.end()) it = verdicts.find(rel);
  return it == verdicts.end() ? nullptr : &it->second;
}

bool is_reviewed(const GridItem& item, const VerdictIndex& verdicts) {
  if (is_pack_root(item.library)) return true;
  if (item.reviewed) return true;
  return find_verdict(verdicts, item_rel(item, ""), item.worktree) != nullptr;
}

const Verdict* verdict_of(const GridItem& item, const VerdictIndex& verdicts) {
  return find_verdict(verdicts, item_rel(item, ""), item.worktree);
}

std::string seen_key_of(const GridItem& item) {
  const std::string rel = item_rel(item, "");
  const std::string lib = library_id(item.library);
  return item.worktree.has_value() ? lib + "::" + *item.worktree + "::" + rel : lib + "::" + rel;
}

bool is_seen(const GridItem& item) { return item.seen; }

bool is_new_item(const GridItem& item, const VerdictIndex& verdicts) {
  return !is_pack_root(item.library) && !is_reviewed(item, verdicts) && !is_seen(item);
}

LinkedPath parse_linked_path(std::string raw, Library fallback) {
  LinkedPath out;
  out.library = fallback == Library::Packs ? Library::Concepts : fallback;
  size_t start = raw.find_first_not_of('/');
  std::string rel = start == std::string::npos ? "" : raw.substr(start);
  for (Library root : {Library::Concepts, Library::Ui, Library::Clips, Library::Models, Library::ArtModels,
                       Library::Outfits}) {
    const std::string id = library_id(root);
    if (rel == id || rel.rfind(id + "/", 0) == 0) {
      out.library = root;
      rel = rel.substr(id.size());
      size_t sub = rel.find_first_not_of('/');
      rel = sub == std::string::npos ? "" : rel.substr(sub);
      break;
    }
  }
  std::vector<std::string> parts;
  size_t begin = 0;
  while (begin <= rel.size()) {
    size_t slash = rel.find('/', begin);
    std::string part = slash == std::string::npos ? rel.substr(begin) : rel.substr(begin, slash - begin);
    if (!part.empty()) parts.push_back(part);
    if (slash == std::string::npos) break;
    begin = slash + 1;
  }
  out.rel.clear();
  for (size_t i = 0; i < parts.size(); ++i) {
    if (i) out.rel += "/";
    out.rel += parts[i];
  }
  out.name = parts.empty() ? rel : parts.back();
  std::string dir;
  for (size_t i = 0; i + 1 < parts.size(); ++i) {
    if (i) dir += "/";
    dir += parts[i];
  }
  out.dir = dir;
  return out;
}

bool is_linked_item(const GridItem& item, const std::vector<LinkedPath>& linked) {
  if (linked.empty()) return false;
  const std::string rel = item_rel(item, "");
  for (const LinkedPath& row : linked) {
    if (row.rel == rel || row.name == item.name) return true;
  }
  return false;
}

std::vector<GridItem> filter_items(const std::vector<GridItem>& items, const ItemFilter& filter,
                                   const VerdictIndex& verdicts, const ItemMetaText& meta_text) {
  const std::string query = lower(filter.query);
  const std::optional<Kind> wanted = filter.type == TypeFilter::All
                                         ? std::nullopt
                                         : std::optional(kind_for_type_filter(filter.type));
  std::vector<GridItem> out;
  for (const GridItem& item : items) {
    if (wanted.has_value() && item.kind != *wanted) continue;
    if (!query.empty() && lower(item.name).find(query) == std::string::npos) continue;
    if (filter.unreviewed_only && (is_pack_root(item.library) || is_reviewed(item, verdicts) || is_seen(item)))
      continue;
    if (!filter.linked.empty() && !is_linked_item(item, filter.linked)) continue;
    if (filter.verdict != VerdictFilter::All) {
      const Verdict* verdict = verdict_of(item, verdicts);
      const std::string value = verdict == nullptr ? "" : verdict->verdict;
      switch (filter.verdict) {
        case VerdictFilter::All: break;
        case VerdictFilter::Unrated: if (!value.empty()) continue; break;
        case VerdictFilter::Keep: if (value != "keep") continue; break;
        case VerdictFilter::Maybe: if (value != "maybe") continue; break;
        case VerdictFilter::Reject: if (value != "reject") continue; break;
      }
    }
    if (!filter.tag_query.empty()) {
      const auto it = meta_text.find(badge_key(item_rel(item, ""), item.worktree));
      if (it == meta_text.end()) continue;  // no meta text -> no match
      const std::string needle = lower(filter.tag_query);
      bool hit = false;
      for (const std::string& token : it->second) {
        if (lower(token).find(needle) != std::string::npos) { hit = true; break; }
      }
      if (!hit) continue;
    }
    out.push_back(item);
  }
  return out;
}

std::vector<GridItem> filter_items(const std::vector<GridItem>& items, const ItemFilter& filter,
                                   const VerdictIndex& verdicts) {
  return filter_items(items, filter, verdicts, {});
}

std::vector<std::string> breadcrumbs(const std::string& dir) {
  std::vector<std::string> segments;
  size_t begin = 0;
  while (begin <= dir.size()) {
    size_t slash = dir.find('/', begin);
    std::string part = slash == std::string::npos ? dir.substr(begin) : dir.substr(begin, slash - begin);
    if (!part.empty()) segments.push_back(part);
    if (slash == std::string::npos) break;
    begin = slash + 1;
  }
  return segments;
}

std::string parent_dir(const std::string& dir) {
  const size_t slash = dir.find_last_of('/');
  return slash == std::string::npos ? "" : dir.substr(0, slash);
}

std::string join_dir(const std::string& dir, const std::string& name) {
  return dir.empty() ? name : dir + "/" + name;
}

std::string sanitize_dir(const std::string& raw) {
  std::string out;
  for (const std::string& part : breadcrumbs(raw)) {
    if (part == "." || part == "..") continue;
    if (!out.empty()) out += "/";
    out += part;
  }
  return out;
}

bool should_auto_expand(bool include_subfolders, std::size_t own_file_count, std::size_t subfolder_count) {
  if (subfolder_count == 0) return false;
  return include_subfolders || own_file_count == 0;
}

std::vector<MediaFile> prefix_subfolder_files(const std::vector<MediaFile>& sub_files, const std::string& sub_rel) {
  std::vector<MediaFile> out = sub_files;
  for (MediaFile& file : out) file.name = sub_rel.empty() ? file.name : sub_rel + "/" + file.name;
  return out;
}

bool expansion_cap_reached(std::size_t file_count) { return file_count >= kExpandMaxFiles; }

std::string format_mark_notice(const MarkDirResult& result, bool recursive) {
  std::string notice = "Marked " + std::to_string(result.marked) + " new of " + std::to_string(result.files) +
                       " files as read";
  if (recursive) {
    notice += " in " + std::to_string(result.folders) + " folder";
    if (result.folders != 1) notice += "s";
  }
  return notice;
}

std::string url_encode(const std::string& raw) {
  static const char kHex[] = "0123456789ABCDEF";
  std::string out;
  for (unsigned char c : raw) {
    const bool unreserved = std::isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~';
    if (unreserved) {
      out += static_cast<char>(c);
    } else {
      out += '%';
      out += kHex[c >> 4];
      out += kHex[c & 0x0F];
    }
  }
  return out;
}

namespace {

std::string with_query(const std::string& path, const std::vector<std::pair<std::string, std::string>>& params) {
  std::string out = path;
  bool first = true;
  for (const auto& [key, value] : params) {
    if (value.empty()) continue;  // optional params are omitted, like the web helpers
    out += first ? "?" : "&";
    first = false;
    out += key + "=" + url_encode(value);
  }
  return out;
}

JsonValue json_opt_string(const std::optional<std::string>& value) {
  return value.has_value() ? JsonValue::make_string(*value) : JsonValue();
}

}  // namespace

std::string gallery_url(const std::string& dir, const std::optional<std::string>& worktree) {
  return with_query("/gallery", {{"dir", dir}, {"worktree", worktree.value_or("")}});
}

std::string media_list_url(Library root, const std::string& dir, const std::optional<std::string>& worktree) {
  return with_query("/media/list", {{"root", library_id(root)},
                                    {"dir", dir},
                                    {"worktree", worktree.value_or("")}});
}

std::string media_verdicts_url(Library root, const std::string& dir, const std::optional<std::string>& worktree) {
  return with_query("/media/verdicts", {{"root", library_id(root)},
                                        {"dir", dir},
                                        {"worktree", worktree.value_or("")}});
}

std::string media_meta_list_url(Library root, const std::string& dir, const std::optional<std::string>& worktree) {
  return with_query("/media/meta/list", {{"root", library_id(root)},
                                         {"dir", dir},
                                         {"worktree", worktree.value_or("")}});
}

std::string media_unreviewed_url(const std::optional<std::string>& worktree) {
  return with_query("/media/unreviewed", {{"worktree", worktree.value_or("")}});
}

std::string media_info_url(Library root, const std::string& rel, const std::optional<std::string>& worktree) {
  return with_query("/media/info", {{"root", library_id(root)},
                                    {"path", rel},
                                    {"worktree", worktree.value_or("")}});
}

std::string media_file_url(Library root, const std::string& rel, const std::optional<std::string>& worktree) {
  return with_query("/media/file", {{"root", library_id(root)},
                                    {"path", rel},
                                    {"worktree", worktree.value_or("")}});
}

std::string gallery_image_url(const std::string& rel, const std::optional<std::string>& worktree, long long version) {
  std::string out = with_query("/gallery/image", {{"path", rel}, {"worktree", worktree.value_or("")}});
  if (version > 0) out += "&v=" + std::to_string(version);
  return out;
}

std::string seen_request_json(Library root, const std::string& rel, const std::optional<std::string>& worktree) {
  JsonValue body = JsonValue::make_object();
  body.object["root"] = JsonValue::make_string(library_id(root));
  body.object["path"] = JsonValue::make_string(rel);
  body.object["worktree"] = json_opt_string(worktree);
  return json_stringify(body);
}

std::string seen_dir_request_json(Library root, const std::string& dir, const std::optional<std::string>& worktree,
                                  bool recursive) {
  JsonValue body = JsonValue::make_object();
  body.object["root"] = JsonValue::make_string(library_id(root));
  body.object["dir"] = JsonValue::make_string(dir);
  body.object["worktree"] = json_opt_string(worktree);
  body.object["recursive"] = JsonValue::make_bool(recursive);
  return json_stringify(body);
}

std::string verdict_request_json(Library root, const std::string& rel, const std::string& verdict,
                                 const std::string& note, bool watched_all,
                                 const std::optional<std::string>& worktree, const std::optional<int>& score) {
  JsonValue body = JsonValue::make_object();
  body.object["root"] = JsonValue::make_string(library_id(root));
  body.object["path"] = JsonValue::make_string(rel);
  body.object["verdict"] = JsonValue::make_string(verdict);
  body.object["note"] = JsonValue::make_string(note);
  body.object["watched_all"] = JsonValue::make_bool(watched_all);
  body.object["worktree"] = json_opt_string(worktree);
  if (score.has_value()) body.object["score"] = JsonValue::make_number(*score);
  return json_stringify(body);
}

ReviewNav parse_review_nav(const std::string& hash) {
  ReviewNav out;
  std::string text = hash;
  if (!text.empty() && text[0] == '#') text = text.substr(1);
  if (!text.empty() && text[0] == '/') text = text.substr(1);
  const size_t q = text.find('?');
  std::string path = q == std::string::npos ? text : text.substr(0, q);
  const std::string query = q == std::string::npos ? "" : text.substr(q + 1);
  const size_t slash = path.find('/');
  out.route = slash == std::string::npos ? path : path.substr(0, slash);

  std::map<std::string, std::vector<std::string>> params;
  size_t begin = 0;
  while (begin <= query.size()) {
    size_t amp = query.find('&', begin);
    std::string pair = amp == std::string::npos ? query.substr(begin) : query.substr(begin, amp - begin);
    if (!pair.empty()) {
      const size_t eq = pair.find('=');
      std::string key = eq == std::string::npos ? pair : pair.substr(0, eq);
      std::string value = eq == std::string::npos ? "" : pair.substr(eq + 1);
      // URLSearchParams-style: '+' means space, then percent-decode.
      std::string decoded;
      for (size_t i = 0; i < value.size(); ++i) {
        if (value[i] == '+') {
          decoded += ' ';
        } else if (value[i] == '%' && i + 2 < value.size() && std::isxdigit(value[i + 1]) &&
                   std::isxdigit(value[i + 2])) {
          auto hex = [](char c) -> unsigned {
            if (c >= '0' && c <= '9') return static_cast<unsigned>(c - '0');
            if (c >= 'a' && c <= 'f') return static_cast<unsigned>(c - 'a' + 10);
            return static_cast<unsigned>(c - 'A' + 10);
          };
          decoded += static_cast<char>((hex(value[i + 1]) << 4) | hex(value[i + 2]));
          i += 2;
        } else {
          decoded += value[i];
        }
      }
      params[std::move(key)].push_back(std::move(decoded));
    }
    if (amp == std::string::npos) break;
    begin = amp + 1;
  }

  auto collect = [&params](const std::vector<const char*>& keys) {
    std::vector<std::string> values;
    for (const char* key : keys) {
      auto it = params.find(key);
      if (it == params.end()) continue;
      for (const std::string& raw : it->second) {
        size_t start = 0;
        while (start <= raw.size()) {
          size_t comma = raw.find(',', start);
          std::string item = comma == std::string::npos ? raw.substr(start) : raw.substr(start, comma - start);
          size_t first = item.find_first_not_of(" \t");
          size_t last = item.find_last_not_of(" \t");
          item = first == std::string::npos ? "" : item.substr(first, last - first + 1);
          if (!item.empty()) values.push_back(item);
          if (comma == std::string::npos) break;
          start = comma + 1;
        }
      }
    }
    return values;
  };

  out.paths = collect({"paths", "path"});
  out.worktrees = collect({"worktree", "worktrees"});

  auto lib = params.find("library");
  if (lib != params.end() && !lib->second.empty()) {
    if (auto parsed = parse_library(lib->second.back())) out.library = *parsed;
  }
  auto type = params.find("type");
  if (type != params.end() && !type->second.empty()) {
    if (auto parsed = parse_type_filter(type->second.back())) out.type = *parsed;
  }
  auto dir = params.find("dir");
  if (dir != params.end() && !dir->second.empty()) out.dir = sanitize_dir(dir->second.back());
  auto unreviewed = params.find("unreviewed");
  if (unreviewed != params.end() && !unreviewed->second.empty()) {
    const std::string value = lower(unreviewed->second.back());
    out.unreviewed_only = value == "1" || value == "true" || value == "yes";
  }
  out.has_any_param = !params.empty();
  return out;
}

std::optional<ReviewAction> review_action_for_key(const std::string& key_text, bool item_open) {
  if (key_text == "Left") {
    if (item_open) return ReviewAction::Prev;
    return std::nullopt;
  }
  if (key_text == "Right") {
    if (item_open) return ReviewAction::Next;
    return std::nullopt;
  }
  if (key_text == "Escape") return ReviewAction::Close;
  if (key_text == "f" || key_text == "F") return ReviewAction::ToggleZoom;
  if (key_text == "+" || key_text == "=") return ReviewAction::ZoomIn;
  if (key_text == "-" || key_text == "_") return ReviewAction::ZoomOut;
  if (key_text == "0") return ReviewAction::ZoomFit;
  if (item_open) {
    if (key_text == "k" || key_text == "K") return ReviewAction::Keep;
    if (key_text == "m" || key_text == "M") return ReviewAction::Maybe;
    if (key_text == "r" || key_text == "R") return ReviewAction::Reject;
  }
  return std::nullopt;
}

int review_selection_index(const std::vector<GridItem>& items, const std::string& key) {
  if (key.empty()) return 0;
  for (std::size_t i = 0; i < items.size(); ++i) {
    if (item_key(items[i]) == key) return static_cast<int>(i) + 1;
  }
  return 0;
}

std::string format_review_position(int index_1based, int total) {
  if (total < 0) total = 0;
  if (index_1based < 0) index_1based = 0;
  if (index_1based > total) index_1based = total;
  return std::to_string(index_1based) + " of " + std::to_string(total);
}

std::string review_keyboard_hint() {
  // Keys match review_action_for_key (Left/Right, Esc, F, +/=, -/_, 0, K/M/R)
  // plus F5 reload, which the widget handles and is not a verdict.
  return "Left/Right previous/next · K keep · M maybe · R reject · F zoom · +/- zoom · 0 fit · "
         "Esc close · F5 reload";
}

std::string size_text(long long bytes) {
  if (bytes >= 1000000) {
    const double mb = static_cast<double>(bytes) / 1000000.0;
    char buf[32];
    std::snprintf(buf, sizeof(buf), "%.1f MB", mb);
    return buf;
  }
  return std::to_string(std::max<long long>(1, (bytes + 500) / 1000)) + " kB";
}

std::optional<std::string> extract_seed(const std::string& name) {
  static const std::regex kSeed(R"(seed[_-]?([0-9]+))", std::regex_constants::icase);
  std::smatch match;
  if (std::regex_search(name, match, kSeed)) return match[1].str();
  return std::nullopt;
}

int clamp_thumb(int px) {
  if (px < kThumbMin) return kThumbMin;
  if (px > kThumbMax) return kThumbMax;
  return px;
}

std::string thumbnail_caption(const GridItem& item, const VerdictIndex& verdicts) {
  std::string caption = item.worktree.has_value() ? item.name + " · " + *item.worktree : item.name;
  if (!is_pack_root(item.library) && item.size.has_value()) {
    caption += "\n" + kind_string(item.kind) + " · " + size_text(*item.size);
    if (item.has_record) caption += " · take record";
  }
  if (!is_pack_root(item.library)) {
    if (const Verdict* verdict = find_verdict(verdicts, item_rel(item, ""), item.worktree)) {
      caption += "\n" + verdict->verdict;
      if (verdict->watched_all) caption += " · watched";
    }
  }
  return caption;
}

// ---------------------------------------------------------------------------
// Thumbnail pipeline helpers (#240)

std::string fnv1a64_hex(const std::string& raw) {
  unsigned long long hash = 14695981039346656037ULL;  // FNV offset basis
  for (unsigned char c : raw) {
    hash ^= c;
    hash *= 1099511628211ULL;  // FNV prime
  }
  char buf[17];
  std::snprintf(buf, sizeof(buf), "%016llx", hash);
  return buf;
}

std::string thumb_cache_key(const std::string& root, const std::string& rel, long long mtime, int px) {
  return root + "|" + rel + "|" + std::to_string(mtime) + "|" + std::to_string(px);
}

std::string thumb_cache_filename(const std::string& key) { return fnv1a64_hex(key) + ".png"; }

std::map<std::string, std::string> resolve_media_roots(const std::string& repo_root,
                                                       const std::map<std::string, std::string>& env) {
  const std::string home = [&] {
    const auto it = env.find("HOME");
    return it == env.end() ? std::string() : it->second;
  }();
  auto repo = [&](std::initializer_list<const char*> parts) {
    std::string path = repo_root;
    for (const char* part : parts) {
      if (!path.empty() && path.back() != '/') path += '/';
      path += part;
    }
    return path;
  };
  std::map<std::string, std::string> out;
  const auto env_or = [&](const char* key, const std::string& fallback) {
    const auto it = env.find(key);
    return (it == env.end() || it->second.empty()) ? fallback : it->second;
  };
  out["clips"] = env_or("ROGUE_PLAY_MEDIA_CLIPS", repo({"temp", "renders", "clips"}));
  out["concepts"] = env_or("ROGUE_PLAY_MEDIA_CONCEPTS", repo({"game", "art", "concepts"}));
  out["ui"] = env_or("ROGUE_PLAY_MEDIA_UI", repo({"game", "art", "ui"}));
  out["models"] = env_or("ROGUE_PLAY_MEDIA_MODELS", repo({"temp", "renders", "models"}));
  out["art_models"] = env_or("ROGUE_PLAY_MEDIA_ART_MODELS", repo({"game", "art", "models"}));
  out["packs"] = env_or("ROGUE_PLAY_PACKS", repo({"game", "build", "art_samples"}));
  std::string outfits;
  if (!home.empty()) outfits = home + "/.rp-staging/outfit-mining/fullpass";
  out["outfits"] = env_or("ROGUE_PLAY_MEDIA_OUTFITS", outfits);
  return out;
}

ItemMetaText index_meta_text_lines(const std::vector<std::string>& lines) {
  // Newest row per (root, worktree, path) wins; std::map key order is fine for
  // a lookup index.
  std::map<std::string, JsonValue> latest;
  for (const std::string& line : lines) {
    JsonValue row;
    if (!json_parse(line, row) || !row.is_object()) continue;
    const JsonValue& overrides = row.at("overrides");
    if (!overrides.is_object()) continue;
    const JsonValue& path = row.at("path");
    if (!path.is_string() || path.as_string().empty()) continue;
    const JsonValue& worktree = row.at("worktree");
    const std::optional<std::string> tree =
        worktree.is_string() && !worktree.as_string().empty()
            ? std::optional(worktree.as_string())
            : std::nullopt;
    // The grid filters within one library, so rel keys are unique there.
    latest[badge_key(path.as_string(), tree)] = overrides;
  }
  ItemMetaText out;
  for (const auto& [key, overrides] : latest) {
    std::vector<std::string> tokens;
    const JsonValue& tags = overrides.at("tags");
    if (tags.is_array()) {
      for (const JsonValue& tag : tags.array) {
        if (tag.is_string()) tokens.push_back(tag.as_string());
      }
    }
    for (const char* field : {"characters", "concepts", "labels"}) {
      const JsonValue& value = overrides.at(field);
      if (value.is_array()) {
        for (const JsonValue& entry : value.array) {
          if (entry.is_string()) tokens.push_back(entry.as_string());
        }
      }
    }
    for (const char* field : {"series", "note", "tier"}) {
      const JsonValue& value = overrides.at(field);
      if (value.is_string() && !value.as_string().empty()) tokens.push_back(value.as_string());
    }
    if (!tokens.empty()) out[key] = std::move(tokens);
  }
  return out;
}

// ---------------------------------------------------------------------------
// JSON -> structs

namespace {

bool parse_media_listing(const JsonValue& v, MediaListing& out) {
  if (!v.is_object()) return false;
  out.root = v.at("root").as_string();
  out.path = v.at("path").as_string();
  const JsonValue& dirs = v.at("dirs");
  if (dirs.is_array())
    for (const JsonValue& d : dirs.array) out.dirs.push_back(d.as_string());
  const JsonValue& files = v.at("files");
  if (files.is_array()) {
    for (const JsonValue& f : files.array) {
      MediaFile file;
      file.name = f.at("name").as_string();
      file.kind = kind_from_server(f.at("kind").as_string());
      file.size = f.at("size").as_int();
      file.mtime = f.at("mtime").as_int();
      file.has_record = f.at("has_record").as_bool();
      file.worktree = optional_string(f.at("worktree"));
      file.reviewed = f.at("reviewed").as_bool();
      file.seen = f.at("seen").as_bool();
      out.files.push_back(std::move(file));
    }
  }
  out.truncated = v.at("truncated").as_bool();
  return true;
}

}  // namespace

std::optional<MediaListing> media_listing_from_json(const std::string& body, std::string* error) {
  JsonValue v;
  if (!json_parse(body, v) || !v.is_object()) {
    if (error) *error = "media listing is not a JSON object";
    return std::nullopt;
  }
  MediaListing out;
  if (!parse_media_listing(v, out)) {
    if (error) *error = "media listing is missing required fields";
    return std::nullopt;
  }
  return out;
}

std::optional<PackListing> pack_listing_from_json(const std::string& body, std::string* error) {
  JsonValue v;
  if (!json_parse(body, v) || !v.is_object()) {
    if (error) *error = "pack listing is not a JSON object";
    return std::nullopt;
  }
  PackListing out;
  out.path = v.at("path").as_string();
  const JsonValue& dirs = v.at("dirs");
  if (dirs.is_array())
    for (const JsonValue& d : dirs.array) out.dirs.push_back(d.as_string());
  const JsonValue& images = v.at("images");
  if (images.is_array()) {
    for (const JsonValue& img : images.array) {
      PackImage image;
      if (img.is_string()) {
        image.name = img.as_string();
      } else {
        image.name = img.at("name").as_string();
        image.worktree = optional_string(img.at("worktree"));
      }
      out.images.push_back(std::move(image));
    }
  }
  out.truncated = v.at("truncated").as_bool();
  return out;
}

std::vector<std::pair<std::string, bool>> roots_from_json(const std::string& body) {
  std::vector<std::pair<std::string, bool>> out;
  JsonValue v;
  if (!json_parse(body, v)) return out;
  const JsonValue& roots = v.at("roots");
  if (!roots.is_array()) return out;
  for (const JsonValue& row : roots.array) {
    out.emplace_back(row.at("id").as_string(), row.at("present").as_bool());
  }
  return out;
}

UnreviewedCount unreviewed_from_json(const std::string& body) {
  UnreviewedCount out;
  JsonValue v;
  if (!json_parse(body, v)) return out;
  out.total = v.at("total").as_int();
  const JsonValue& by_root = v.at("by_root");
  if (by_root.is_object()) {
    for (const auto& [root, count] : by_root.object) out.by_root[root] = count.as_int();
  }
  return out;
}

MarkDirResult mark_dir_result_from_json(const std::string& body) {
  MarkDirResult out;
  JsonValue v;
  if (!json_parse(body, v)) return out;
  out.root = v.at("root").as_string();
  out.dir = v.at("dir").as_string();
  out.folders = v.at("folders").as_int();
  out.files = v.at("files").as_int();
  out.marked = v.at("marked").as_int();
  return out;
}

bool media_info_from_json(const std::string& body, long long& size, JsonValue& record) {
  JsonValue v;
  if (!json_parse(body, v) || !v.is_object()) return false;
  size = v.at("size").as_int();
  record = v.at("record");
  return true;
}

// ---------------------------------------------------------------------------
// Blind compare (ClipPlayer sync group)

const std::vector<double>& clip_speeds() {
  static const std::vector<double> speeds = {0.1, 0.25, 0.5, 1.0, 2.0};
  return speeds;
}

double frame_rate_from_record(const JsonValue& record) {
  const double fps = record.is_object() ? record.at("fps").as_number() : 0.0;
  return fps > 0.0 && fps <= 120.0 ? fps : 16.0;
}

double next_shared_time(double current_s, int delta_frames, double fps, double duration_s) {
  const double span = duration_s > 0.0 ? duration_s : 0.0;
  const double step = fps > 0.0 ? static_cast<double>(delta_frames) / fps : 0.0;
  const double next = current_s + step;
  if (next < 0.0) return 0.0;
  if (next > span) return span;
  return next;
}

std::vector<GridItem> compare_candidates(const std::vector<GridItem>& items, const std::string& open_key) {
  std::vector<GridItem> out;
  for (const GridItem& item : items) {
    if (item.kind == Kind::Video && item_key(item) != open_key) out.push_back(item);
  }
  return out;
}

std::optional<GridItem> compare_target(const std::vector<GridItem>& items, const std::string& key) {
  if (key.empty()) return std::nullopt;
  for (const GridItem& item : items) {
    if (item.kind == Kind::Video && item_key(item) == key) return item;
  }
  return std::nullopt;
}

void SyncedClipGroup::clear() { players_.clear(); }

std::size_t SyncedClipGroup::add_player(double duration_s) {
  players_.push_back(Player{0.0, duration_s});
  return players_.size() - 1;
}

void SyncedClipGroup::set_time(std::size_t index, double time_s) {
  if (index < players_.size()) players_[index].time_s = time_s;
}

void SyncedClipGroup::set_duration(std::size_t index, double duration_s) {
  if (index < players_.size()) players_[index].duration_s = duration_s;
}

double SyncedClipGroup::time_at(std::size_t index) const {
  return index < players_.size() ? players_[index].time_s : 0.0;
}

std::vector<double> SyncedClipGroup::play_both_targets() const {
  // syncPlay(): v.currentTime = 0; v.play() for every registered player.
  return std::vector<double>(players_.size(), 0.0);
}

std::vector<double> SyncedClipGroup::step_both_targets(int delta_frames, double fps) const {
  std::vector<double> out;
  out.reserve(players_.size());
  for (const Player& player : players_) {
    out.push_back(next_shared_time(player.time_s, delta_frames, fps, player.duration_s));
  }
  return out;
}

}  // namespace rp::dashboard::review
