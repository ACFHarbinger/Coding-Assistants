#pragma once

// Qt-free core for the native Economy screen (#230), ported from
// dashboard/src/screens/Economy.tsx: GET /economy ledger parsing, money
// formatting, and POST /economy/entries payload building.

#include <cstdint>
#include <string>
#include <vector>

#include "dashboard/core/json/json_lite.hpp"

namespace rp::dashboard::economy {

struct SkuRow {
  std::string sku;
  int64_t gross_cents = 0;
  int64_t cost_cents = 0;
  int64_t units = 0;
};

struct Entry {
  std::string id;
  std::string sku;
  std::string kind;
  std::string date;
  int64_t units = 0;
  int64_t price_cents = 0;
  std::string note;
};

struct Ledger {
  std::string disclaimer;
  int64_t gross_cents = 0;
  int64_t cost_cents = 0;
  int64_t net_cents = 0;
  std::vector<SkuRow> by_sku;
  std::vector<Entry> entries;
};

bool parse_ledger(const json_lite::Value& root, Ledger& out);

// "$12.34"; negative amounts keep the sign ("-$1.00").
std::string money(int64_t cents);

// POST /economy/entries payload. `dollars` is a decimal string like "12.50";
// price_cents = round(dollars * 100). Invalid dollars -> 0 cents.
json_lite::Value build_entry_payload(const std::string& sku,
                                     const std::string& kind,
                                     const std::string& date,
                                     int64_t units,
                                     const std::string& dollars,
                                     const std::string& note);

int64_t dollars_to_cents(const std::string& dollars);

}  // namespace rp::dashboard::economy
