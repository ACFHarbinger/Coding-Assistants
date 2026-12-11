// Qt-free ctest for the Economy screen core (#230).

#include <cstdlib>
#include <iostream>
#include <string>

#include "screens/economy/economy_model.hpp"
#include "core/json/json_lite.hpp"

using namespace rp::dashboard::economy;
using rp::dashboard::json_lite::Value;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main() {
  const std::string body = R"({
    "disclaimer": "not a Steamworks report",
    "gross_cents": 12345, "cost_cents": 500, "net_cents": 11845,
    "by_sku": [{"sku": "base", "gross_cents": 12345, "cost_cents": 500, "units": 3}],
    "entries": [{"id": "e1", "sku": "base", "kind": "sale", "date": "2026-11-06",
                 "units": 1, "price_cents": 4115, "note": "launch"}]
  })";
  Value root;
  expect(rp::dashboard::json_lite::parse(body, root), "parse body");
  Ledger l;
  expect(parse_ledger(root, l), "parse ledger");
  expect(l.gross_cents == 12345 && l.net_cents == 11845, "totals");
  expect(l.by_sku.size() == 1 && l.by_sku[0].sku == "base", "by_sku");
  expect(l.entries.size() == 1 && l.entries[0].price_cents == 4115, "entries");
  expect(money(12345) == "$123.45", "money positive");
  expect(money(-50) == "-$0.50", "money negative");
  expect(money(0) == "$0.00", "money zero");
  expect(dollars_to_cents("12.50") == 1250, "dollars to cents");
  expect(dollars_to_cents("0.01") == 1, "dollars rounding");
  expect(dollars_to_cents("abc") == 0, "dollars invalid");
  const auto payload = build_entry_payload("ao_dlc", "cost", "2026-11-25", 2, "9.99", "fee");
  expect(payload.string_or("sku") == "ao_dlc" && payload.int_or("units") == 2, "payload fields");
  expect(payload.int_or("price_cents") == 999, "payload cents");
  expect(payload.string_or("note") == "fee", "payload note");
  expect(!parse_ledger(Value::array(), l), "reject non-object");
  std::cout << "economy_core_test OK\n";
  return 0;
}
