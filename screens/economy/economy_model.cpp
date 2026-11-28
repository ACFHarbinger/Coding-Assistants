#include "economy_model.hpp"

#include <cstdio>
#include <cstdlib>

namespace rp::dashboard::economy {

bool parse_ledger(const json_lite::Value& root, Ledger& out) {
  if (!root.is_object()) return false;
  out = Ledger{};
  out.disclaimer = root.string_or("disclaimer");
  out.gross_cents = root.int_or("gross_cents");
  out.cost_cents = root.int_or("cost_cents");
  out.net_cents = root.int_or("net_cents");
  if (const auto* by = root.find("by_sku")) {
    if (by->is_array()) {
      for (const auto& r : by->arr_val) {
        out.by_sku.push_back({r.string_or("sku"), r.int_or("gross_cents"),
                              r.int_or("cost_cents"), r.int_or("units")});
      }
    }
  }
  if (const auto* entries = root.find("entries")) {
    if (entries->is_array()) {
      for (const auto& e : entries->arr_val) {
        out.entries.push_back({e.string_or("id"), e.string_or("sku"), e.string_or("kind"),
                               e.string_or("date"), e.int_or("units"),
                               e.int_or("price_cents"), e.string_or("note")});
      }
    }
  }
  return true;
}

std::string money(int64_t cents) {
  const int64_t abs_c = cents < 0 ? -cents : cents;
  char buf[40];
  std::snprintf(buf, sizeof(buf), "%s$%lld.%02lld", cents < 0 ? "-" : "",
                static_cast<long long>(abs_c / 100), static_cast<long long>(abs_c % 100));
  return buf;
}

int64_t dollars_to_cents(const std::string& dollars) {
  char* end = nullptr;
  const double d = std::strtod(dollars.c_str(), &end);
  if (end == dollars.c_str()) return 0;
  double cents = d * 100.0;
  return static_cast<int64_t>(cents < 0 ? cents - 0.5 : cents + 0.5);
}

json_lite::Value build_entry_payload(const std::string& sku,
                                     const std::string& kind,
                                     const std::string& date,
                                     int64_t units,
                                     const std::string& dollars,
                                     const std::string& note) {
  return json_lite::Value::object({
      {"sku", json_lite::Value::string(sku)},
      {"kind", json_lite::Value::string(kind)},
      {"date", json_lite::Value::string(date)},
      {"units", json_lite::Value::integer(units)},
      {"price_cents", json_lite::Value::integer(dollars_to_cents(dollars))},
      {"note", json_lite::Value::string(note)},
  });
}

}  // namespace rp::dashboard::economy
