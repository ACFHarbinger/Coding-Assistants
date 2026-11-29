#include "dashboard/screens/atlas/shell/atlas_cast_export_model.hpp"

#include <algorithm>
#include <cctype>
#include <cstdlib>
#include <sstream>

#include "dashboard/screens/atlas/shell/atlas_char_sheet_model.hpp"

namespace rp::dashboard::atlas_shell {

namespace {

std::string to_lower_ascii(std::string_view sv) {
  std::string out;
  out.reserve(sv.size());
  for (unsigned char c : sv) out.push_back(static_cast<char>(std::tolower(c)));
  return out;
}

std::string sanitize_slug(std::string_view raw) {
  std::string out;
  out.reserve(std::min<std::size_t>(raw.size(), 48));
  bool prev_under = false;
  for (unsigned char c : raw) {
    if (std::isalnum(c)) {
      out.push_back(static_cast<char>(std::tolower(c)));
      prev_under = false;
    } else if ((c == '-' || c == '_' || c == ' ' || c == '/') && !out.empty() && !prev_under) {
      out.push_back('_');
      prev_under = true;
    }
    if (out.size() >= 48) break;
  }
  while (!out.empty() && out.back() == '_') out.pop_back();
  return out;
}

std::string clean_iso_date(std::string_view raw) {
  std::string out;
  out.reserve(10);
  for (unsigned char c : raw) {
    if (std::isdigit(c) || c == '-') out.push_back(static_cast<char>(c));
    if (out.size() >= 10) break;
  }
  return out;
}

bool has_parent_traversal(const std::filesystem::path& p) {
  for (const auto& part : p) {
    if (part == "..") return true;
  }
  return false;
}

std::filesystem::path resolve_for_containment(const std::filesystem::path& p) {
  std::error_code ec;
  const auto canon = std::filesystem::weakly_canonical(p, ec);
  if (!ec && !canon.empty()) return canon.lexically_normal();
  const auto abs = std::filesystem::absolute(p, ec);
  if (!ec && !abs.empty()) return abs.lexically_normal();
  return p.lexically_normal();
}

bool is_path_inside_or_equal(const std::filesystem::path& candidate,
                             const std::filesystem::path& root) {
  if (root.empty()) return false;
  const auto c_norm = resolve_for_containment(candidate);
  const auto r_norm = resolve_for_containment(root);
  auto r_it = r_norm.begin();
  auto c_it = c_norm.begin();
  for (; r_it != r_norm.end(); ++r_it, ++c_it) {
    if (c_it == c_norm.end() || *c_it != *r_it) return false;
  }
  return true;
}

int kind_sort_rank(std::string_view kind) {
  const std::string low = to_lower_ascii(kind);
  if (low == "playable") return 0;
  if (low == "boss") return 1;
  if (low == "elite") return 2;
  if (low == "figure") return 3;
  if (low == "anonymous") return 4;
  return 5;
}

int squad_sort_rank(int squad) {
  if (squad > 0) return squad;
  return 99;
}

int auto_columns_for_count(int item_count) {
  if (item_count <= 1) return 1;
  if (item_count <= 4) return item_count;
  if (item_count <= 8) return 4;
  if (item_count <= 25) return 5;
  return 6;
}

}  // namespace

std::string normalize_cast_kind_filter(std::string_view kind) {
  const std::string low = to_lower_ascii(kind);
  if (low.empty() || low == "all" || low == "any") return {};
  if (low == "playable" || low == "boss" || low == "elite" || low == "figure" ||
      low == "anonymous") {
    return low;
  }
  return low;
}

bool character_matches_cast_filter(const AtlasCharacter& ch, const CastExportFilter& filter) {
  const std::string norm_kind = normalize_cast_kind_filter(filter.kind);
  if (!norm_kind.empty() && to_lower_ascii(ch.kind) != norm_kind) {
    return false;
  }
  if (filter.squad > 0 && ch.squad != filter.squad) {
    return false;
  }
  return true;
}

std::vector<const AtlasCharacter*> filter_cast_for_export(const AtlasIndex& index,
                                                          const CastExportFilter& filter) {
  std::vector<const AtlasCharacter*> out;
  out.reserve(index.characters.size());
  for (const auto& ch : index.characters) {
    if (character_matches_cast_filter(ch, filter)) {
      out.push_back(&ch);
    }
  }
  std::sort(out.begin(), out.end(), [](const AtlasCharacter* a, const AtlasCharacter* b) {
    const int ka = kind_sort_rank(a->kind);
    const int kb = kind_sort_rank(b->kind);
    if (ka != kb) return ka < kb;
    if (ka == 0) {
      const int sa = squad_sort_rank(a->squad);
      const int sb = squad_sort_rank(b->squad);
      if (sa != sb) return sa < sb;
    }
    const std::string na = to_lower_ascii(a->name);
    const std::string nb = to_lower_ascii(b->name);
    if (na != nb) return na < nb;
    return a->id < b->id;
  });
  return out;
}

std::string format_cast_filter_label(const CastExportFilter& filter) {
  const std::string norm_kind = normalize_cast_kind_filter(filter.kind);
  std::vector<std::string> parts;
  if (!norm_kind.empty()) {
    parts.push_back(display_character_kind(norm_kind));
  }
  if (filter.squad > 0) {
    parts.push_back("Squad " + std::to_string(filter.squad));
  }
  if (parts.empty()) return "All cast";
  std::ostringstream os;
  for (std::size_t i = 0; i < parts.size(); ++i) {
    if (i > 0) os << " · ";
    os << parts[i];
  }
  return os.str();
}

std::string default_cast_export_folder_name(std::string_view date_iso,
                                            const CastExportFilter& filter,
                                            bool safe_share) {
  std::ostringstream os;
  os << "cast";
  const std::string clean_date = clean_iso_date(date_iso);
  if (!clean_date.empty()) {
    os << "_" << clean_date;
  } else {
    os << "_undated";
  }
  const std::string norm_kind = sanitize_slug(normalize_cast_kind_filter(filter.kind));
  if (!norm_kind.empty()) {
    os << "_" << norm_kind;
  }
  if (filter.squad > 0) {
    os << "_squad" << filter.squad;
  }
  if (safe_share) {
    os << "_safe";
  }
  return os.str();
}

std::filesystem::path default_cast_export_dir(const std::filesystem::path& data_root,
                                              std::string_view date_iso,
                                              const CastExportFilter& filter,
                                              bool safe_share) {
  std::filesystem::path base = data_root;
  if (base.empty()) {
    if (const char* env = std::getenv("ROGUE_PLAY_DATA"); env && *env) {
      base = std::filesystem::path(env);
    } else if (const char* home = std::getenv("HOME"); home && *home) {
      base = std::filesystem::path(home) / "RoguePlay-Data";
    } else {
      base = std::filesystem::temp_directory_path() / "RoguePlay-Data";
    }
  }
  return base / "atlas" / "exports" /
         default_cast_export_folder_name(date_iso, filter, safe_share);
}

bool validate_cast_export_dir(const std::filesystem::path& target_dir,
                              const std::filesystem::path& repo_root,
                              std::string* error_out) {
  auto fail = [&](std::string msg) {
    if (error_out) *error_out = std::move(msg);
    return false;
  };
  if (target_dir.empty()) {
    return fail("Export folder path is empty.");
  }
  if (has_parent_traversal(target_dir)) {
    return fail("Export folder path must not contain '..' traversal.");
  }
  if (!repo_root.empty() && is_path_inside_or_equal(target_dir, repo_root)) {
    return fail(
        "Refusing to export cast sheets inside the repository. Use "
        "~/RoguePlay-Data/atlas/exports/.");
  }
  return true;
}

std::string cast_member_sheet_filename(std::string_view char_id, int scale, bool safe_share) {
  std::string slug = sanitize_slug(char_id);
  if (slug.empty()) slug = "character";
  std::ostringstream os;
  os << slug;
  if (safe_share) os << "_safe";
  if (std::clamp(scale, 1, 2) > 1) os << "_" << std::clamp(scale, 1, 2) << "x";
  os << ".png";
  return os.str();
}

std::string contact_sheet_filename(int scale, bool safe_share) {
  std::ostringstream os;
  os << "contact_sheet";
  if (safe_share) os << "_safe";
  if (std::clamp(scale, 1, 2) > 1) os << "_" << std::clamp(scale, 1, 2) << "x";
  os << ".png";
  return os.str();
}

ContactSheetLayout compute_contact_sheet_layout(int item_count,
                                                int requested_columns,
                                                int scale) {
  ContactSheetLayout layout;
  layout.scale = std::clamp(scale, 1, 2);
  layout.item_count = std::max(0, item_count);

  if (requested_columns > 0) {
    layout.columns = std::clamp(requested_columns, 1, 8);
  } else {
    layout.columns = auto_columns_for_count(layout.item_count);
  }
  if (layout.item_count > 0 && layout.columns > layout.item_count && requested_columns <= 0) {
    layout.columns = layout.item_count;
  }
  layout.rows =
      layout.item_count > 0 ? (layout.item_count + layout.columns - 1) / layout.columns : 1;

  const int grid_w =
      layout.columns * layout.tile_w + std::max(0, layout.columns - 1) * layout.gap_x;
  const int grid_h = layout.rows * layout.tile_h + std::max(0, layout.rows - 1) * layout.gap_y;

  // Ensure enough horizontal room for header & footer even on 1-2 character filtered exports.
  layout.logical_w = std::max(960, layout.outer_pad * 2 + grid_w);
  layout.logical_h = layout.header_h + layout.outer_pad + grid_h + layout.outer_pad + layout.footer_h;
  layout.out_w = layout.logical_w * layout.scale;
  layout.out_h = layout.logical_h * layout.scale;

  // Center the grid horizontally if logical_w was floored to 960.
  const int grid_left = (layout.logical_w - grid_w) / 2;
  const int grid_top = layout.header_h + layout.outer_pad;

  layout.tiles.reserve(static_cast<std::size_t>(layout.item_count));
  for (int i = 0; i < layout.item_count; ++i) {
    ContactSheetTileRect tr;
    tr.col = i % layout.columns;
    tr.row = i / layout.columns;
    tr.x = grid_left + tr.col * (layout.tile_w + layout.gap_x);
    tr.y = grid_top + tr.row * (layout.tile_h + layout.gap_y);
    tr.w = layout.tile_w;
    tr.h = layout.tile_h;
    layout.tiles.push_back(tr);
  }
  return layout;
}

ContactSheetCaption format_contact_sheet_caption(const CastExportSpec& spec,
                                                 const ContactSheetLayout& layout) {
  ContactSheetCaption cap;
  cap.badge_text = "INTERNAL ONLY";

  const std::string date_str = spec.date_iso.empty() ? "undated" : spec.date_iso;
  const std::string filter_label = format_cast_filter_label(spec.filter);
  const std::string noun = (layout.item_count == 1) ? "character" : "characters";

  std::ostringstream left;
  left << "Lore Atlas · Cast Contact Sheet · " << layout.item_count << " " << noun << " · "
       << filter_label << " · " << date_str;
  cap.left_text = left.str();

  std::ostringstream right;
  right << layout.out_w << "x" << layout.out_h;
  if (layout.scale > 1) right << " · " << layout.scale << "x";
  if (spec.safe_share) right << " · Safe Share: T0 MASK";
  cap.right_text = right.str();
  return cap;
}

}  // namespace rp::dashboard::atlas_shell
