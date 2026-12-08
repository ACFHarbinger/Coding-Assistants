#include "json_util.hpp"

#include <cctype>
#include <charconv>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <iomanip>
#include <locale>
#include <sstream>

namespace rp::dashboard::json_util {

bool JsonValue::as_bool(bool fallback) const {
    if (auto* b = std::get_if<bool>(&data)) return *b;
    return fallback;
}

int64_t JsonValue::as_int(int64_t fallback) const {
    if (auto* i = std::get_if<int64_t>(&data)) return *i;
    if (auto* d = std::get_if<double>(&data)) {
        if (std::isfinite(*d)) return static_cast<int64_t>(std::llround(*d));
    }
    return fallback;
}

double JsonValue::as_double(double fallback) const {
    if (auto* d = std::get_if<double>(&data)) return *d;
    if (auto* i = std::get_if<int64_t>(&data)) return static_cast<double>(*i);
    return fallback;
}

std::string JsonValue::as_string(const std::string& fallback) const {
    if (auto* s = std::get_if<std::string>(&data)) return *s;
    return fallback;
}

const JsonArray* JsonValue::as_array() const {
    return std::get_if<JsonArray>(&data);
}

const JsonObject* JsonValue::as_object() const {
    return std::get_if<JsonObject>(&data);
}

const JsonValue* JsonValue::find(const std::string& key) const {
    const auto* obj = as_object();
    if (!obj) return nullptr;
    auto it = obj->find(key);
    return it == obj->end() ? nullptr : &it->second;
}

namespace {

void append_escaped(std::string& out, const std::string& s) {
    out.push_back('"');
    for (unsigned char c : s) {
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\b': out += "\\b"; break;
            case '\f': out += "\\f"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (c < 0x20) {
                    char buf[8];
                    std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned>(c));
                    out += buf;
                } else {
                    out.push_back(static_cast<char>(c));
                }
                break;
        }
    }
    out.push_back('"');
}

void write_json(std::string& out, const JsonValue& v, bool pretty, int indent) {
    if (v.is_null()) {
        out += "null";
        return;
    }
    if (auto* b = std::get_if<bool>(&v.data)) {
        out += (*b ? "true" : "false");
        return;
    }
    if (auto* i = std::get_if<int64_t>(&v.data)) {
        out += std::to_string(*i);
        return;
    }
    if (auto* d = std::get_if<double>(&v.data)) {
        if (!std::isfinite(*d)) {
            out += "null";
            return;
        }
        std::ostringstream oss;
        oss.imbue(std::locale::classic());
        oss << std::setprecision(15) << *d;
        out += oss.str();
        return;
    }
    if (auto* s = std::get_if<std::string>(&v.data)) {
        append_escaped(out, *s);
        return;
    }
    if (auto* arr = std::get_if<JsonArray>(&v.data)) {
        out.push_back('[');
        for (size_t i = 0; i < arr->size(); ++i) {
            if (i > 0) out.push_back(',');
            if (pretty) {
                out.push_back('\n');
                out.append(static_cast<size_t>(indent + 2), ' ');
            }
            write_json(out, (*arr)[i], pretty, indent + 2);
        }
        if (pretty && !arr->empty()) {
            out.push_back('\n');
            out.append(static_cast<size_t>(indent), ' ');
        }
        out.push_back(']');
        return;
    }
    if (auto* obj = std::get_if<JsonObject>(&v.data)) {
        out.push_back('{');
        size_t idx = 0;
        for (const auto& [k, val] : *obj) {
            if (idx++ > 0) out.push_back(',');
            if (pretty) {
                out.push_back('\n');
                out.append(static_cast<size_t>(indent + 2), ' ');
            }
            append_escaped(out, k);
            out += (pretty ? ": " : ":");
            write_json(out, val, pretty, indent + 2);
        }
        if (pretty && !obj->empty()) {
            out.push_back('\n');
            out.append(static_cast<size_t>(indent), ' ');
        }
        out.push_back('}');
    }
}

class Parser {
  public:
    explicit Parser(const std::string& src) : s_(src) {}

    bool parse(JsonValue& out, std::string* err) {
        skip_ws();
        if (!parse_value(out)) {
            if (err) *err = error_;
            return false;
        }
        skip_ws();
        if (pos_ != s_.size()) {
            if (err) *err = "trailing characters after JSON value";
            return false;
        }
        return true;
    }

  private:
    const std::string& s_;
    size_t pos_{0};
    std::string error_;

    void skip_ws() {
        while (pos_ < s_.size() && (s_[pos_] == ' ' || s_[pos_] == '\t' || s_[pos_] == '\n' || s_[pos_] == '\r')) {
            ++pos_;
        }
    }

    bool fail(const std::string& msg) {
        if (error_.empty()) error_ = msg;
        return false;
    }

    bool parse_value(JsonValue& out) {
        skip_ws();
        if (pos_ >= s_.size()) return fail("unexpected end of JSON");
        char c = s_[pos_];
        if (c == 'n') return parse_literal("null", JsonValue(nullptr), out);
        if (c == 't') return parse_literal("true", JsonValue(true), out);
        if (c == 'f') return parse_literal("false", JsonValue(false), out);
        if (c == '"') {
            std::string str;
            if (!parse_string(str)) return false;
            out = JsonValue(std::move(str));
            return true;
        }
        if (c == '[') return parse_array(out);
        if (c == '{') return parse_object(out);
        if (c == '-' || (c >= '0' && c <= '9')) return parse_number(out);
        return fail("unexpected token in JSON");
    }

    bool parse_literal(const char* lit, JsonValue val, JsonValue& out) {
        size_t n = std::char_traits<char>::length(lit);
        if (s_.compare(pos_, n, lit) != 0) return fail("invalid literal");
        pos_ += n;
        out = std::move(val);
        return true;
    }

    static void append_utf8(std::string& dst, uint32_t cp) {
        if (cp <= 0x7F) {
            dst.push_back(static_cast<char>(cp));
        } else if (cp <= 0x7FF) {
            dst.push_back(static_cast<char>(0xC0 | ((cp >> 6) & 0x1F)));
            dst.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        } else if (cp <= 0xFFFF) {
            dst.push_back(static_cast<char>(0xE0 | ((cp >> 12) & 0x0F)));
            dst.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
            dst.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        } else {
            dst.push_back(static_cast<char>(0xF0 | ((cp >> 18) & 0x07)));
            dst.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
            dst.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
            dst.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
        }
    }

    bool parse_hex4(uint32_t& out) {
        if (pos_ + 4 > s_.size()) return fail("truncated unicode escape");
        uint32_t v = 0;
        for (int i = 0; i < 4; ++i) {
            char c = s_[pos_++];
            v <<= 4;
            if (c >= '0' && c <= '9') v |= static_cast<uint32_t>(c - '0');
            else if (c >= 'a' && c <= 'f') v |= static_cast<uint32_t>(10 + c - 'a');
            else if (c >= 'A' && c <= 'F') v |= static_cast<uint32_t>(10 + c - 'A');
            else return fail("invalid hex digit in unicode escape");
        }
        out = v;
        return true;
    }

    bool parse_string(std::string& out) {
        if (pos_ >= s_.size() || s_[pos_] != '"') return fail("expected '\"'");
        ++pos_;
        out.clear();
        while (pos_ < s_.size()) {
            char c = s_[pos_++];
            if (c == '"') return true;
            if (c == '\\') {
                if (pos_ >= s_.size()) return fail("unterminated escape");
                char e = s_[pos_++];
                switch (e) {
                    case '"': out.push_back('"'); break;
                    case '\\': out.push_back('\\'); break;
                    case '/': out.push_back('/'); break;
                    case 'b': out.push_back('\b'); break;
                    case 'f': out.push_back('\f'); break;
                    case 'n': out.push_back('\n'); break;
                    case 'r': out.push_back('\r'); break;
                    case 't': out.push_back('\t'); break;
                    case 'u': {
                        uint32_t cp = 0;
                        if (!parse_hex4(cp)) return false;
                        if (cp >= 0xD800 && cp <= 0xDBFF && pos_ + 2 <= s_.size() &&
                            s_[pos_] == '\\' && s_[pos_ + 1] == 'u') {
                            pos_ += 2;
                            uint32_t low = 0;
                            if (!parse_hex4(low)) return false;
                            if (low >= 0xDC00 && low <= 0xDFFF) {
                                cp = 0x10000 + (((cp - 0xD800) << 10) | (low - 0xDC00));
                            }
                        }
                        append_utf8(out, cp);
                        break;
                    }
                    default:
                        return fail("invalid escape character");
                }
            } else {
                out.push_back(c);
            }
        }
        return fail("unterminated string");
    }

    bool parse_number(JsonValue& out) {
        size_t start = pos_;
        bool is_float = false;
        if (s_[pos_] == '-') ++pos_;
        if (pos_ >= s_.size() || !std::isdigit(static_cast<unsigned char>(s_[pos_]))) {
            return fail("invalid number");
        }
        while (pos_ < s_.size() && std::isdigit(static_cast<unsigned char>(s_[pos_]))) ++pos_;
        if (pos_ < s_.size() && s_[pos_] == '.') {
            is_float = true;
            ++pos_;
            if (pos_ >= s_.size() || !std::isdigit(static_cast<unsigned char>(s_[pos_]))) {
                return fail("invalid fractional number");
            }
            while (pos_ < s_.size() && std::isdigit(static_cast<unsigned char>(s_[pos_]))) ++pos_;
        }
        if (pos_ < s_.size() && (s_[pos_] == 'e' || s_[pos_] == 'E')) {
            is_float = true;
            ++pos_;
            if (pos_ < s_.size() && (s_[pos_] == '+' || s_[pos_] == '-')) ++pos_;
            if (pos_ >= s_.size() || !std::isdigit(static_cast<unsigned char>(s_[pos_]))) {
                return fail("invalid exponent");
            }
            while (pos_ < s_.size() && std::isdigit(static_cast<unsigned char>(s_[pos_]))) ++pos_;
        }
        std::string token = s_.substr(start, pos_ - start);
        if (!is_float) {
            char* endptr = nullptr;
            long long v = std::strtoll(token.c_str(), &endptr, 10);
            if (endptr && *endptr == '\0') {
                out = JsonValue(static_cast<int64_t>(v));
                return true;
            }
        }
        double d = 0.0;
        const auto res = std::from_chars(token.data(), token.data() + token.size(), d);
        if (res.ec != std::errc{} || res.ptr != token.data() + token.size() || !std::isfinite(d)) {
            return fail("number out of range");
        }
        out = JsonValue(d);
        return true;
    }

    bool parse_array(JsonValue& out) {
        ++pos_;  // '['
        JsonArray arr;
        skip_ws();
        if (pos_ < s_.size() && s_[pos_] == ']') {
            ++pos_;
            out = JsonValue(std::move(arr));
            return true;
        }
        while (pos_ < s_.size()) {
            JsonValue elem;
            if (!parse_value(elem)) return false;
            arr.push_back(std::move(elem));
            skip_ws();
            if (pos_ < s_.size() && s_[pos_] == ',') {
                ++pos_;
                continue;
            }
            if (pos_ < s_.size() && s_[pos_] == ']') {
                ++pos_;
                out = JsonValue(std::move(arr));
                return true;
            }
            return fail("expected ',' or ']' in array");
        }
        return fail("unterminated array");
    }

    bool parse_object(JsonValue& out) {
        ++pos_;  // '{'
        JsonObject obj;
        skip_ws();
        if (pos_ < s_.size() && s_[pos_] == '}') {
            ++pos_;
            out = JsonValue(std::move(obj));
            return true;
        }
        while (pos_ < s_.size()) {
            skip_ws();
            std::string key;
            if (!parse_string(key)) return false;
            skip_ws();
            if (pos_ >= s_.size() || s_[pos_] != ':') return fail("expected ':' after object key");
            ++pos_;
            JsonValue val;
            if (!parse_value(val)) return false;
            obj[std::move(key)] = std::move(val);
            skip_ws();
            if (pos_ < s_.size() && s_[pos_] == ',') {
                ++pos_;
                continue;
            }
            if (pos_ < s_.size() && s_[pos_] == '}') {
                ++pos_;
                out = JsonValue(std::move(obj));
                return true;
            }
            return fail("expected ',' or '}' in object");
        }
        return fail("unterminated object");
    }
};

}  // namespace

std::string json_stringify(const JsonValue& value, bool pretty, int indent) {
    std::string out;
    write_json(out, value, pretty, indent);
    return out;
}

bool json_parse(const std::string& text, JsonValue& out, std::string* error) {
    Parser p(text);
    return p.parse(out, error);
}

std::string url_encode(const std::string& raw) {
    static const char* kHex = "0123456789ABCDEF";
    std::string out;
    out.reserve(raw.size() * 2);
    for (unsigned char c : raw) {
        if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ||
            c == '-' || c == '_' || c == '.' || c == '~') {
            out.push_back(static_cast<char>(c));
        } else {
            out.push_back('%');
            out.push_back(kHex[(c >> 4) & 0x0F]);
            out.push_back(kHex[c & 0x0F]);
        }
    }
    return out;
}

std::string url_decode(const std::string& raw) {
    auto hex_val = [](char c) -> int {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return 10 + (c - 'a');
        if (c >= 'A' && c <= 'F') return 10 + (c - 'A');
        return -1;
    };
    std::string out;
    out.reserve(raw.size());
    for (size_t i = 0; i < raw.size(); ++i) {
        if (raw[i] == '%' && i + 2 < raw.size()) {
            int hi = hex_val(raw[i + 1]);
            int lo = hex_val(raw[i + 2]);
            if (hi >= 0 && lo >= 0) {
                out.push_back(static_cast<char>((hi << 4) | lo));
                i += 2;
                continue;
            }
        } else if (raw[i] == '+') {
            out.push_back(' ');
            continue;
        }
        out.push_back(raw[i]);
    }
    return out;
}

}  // namespace rp::dashboard::json_util
