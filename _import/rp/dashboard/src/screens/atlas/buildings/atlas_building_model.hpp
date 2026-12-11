#pragma once

// Qt-free building model discovery, local glTF/GLB validation, turntable camera math,
// and test GLB writer for the Lore Atlas 3D Building Model Viewer (#278, lane U6).
//
// Roadmap rules enforced here:
//   - Rule 1: Never parses or writes markdown; metadata is JSON/filesystem only.
//   - Rule 3: Preserves region placement_confidence and coord_confidence verbatim.
//   - Rule 9: Strictly local files only; never starts Blender/ComfyUI or takes GPU lock.
//   - Non-commercial quarantine: models under `$ROGUE_PLAY_DATA/atlas/models/` are
//     tagged `ProvenanceKind::NcInternalOnly` ("nc_internal_only (not for game/)").

#include <cstdint>
#include <filesystem>
#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard::atlas_buildings {

struct Vec3 {
  double x = 0.0;
  double y = 0.0;
  double z = 0.0;
};

enum class ProvenanceKind {
  NcInternalOnly = 0,  // $ROGUE_PLAY_DATA/atlas/models/<region>/ (not for game/)
  RepoCleared = 1,     // Repo-tracked commercially cleared asset under game/
  Unknown = 2,
  StagedPreview = 3,   // $RP_ATLAS_MODELS_DIR/<region>/ dev override (staged, not for game/)
};

// Dev override: when set to a directory, discovery reads `<dir>/<region>/<id>.glb` first,
// ahead of the repo and the data dir, so staged models (for example
// `temp/renders/models/atlas/`) can be previewed without copying them into the data dir.
inline constexpr const char* kModelsOverrideEnv = "RP_ATLAS_MODELS_DIR";

enum class LightingPreset {
  Moonlit = 0,    // Default nocturnal blue moonlight + warm lantern fill
  WarmSalon = 1,  // Candlelit salon warm key + mahogany bounce
  Clay = 2,       // Neutral architectural inspection studio lighting
  Dusk = 3,       // Low warm key + cool rim + cool sky fill (default; reads detailed models)
};

enum class CameraViewPreset {
  Iso = 0,    // 3/4 architectural isometric inspection view
  Front = 1,  // +Z front facade elevation
  Back = 2,   // -Z rear facade elevation
  Left = 3,   // -X left elevation
  Right = 4,  // +X right elevation
  Top = 5,    // Plan / roof inspection view (clamped to max pitch)
};

struct CameraAngles {
  double yaw_deg = 32.0;
  double pitch_deg = 22.0;
};

struct GlbProbeResult {
  bool ok = false;
  bool is_binary_glb = false;
  int gltf_major_version = 0;
  int mesh_count = 0;
  int triangle_count = 0;
  std::uint64_t file_size_bytes = 0;
  std::string error;
};

struct BuildingEntry {
  std::string id;
  std::string title;
  std::string region_id;
  std::filesystem::path file_path;  // Empty when model is pending / not linked yet
  std::string display_path;         // Human-readable path (e.g. $ROGUE_PLAY_DATA/atlas/models/...)
  ProvenanceKind provenance = ProvenanceKind::NcInternalOnly;
  std::string placement_confidence;  // overseer | inferred | open | "" (renders as "?")
  std::string coord_confidence;      // overseer_reviewed | drafted | "" (renders as "?")
  std::string source;                // Cited lore / overseer source (never invented)
  std::string status_note;
  bool has_model = false;
  std::uint64_t file_size_bytes = 0;
  int triangle_count = 0;
  std::string kind;
  double world_u = 0.0;
  double world_v = 0.0;
  bool has_world_uv = false;
};

// Triangle / LOD budgets for nc_internal_only Atlas GLBs (lane 30).
// LOD0 = Scene full mesh, LOD1 = Street, LOD2 = District silhouette.
inline constexpr int kLod0MaxTriangles = 25000;
inline constexpr int kLod1MaxTriangles = 8000;
inline constexpr int kLod2MaxTriangles = 1500;

// True when a discovered file is an LOD sidecar (`*_lod1.glb`) or kit mesh, not a building.
bool is_lod_or_kit_stem(std::string_view stem);

struct RegionBuildingsCatalog {
  std::string region_id;
  std::string region_title;
  std::string placement_confidence;
  std::string coord_confidence;
  std::string expected_dir_hint;
  std::vector<BuildingEntry> buildings;

  bool has_any_model() const {
    for (const auto& b : buildings) {
      if (b.has_model) return true;
    }
    return false;
  }
};

struct TurntableCamera3D {
  double yaw_deg = 32.0;
  double pitch_deg = 22.0;
  double distance = 14.0;
  Vec3 target{0.0, 2.0, 0.0};

  double default_yaw_deg = 32.0;
  double default_pitch_deg = 22.0;
  double default_distance = 14.0;
  Vec3 default_target{0.0, 2.0, 0.0};
  double model_radius = 4.0;

  static constexpr double kMinPitchDeg = -80.0;
  static constexpr double kMaxPitchDeg = 80.0;

  void frame_bounds(const Vec3& bounds_min, const Vec3& bounds_max);
  void reset();
  void apply_view_preset(CameraViewPreset preset);
  void orbit_by(double delta_yaw_deg, double delta_pitch_deg);
  void pan_by(double dx_pixels, double dy_pixels, double viewport_height);
  void zoom_by(double scale_factor);
  Vec3 eye_position() const;
};

// Sanitizes a region or building identifier (returns empty if traversal/invalid).
std::string sanitize_slug(std::string_view raw);

// Humanizes a slug like "conservatory_hall" -> "Conservatory Hall".
std::string humanize_slug(std::string_view slug);

// Resolves `$ROGUE_PLAY_DATA` from environment or `$HOME/RoguePlay-Data`.
std::filesystem::path resolve_default_data_root();

// `$RP_ATLAS_MODELS_DIR` when it names an existing directory, else empty.
std::filesystem::path resolve_models_override_root();

// Formats provenance badge text.
std::string provenance_label(ProvenanceKind kind);

// Formats lighting preset label.
std::string lighting_preset_label(LightingPreset preset);

// Pure helper computing target (yaw_deg, pitch_deg) for a camera view preset.
CameraAngles camera_view_preset_angles(CameraViewPreset preset);

// Formats camera view preset label ("Iso", "Front", "Back", "Left", "Right", "Top").
std::string camera_view_preset_label(CameraViewPreset preset);

// Case-insensitive substring match against a building's title, id, kind, or filename.
// Empty or whitespace-only `query` matches all entries.
bool matches_building_filter(const BuildingEntry& entry, std::string_view query);

// Returns indices into `catalog.buildings` matching `query`, preserving original catalog order.
std::vector<int> filter_building_indices(const RegionBuildingsCatalog& catalog,
                                         std::string_view query);

// Formats placement or coordinate confidence verbatim without inventing canon ("?" when unknown).
std::string display_building_confidence(std::string_view raw_confidence);

// Parses optional `continent.regions[].buildings[]` entries for `region_id` from a
// `world_map.json` file (JSON only, zero markdown). Returns true when the region was found.
bool load_world_map_buildings(const std::filesystem::path& world_map_json,
                              std::string_view region_id, std::vector<BuildingEntry>& out,
                              std::string* region_title_out = nullptr,
                              std::string* region_pconf_out = nullptr,
                              std::string* region_cconf_out = nullptr);

// Loads buildings from every region. Empty region_id in the per-region loader is invalid;
// this walks the whole continent for overlap checks.
bool load_all_world_map_buildings(const std::filesystem::path& world_map_json,
                                  std::vector<BuildingEntry>& out);

// Finds a building index in `catalog` by sanitized id (-1 if not present).
int find_building_index(const RegionBuildingsCatalog& catalog, std::string_view building_id);

// Ensures `building_id` is present in `catalog` (enriching existing metadata or appending a
// pending placeholder entry when absent so the full region list is preserved). Returns its index
// or -1 if `building_id` is empty/invalid.
int ensure_building_entry(RegionBuildingsCatalog& catalog, std::string_view building_id,
                          std::string_view title_override = {},
                          std::string_view placement_confidence_override = {},
                          std::string_view coord_confidence_override = {},
                          std::string_view source_override = {});

// Validates that `path` is a local `.glb`/`.gltf` regular file (rejects remote URLs,
// `..` traversal, and paths escaping `allowed_root` when provided).
bool validate_local_gltf_path(const std::filesystem::path& path,
                              const std::filesystem::path& allowed_root = {},
                              std::string* error_out = nullptr);

// Probes a local `.glb` or `.gltf` file header (validates glTF 2.0 magic/JSON and extracts
// mesh/triangle counts without external libraries).
GlbProbeResult probe_gltf_file(const std::filesystem::path& path);

// Discovers all local building models (and optional manifest-declared pending buildings)
// for `region_id`. Folders are scanned in precedence order; the first folder that has a
// building id wins it:
//   1. `<override_root>/<region_id>/`               (StagedPreview, dev override; optional)
//   2. `<repo_root>/game/art/models/atlas/<region_id>/` (RepoCleared)
//   3. `<data_root>/atlas/models/<region_id>/`      (NcInternalOnly)
RegionBuildingsCatalog discover_region_buildings(
    std::string_view region_id, std::string_view region_title,
    std::string_view placement_confidence, std::string_view coord_confidence,
    const std::filesystem::path& data_root, const std::filesystem::path& repo_root = {},
    const std::filesystem::path& override_root = {});

// Smooth OutCubic interpolation between two turntable camera states (instant snap if reduced_motion).
TurntableCamera3D lerp_turntable(const TurntableCamera3D& from, const TurntableCamera3D& to,
                                 double t, bool reduced_motion);

// Writes a compact, spec-compliant glTF 2.0 binary `.glb` architectural model
// (variant 0 gothic hall, 1 velvet salon, 2 harbour town, 3 academy courtyard, 4 gallery hall;
//  lod_level 0 full / 1 street / 2 district) without committing binary blobs to git.
bool write_architectural_test_glb(const std::filesystem::path& out_path, int variant = 0,
                                  std::string* error_out = nullptr, int lod_level = 0);

}  // namespace rp::dashboard::atlas_buildings
