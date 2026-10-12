#include "rules_core/json.hpp"

namespace rp {
namespace {

class Parser {
public:
	explicit Parser(std::string_view text) : src_(text) {}

	JsonParseResult run() {
		JsonParseResult result;
		skip_ws();
		if (i_ >= src_.size()) {
			result.error = "empty JSON";
			return result;
		}
		if (!parse_value(result.value, 0)) {
			result.error = error_;
			return result;
		}
		skip_ws();
		if (i_ != src_.size()) {
			result.error = "trailing garbage after JSON value";
			return result;
		}
		result.ok = true;
		return result;
	}

private:
	std::string_view src_;
	std::size_t i_ = 0;
	std::string error_;

	void fail(const char *msg) {
		if (error_.empty()) {
			error_ = msg;
		}
	}

	void skip_ws() {
		while (i_ < src_.size()) {
			const char c = src_[i_];
			if (c != ' ' && c != '\t' && c != '\n' && c != '\r') {
				break;
			}
			++i_;
		}
	}

	bool peek(char c) const { return i_ < src_.size() && src_[i_] == c; }

	bool consume(char c) {
		if (!peek(c)) {
			return false;
		}
		++i_;
		return true;
	}

	bool parse_value(JsonValue &out, int depth) {
		if (depth > 32) {
			fail("JSON nesting too deep");
			return false;
		}
		skip_ws();
		if (i_ >= src_.size()) {
			fail("unexpected end of JSON");
			return false;
		}
		const char c = src_[i_];
		if (c == '{') {
			return parse_object(out, depth);
		}
		if (c == '[') {
			return parse_array(out, depth);
		}
		if (c == '"') {
			return parse_string(out);
		}
		if (c == '-' || (c >= '0' && c <= '9')) {
			return parse_number(out);
		}
		if (c == 't' || c == 'f') {
			return parse_bool(out);
		}
		if (c == 'n') {
			return parse_null(out);
		}
		fail("unexpected character in JSON");
		return false;
	}

	bool parse_object(JsonValue &out, int depth) {
		++i_;
		out.type = JsonValue::Type::Object;
		skip_ws();
		if (consume('}')) {
			return true;
		}
		for (;;) {
			skip_ws();
			JsonValue key;
			if (!parse_string(key)) {
				fail("object key must be a string");
				return false;
			}
			skip_ws();
			if (!consume(':')) {
				fail("expected ':' after object key");
				return false;
			}
			JsonValue value;
			if (!parse_value(value, depth + 1)) {
				return false;
			}
			out.object.emplace_back(std::move(key.string), std::move(value));
			skip_ws();
			if (consume('}')) {
				return true;
			}
			if (!consume(',')) {
				fail("expected ',' or '}' in object");
				return false;
			}
		}
	}

	bool parse_array(JsonValue &out, int depth) {
		++i_;
		out.type = JsonValue::Type::Array;
		skip_ws();
		if (consume(']')) {
			return true;
		}
		for (;;) {
			JsonValue value;
			if (!parse_value(value, depth + 1)) {
				return false;
			}
			out.array.push_back(std::move(value));
			skip_ws();
			if (consume(']')) {
				return true;
			}
			if (!consume(',')) {
				fail("expected ',' or ']' in array");
				return false;
			}
		}
	}

	bool parse_string(JsonValue &out) {
		if (!consume('"')) {
			fail("expected string");
			return false;
		}
		out.type = JsonValue::Type::String;
		std::string s;
		while (i_ < src_.size()) {
			const char c = src_[i_];
			++i_;
			if (c == '"') {
				out.string = std::move(s);
				return true;
			}
			if (c == '\\') {
				if (i_ >= src_.size()) {
					fail("unterminated string escape");
					return false;
				}
				const char e = src_[i_];
				++i_;
				switch (e) {
				case '"':
				case '\\':
				case '/':
					s.push_back(e);
					break;
				case 'b':
					s.push_back('\b');
					break;
				case 'f':
					s.push_back('\f');
					break;
				case 'n':
					s.push_back('\n');
					break;
				case 'r':
					s.push_back('\r');
					break;
				case 't':
					s.push_back('\t');
					break;
				default:
					fail("unsupported string escape");
					return false;
				}
				continue;
			}
			if (static_cast<unsigned char>(c) < 0x20) {
				fail("unescaped control character in string");
				return false;
			}
			s.push_back(c);
		}
		fail("unterminated string");
		return false;
	}

	bool parse_number(JsonValue &out) {
		const std::size_t start = i_;
		if (consume('-')) {
			if (i_ >= src_.size() || src_[i_] < '0' || src_[i_] > '9') {
				fail("invalid number");
				return false;
			}
		}
		if (peek('0')) {
			++i_;
		} else if (i_ < src_.size() && src_[i_] >= '1' && src_[i_] <= '9') {
			while (i_ < src_.size() && src_[i_] >= '0' && src_[i_] <= '9') {
				++i_;
			}
		} else {
			fail("invalid number");
			return false;
		}
		if (peek('.')) {
			fail("JSON floats are not supported");
			return false;
		}
		if (i_ < src_.size() && (src_[i_] == 'e' || src_[i_] == 'E')) {
			fail("JSON exponents are not supported");
			return false;
		}
		out.type = JsonValue::Type::Number;
		try {
			out.number = std::stoll(std::string(src_.substr(start, i_ - start)));
		} catch (...) {
			fail("integer out of range");
			return false;
		}
		return true;
	}

	bool parse_bool(JsonValue &out) {
		if (src_.substr(i_, 4) == "true") {
			i_ += 4;
			out.type = JsonValue::Type::Bool;
			out.boolean = true;
			return true;
		}
		if (src_.substr(i_, 5) == "false") {
			i_ += 5;
			out.type = JsonValue::Type::Bool;
			out.boolean = false;
			return true;
		}
		fail("invalid boolean");
		return false;
	}

	bool parse_null(JsonValue &out) {
		if (src_.substr(i_, 4) == "null") {
			i_ += 4;
			out.type = JsonValue::Type::Null;
			return true;
		}
		fail("invalid null");
		return false;
	}
};

} // namespace

JsonParseResult parse_json(std::string_view text) {
	Parser parser(text);
	return parser.run();
}

const JsonValue *json_field(const JsonValue &object, std::string_view key) {
	if (object.type != JsonValue::Type::Object) {
		return nullptr;
	}
	for (const auto &field : object.object) {
		if (field.first == key) {
			return &field.second;
		}
	}
	return nullptr;
}

} // namespace rp
