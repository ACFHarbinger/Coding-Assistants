#include "rules_core/profile.hpp"

#include "rules_core/json.hpp"

#include <algorithm>
#include <cstdio>

namespace rp {

std::uint64_t fnv1a64(std::string_view bytes) {
	std::uint64_t hash = 14695981039346656037ULL;
	for (char ch : bytes) {
		hash ^= static_cast<std::uint64_t>(static_cast<unsigned char>(ch));
		hash *= 1099511628211ULL;
	}
	return hash;
}

ProfileState default_profile() {
	return ProfileState{};
}

static void append_json_string(std::string &out, std::string_view value) {
	out.push_back('"');
	for (char ch : value) {
		switch (ch) {
			case '"': out += "\\\""; break;
			case '\\': out += "\\\\"; break;
			case '\n': out += "\\n"; break;
			case '\r': out += "\\r"; break;
			case '\t': out += "\\t"; break;
			default:
				if (static_cast<unsigned char>(ch) < 0x20) {
					char buf[8];
					std::snprintf(buf, sizeof(buf), "\\u%04x", ch);
					out += buf;
				} else {
					out.push_back(ch);
				}
		}
	}
	out.push_back('"');
}

static void append_hex64(std::string &out, std::uint64_t value) {
	char buf[17];
	std::snprintf(buf, sizeof(buf), "%016llx", static_cast<unsigned long long>(value));
	out += buf;
}

std::string serialize_profile(const ProfileState &profile) {
	std::string out;
	out.reserve(128);
	out += "{\"schema\":";
	append_json_string(out, kProfileSchema);
	out += ",\"schema_version\":";
	out += std::to_string(profile.schema_version);
	out += ",\"relationships\":{";
	bool first = true;
	for (const auto &[id, value] : profile.relationships) {
		if (!first) {
			out.push_back(',');
		}
		first = false;
		append_json_string(out, id);
		out.push_back(':');
		out += std::to_string(value);
	}
	out += "},\"meta_unlocks\":[";
	std::vector<std::string> unlocks = profile.meta_unlocks;
	std::sort(unlocks.begin(), unlocks.end());
	first = true;
	for (const std::string &unlock : unlocks) {
		if (!first) {
			out.push_back(',');
		}
		first = false;
		append_json_string(out, unlock);
	}
	out += "],\"points\":";
	out += std::to_string(profile.points);
	out += ",\"wins\":";
	out += std::to_string(profile.wins);
	out.push_back('}');
	return out;
}

std::uint64_t profile_snapshot_hash(const ProfileState &profile) {
	return fnv1a64(serialize_profile(profile));
}

/// Minimal deterministic writer for parsed values (the repo parser has no
/// writer); object fields keep their parse (insertion) order.
static void json_dump(const JsonValue &value, std::string &out) {
	switch (value.type) {
		case JsonValue::Type::Null: out += "null"; break;
		case JsonValue::Type::Bool: out += value.boolean ? "true" : "false"; break;
		case JsonValue::Type::Number: out += std::to_string(value.number); break;
		case JsonValue::Type::String: append_json_string(out, value.string); break;
		case JsonValue::Type::Array: {
			out.push_back('[');
			bool first = true;
			for (const JsonValue &item : value.array) {
				if (!first) out.push_back(',');
				first = false;
				json_dump(item, out);
			}
			out.push_back(']');
			break;
		}
		case JsonValue::Type::Object: {
			out.push_back('{');
			bool first = true;
			for (const auto &[key, item] : value.object) {
				if (!first) out.push_back(',');
				first = false;
				append_json_string(out, key);
				out.push_back(':');
				json_dump(item, out);
			}
			out.push_back('}');
			break;
		}
	}
}

static bool read_int(const JsonValue &value, std::int64_t min, std::int64_t max, std::int64_t &out) {
	if (value.type != JsonValue::Type::Number) {
		return false;
	}
	if (value.number < min || value.number > max) {
		return false;
	}
	out = value.number;
	return true;
}

ProfileParseResult parse_profile(std::string_view text) {
	ProfileParseResult result;
	const JsonParseResult parsed = parse_json(text);
	if (!parsed.ok) {
		result.error = parsed.error;
		return result;
	}
	if (parsed.value.type != JsonValue::Type::Object) {
		result.error = "profile must be an object";
		return result;
	}
	const JsonValue *schema = json_field(parsed.value, "schema");
	if (schema == nullptr || schema->type != JsonValue::Type::String || schema->string != kProfileSchema) {
		result.error = "profile schema must be rp-profile@1";
		return result;
	}
	ProfileState profile;
	const JsonValue *version = json_field(parsed.value, "schema_version");
	std::int64_t version_value = 0;
	if (version == nullptr || !read_int(*version, 1, 1, version_value)) {
		result.error = "schema_version must be 1";
		return result;
	}
	profile.schema_version = static_cast<std::int32_t>(version_value);
	const JsonValue *relationships = json_field(parsed.value, "relationships");
	if (relationships == nullptr || relationships->type != JsonValue::Type::Object) {
		result.error = "relationships must be an object";
		return result;
	}
	for (const auto &[id, value] : relationships->object) {
		std::int64_t meter = 0;
		if (!read_int(value, INT32_MIN, INT32_MAX, meter)) {
			result.error = "relationship meter for " + id + " is not a 32-bit integer";
			return result;
		}
		profile.relationships[id] = static_cast<std::int32_t>(meter);
	}
	const JsonValue *unlocks = json_field(parsed.value, "meta_unlocks");
	if (unlocks == nullptr || unlocks->type != JsonValue::Type::Array) {
		result.error = "meta_unlocks must be an array";
		return result;
	}
	for (const JsonValue &item : unlocks->array) {
		if (item.type != JsonValue::Type::String) {
			result.error = "meta_unlocks entries must be strings";
			return result;
		}
		profile.meta_unlocks.push_back(item.string);
	}
	const JsonValue *points = json_field(parsed.value, "points");
	const JsonValue *wins = json_field(parsed.value, "wins");
	if (points == nullptr || wins == nullptr || !read_int(*points, 0, INT64_MAX, profile.points) ||
			!read_int(*wins, 0, INT64_MAX, profile.wins)) {
		result.error = "points and wins must be non-negative integers";
		return result;
	}
	result.ok = true;
	result.profile = std::move(profile);
	return result;
}

std::string serialize_replay_header(const ReplayHeader &header) {
	std::string out;
	out.reserve(192);
	out += "{\"schema\":";
	append_json_string(out, kReplayHeaderSchema);
	out += ",\"seed\":";
	out += std::to_string(header.seed);
	out += ",\"rules_version\":";
	append_json_string(out, header.rules_version);
	out += ",\"content_version\":";
	append_json_string(out, header.content_version);
	out += ",\"snapshot_hash\":\"";
	append_hex64(out, header.snapshot_hash);
	out += "\",\"profile\":";
	out += header.profile_json.empty() ? std::string("{}") : header.profile_json;
	out.push_back('}');
	return out;
}

ReplayHeaderParseResult parse_replay_header(std::string_view text) {
	ReplayHeaderParseResult result;
	const JsonParseResult parsed = parse_json(text);
	if (!parsed.ok) {
		result.error = parsed.error;
		return result;
	}
	if (parsed.value.type != JsonValue::Type::Object) {
		result.error = "replay header must be an object";
		return result;
	}
	const JsonValue *schema = json_field(parsed.value, "schema");
	if (schema == nullptr || schema->type != JsonValue::Type::String || schema->string != kReplayHeaderSchema) {
		result.error = "replay header schema must be rp-replay-header@1";
		return result;
	}
	ReplayHeader header;
	const JsonValue *seed = json_field(parsed.value, "seed");
	std::int64_t seed_value = 0;
	if (seed == nullptr || !read_int(*seed, 0, INT64_MAX, seed_value)) {
		result.error = "seed must be a non-negative integer";
		return result;
	}
	header.seed = static_cast<std::uint64_t>(seed_value);
	const JsonValue *rules = json_field(parsed.value, "rules_version");
	const JsonValue *content = json_field(parsed.value, "content_version");
	if (rules == nullptr || rules->type != JsonValue::Type::String || content == nullptr ||
			content->type != JsonValue::Type::String) {
		result.error = "rules_version and content_version must be strings";
		return result;
	}
	header.rules_version = rules->string;
	header.content_version = content->string;
	const JsonValue *hash = json_field(parsed.value, "snapshot_hash");
	if (hash == nullptr || hash->type != JsonValue::Type::String || hash->string.size() != 16) {
		result.error = "snapshot_hash must be 16 lowercase hex characters";
		return result;
	}
	header.snapshot_hash = std::stoull(hash->string, nullptr, 16);
	const JsonValue *profile = json_field(parsed.value, "profile");
	if (profile != nullptr) {
		if (profile->type != JsonValue::Type::Object) {
			result.error = "profile must be an object";
			return result;
		}
		json_dump(*profile, header.profile_json);
	}
	result.ok = true;
	result.header = std::move(header);
	return result;
}

std::string make_replay_header_line(std::uint64_t seed, std::string_view rules_version,
		std::string_view content_version, const ProfileState &snapshot) {
	ReplayHeader header;
	header.seed = seed;
	header.rules_version = std::string(rules_version);
	header.content_version = std::string(content_version);
	header.snapshot_hash = profile_snapshot_hash(snapshot);
	header.profile_json = serialize_profile(snapshot);
	return serialize_replay_header(header) + "\n";
}

} // namespace rp
