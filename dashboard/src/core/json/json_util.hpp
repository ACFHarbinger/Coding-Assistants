#pragma once

// JSON values with sorted objects and a pretty printer, plus query-string encoding.

#include <cstdint>
#include <map>
#include <string>
#include <variant>
#include <vector>

namespace rp::dashboard::json_util {

struct JsonValue;
using JsonArray = std::vector<JsonValue>;
using JsonObject = std::map<std::string, JsonValue>;

struct JsonValue {
    using Storage = std::variant<std::nullptr_t, bool, int64_t, double, std::string, JsonArray, JsonObject>;
    Storage data{nullptr};

    JsonValue() = default;
    JsonValue(std::nullptr_t) : data(nullptr) {}
    JsonValue(bool v) : data(v) {}
    JsonValue(int v) : data(static_cast<int64_t>(v)) {}
    JsonValue(int64_t v) : data(v) {}
    JsonValue(double v) : data(v) {}
    JsonValue(const char* v) : data(std::string(v ? v : "")) {}
    JsonValue(std::string v) : data(std::move(v)) {}
    JsonValue(JsonArray v) : data(std::move(v)) {}
    JsonValue(JsonObject v) : data(std::move(v)) {}

    bool is_null() const { return std::holds_alternative<std::nullptr_t>(data); }
    bool is_bool() const { return std::holds_alternative<bool>(data); }
    bool is_int() const { return std::holds_alternative<int64_t>(data); }
    bool is_number() const { return std::holds_alternative<int64_t>(data) || std::holds_alternative<double>(data); }
    bool is_string() const { return std::holds_alternative<std::string>(data); }
    bool is_array() const { return std::holds_alternative<JsonArray>(data); }
    bool is_object() const { return std::holds_alternative<JsonObject>(data); }

    bool as_bool(bool fallback = false) const;
    int64_t as_int(int64_t fallback = 0) const;
    double as_double(double fallback = 0.0) const;
    std::string as_string(const std::string& fallback = "") const;
    const JsonArray* as_array() const;
    const JsonObject* as_object() const;

    const JsonValue* find(const std::string& key) const;
};

std::string json_stringify(const JsonValue& value, bool pretty = false, int indent = 0);
bool json_parse(const std::string& text, JsonValue& out, std::string* error = nullptr);
std::string url_encode(const std::string& raw);
std::string url_decode(const std::string& raw);

}  // namespace rp::dashboard::json_util
