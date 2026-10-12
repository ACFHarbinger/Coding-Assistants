#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace rp {

/// Minimal JSON value. Object fields keep insertion order so iteration is
/// deterministic (no `unordered_map`).
struct JsonValue {
	enum class Type { Null, Bool, Number, String, Array, Object };

	Type type = Type::Null;
	bool boolean = false;
	std::int64_t number = 0;
	std::string string;
	std::vector<JsonValue> array;
	std::vector<std::pair<std::string, JsonValue>> object;
};

struct JsonParseResult {
	bool ok = false;
	std::string error;
	JsonValue value;
};

/// Parses one JSON value. Dependency-free; rejects trailing garbage.
JsonParseResult parse_json(std::string_view text);

/// Pointer to a field in an object, or nullptr. Scans in insertion order.
const JsonValue *json_field(const JsonValue &object, std::string_view key);

} // namespace rp
