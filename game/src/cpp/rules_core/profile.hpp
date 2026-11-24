#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace rp {

/// Profile schema for the frozen meta snapshot (#163). Bump `kProfileSchema`
/// and `ProfileState::schema_version` together on any field change.
inline constexpr std::string_view kProfileSchema = "rp-profile@1";
inline constexpr std::string_view kReplayHeaderSchema = "rp-replay-header@1";

/// FNV-1a 64, identical to the rp_sim replay-log hash, so a snapshot hash and a
/// log hash can be compared across tools.
std::uint64_t fnv1a64(std::string_view bytes);

/// Persistent meta profile, frozen into a replay header snapshot so replays
/// stay deterministic when meta state exists. Hub currencies are not built
/// here; only the two schema fields exist. Relationship values are plain
/// integers per pair/character id (the pair meter); meta unlocks are ids of
/// character-unlock buildings, romance unlocks and similar.
struct ProfileState {
	std::int32_t schema_version = 1;
	std::map<std::string, std::int32_t> relationships;
	std::vector<std::string> meta_unlocks;
	/// Two persistent currencies (owner meta-economy answers): points buy
	/// content, wins drive ascension.
	std::int64_t points = 0;
	std::int64_t wins = 0;
};

/// Empty profile: the snapshot rp_sim freezes when no meta state exists.
ProfileState default_profile();

struct ProfileParseResult {
	bool ok = false;
	std::string error;
	ProfileState profile;
};

/// Deterministic JSON: map keys are sorted, meta_unlocks are sorted on write.
std::string serialize_profile(const ProfileState &profile);
ProfileParseResult parse_profile(std::string_view text);

/// Hash of the canonical serialization; the "snapshot hash" in the header.
std::uint64_t profile_snapshot_hash(const ProfileState &profile);

/// Replay header: ties a replay to its seed, the rules version, a content
/// version (hash of the exact content files the run loaded) and the frozen
/// meta snapshot hash. `profile_json` carries the full frozen snapshot.
struct ReplayHeader {
	std::uint64_t seed = 0;
	std::string rules_version;
	std::string content_version;
	std::uint64_t snapshot_hash = 0;
	std::string profile_json;
};

struct ReplayHeaderParseResult {
	bool ok = false;
	std::string error;
	ReplayHeader header;
};

std::string serialize_replay_header(const ReplayHeader &header);
ReplayHeaderParseResult parse_replay_header(std::string_view text);

/// One header line (JSON + newline) for the first line of a replay JSONL.
std::string make_replay_header_line(std::uint64_t seed, std::string_view rules_version,
		std::string_view content_version, const ProfileState &snapshot);

} // namespace rp
