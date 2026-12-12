#pragma once

// The browser pane's URL rules (src-tauri/src/browser_pane.rs, React browserUrl.ts). Qt-free.
// Only public https pages open: no credentials, no localhost, no loopback, private,
// link-local, multicast, broadcast, documentation or unspecified address, no IPv4-mapped
// IPv6. The pane checks every main-frame navigation, not only the typed address, and denies
// new windows, as the Tauri child webview did.
//
// The host is read the WHATWG way the Rust `url` crate reads it (case, percent escapes,
// trailing dot, IPv4 in hex, octal or fewer than four parts), so "https://0x7f.1/" is still
// loopback. Non-ASCII hosts are refused here; the url crate would convert them to punycode.
//
// dashboard/src/core/url_policy.hpp is the control-URL policy (loopback only) and has no rule
// for web pages. It is pinned Rogue Play code (verbatim in dashboard/UPSTREAM.md, changed only
// by re-pinning), so the browser pane's rule lives here, in this screen, and not there.

#include <functional>
#include <optional>
#include <string>

namespace rp::dashboard::ca_terminals {

inline constexpr const char* kBrowserPaneUrlError = "browser pane only opens public https pages";
inline constexpr const char* kWebHarnessUrlError = "web harness pane only opens the local dsh page";
inline constexpr const char* kDeepSeekGuiHome = "https://chat.deepseek.com/";

struct ParsedUrl {
  std::string scheme;    // lowercase
  bool has_credentials = false;
  std::string host;      // lowercase, percent-decoded; IPv6 keeps its brackets; IPv4 dotted
  bool host_is_ipv4 = false;
  bool host_is_ipv6 = false;
  unsigned char ipv4[4] = {0, 0, 0, 0};
  unsigned char ipv6[16] = {};
};

// Parses an absolute URL far enough for the rules; nullopt when it is not one.
std::optional<ParsedUrl> parse_url(const std::string& raw);

// browser_pane.rs navigation_allowed / host_blocked.
bool host_blocked(const ParsedUrl& url);
bool navigation_allowed(const ParsedUrl& url);
bool navigation_allowed(const std::string& url);

// browser_pane.rs parse_browser_url: nullopt when allowed, else kBrowserPaneUrlError.
std::optional<std::string> browser_url_error(const std::string& raw);

// browser_pane.rs pane_label: "deepseek-gui-<leaf id>", or the refusal for an id that is
// empty, longer than 64 bytes or not ASCII letters, digits, '-' and '_'.
std::optional<std::string> pane_label_error(const std::string& leaf_id);

// What a browser pane may open. Rust has two checks: parse_browser_url for an address the
// user types or the grid opens (trimmed, at most 2048 bytes), and the webview's on_navigation
// guard, navigation_allowed, for every navigation the page starts (links, redirects), which
// has no length cap: a long OAuth redirect must pass. The default is the Rust rule; the
// screenshot program and the browser test install one that allows exactly their local page.
struct BrowserUrlPolicy {
  // nullopt when the address may be opened, else the refusal text.
  std::function<std::optional<std::string>(const std::string& url)> open;
  // true when a page-started main-frame navigation may proceed.
  std::function<bool(const std::string& url)> follow;
  explicit operator bool() const { return open && follow; }
};
BrowserUrlPolicy default_browser_policy();
// Loopback http(s) only, for the official dsh web app. Rejects credentials and non-loopback hosts.
BrowserUrlPolicy web_harness_policy();
// The page guard's answer: nullopt when `policy.follow` allows the URL, else the policy's refusal.
std::optional<std::string> page_navigation_error(const BrowserUrlPolicy& policy, const std::string& url);

}  // namespace rp::dashboard::ca_terminals
