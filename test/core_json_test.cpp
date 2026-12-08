// The three JSON readers and writers in core/json, under "C" and under a
// decimal-comma LC_NUMERIC. A plain program starts in the "C" locale whatever the
// environment says (Qt's application object is what applies it), so this test
// switches itself.
#include <clocale>
#include <cmath>
#include <cstring>
#include <iostream>
#include <string>

#include "dashboard/core/json/json.hpp"
#include "dashboard/core/json/json_lite.hpp"
#include "dashboard/core/json/json_util.hpp"

namespace {

int g_failures = 0;
const char* g_locale = "C";

void expect(bool ok, const char* what) {
  if (ok) return;
  std::cerr << "FAIL [LC_NUMERIC=" << g_locale << "]: " << what << "\n";
  ++g_failures;
}

bool near(double a, double b) { return std::fabs(a - b) < 1e-12; }

const char* const kBody = R"({"rate":0.5,"score":0.7546,"exp":-1.25e2,"whole":3,"list":[1.5,2]})";

void check_json_lite() {
  namespace json_lite = rp::dashboard::json_lite;
  json_lite::Value v;
  expect(json_lite::parse(kBody, v), "json_lite parses fractions");
  const auto* rate = v.find("rate");
  const auto* score = v.find("score");
  const auto* exp = v.find("exp");
  const auto* list = v.find("list");
  expect(rate && near(rate->double_val, 0.5), "json_lite 0.5");
  expect(score && near(score->double_val, 0.7546), "json_lite 0.7546");
  expect(exp && near(exp->double_val, -125.0), "json_lite exponent");
  expect(v.int_or("whole") == 3, "json_lite integer");
  expect(list && list->arr_val.size() == 2 && near(list->arr_val[0].double_val, 1.5), "json_lite array");
  expect(!json_lite::parse("{\"a\":0,5}", v), "json_lite rejects a decimal comma");
  expect(json_lite::dump(json_lite::Value::number(0.7546)) == "0.7546", "json_lite writes a point");
}

void check_json() {
  namespace json = rp::dashboard::json;
  json::JsonValue v;
  expect(json::json_parse(kBody, v), "json parses fractions");
  expect(near(v.at("rate").as_number(), 0.5), "json 0.5");
  expect(near(v.at("score").as_number(), 0.7546), "json 0.7546");
  expect(near(v.at("exp").as_number(), -125.0), "json exponent");
  expect(v.at("whole").as_int() == 3, "json integer");
  expect(v.at("list").array.size() == 2 && near(v.at("list").array[0].as_number(), 1.5), "json array");
  expect(!json::json_parse("{\"a\":0,5}", v), "json rejects a decimal comma");
  expect(json::json_stringify(json::JsonValue::make_number(0.5)) == "0.5", "json writes a point");
  expect(json::json_stringify(json::JsonValue::make_number(0.7546)) == "0.75460000000000005",
         "json writes 17 significant digits");
  expect(json::json_stringify(json::JsonValue::make_number(3.0)) == "3", "json writes a whole number");
}

void check_json_util() {
  namespace json_util = rp::dashboard::json_util;
  json_util::JsonValue v;
  expect(json_util::json_parse(kBody, v), "json_util parses fractions");
  const auto* rate = v.find("rate");
  const auto* score = v.find("score");
  const auto* exp = v.find("exp");
  expect(rate && near(rate->as_double(), 0.5), "json_util 0.5");
  expect(score && near(score->as_double(), 0.7546), "json_util 0.7546");
  expect(exp && near(exp->as_double(), -125.0), "json_util exponent");
  expect(!json_util::json_parse("{\"a\":0,5}", v), "json_util rejects a decimal comma");
  expect(json_util::json_stringify(json_util::JsonValue(0.7546)) == "0.7546", "json_util writes a point");
}

void check_all() {
  check_json_lite();
  check_json();
  check_json_util();
}

bool use_comma_locale() {
  for (const char* name : {"pt_PT.UTF-8", "de_DE.UTF-8", "fr_FR.UTF-8", "es_ES.UTF-8"}) {
    if (std::setlocale(LC_NUMERIC, name) && std::strcmp(std::localeconv()->decimal_point, ",") == 0) {
      g_locale = name;
      return true;
    }
  }
  return false;
}

}  // namespace

int main() {
  check_all();
  if (g_failures) return 1;
  if (!use_comma_locale()) {
    std::cout << "SKIP: no decimal-comma locale installed\n";
    return 77;
  }
  check_all();
  if (g_failures) return 1;
  std::cout << "core_json_tests OK under \"C\" and " << g_locale << "\n";
  return 0;
}
