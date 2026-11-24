#include "rules_core/profile.hpp"
#include "rules_core/rules_state.hpp"

#include <cstdio>
#include <string>

namespace {

int g_failures = 0;

void check(bool condition, const char *expression, int line) {
	if (!condition) {
		std::fprintf(stderr, "FAIL profile_test.cpp:%d %s\n", line, expression);
		g_failures += 1;
	}
}

#define CHECK(condition) check((condition), #condition, __LINE__)

void test_profile_round_trip() {
	rp::ProfileState profile;
	profile.relationships["charlotte"] = 7;
	profile.relationships["veil"] = 0;
	profile.meta_unlocks = {"billet_bed", "charlotte_unlock"};
	profile.points = 120;
	profile.wins = 3;
	const std::string json = rp::serialize_profile(profile);
	const rp::ProfileParseResult parsed = rp::parse_profile(json);
	CHECK(parsed.ok);
	if (!parsed.ok) {
		std::fprintf(stderr, "parse error: %s\n", parsed.error.c_str());
		return;
	}
	CHECK(parsed.profile.schema_version == 1);
	CHECK(parsed.profile.relationships == profile.relationships);
	CHECK(parsed.profile.meta_unlocks == profile.meta_unlocks);
	CHECK(parsed.profile.points == 120);
	CHECK(parsed.profile.wins == 3);
	// Deterministic: same state, same bytes; unlock order does not matter.
	std::swap(profile.meta_unlocks[0], profile.meta_unlocks[1]);
	CHECK(rp::serialize_profile(profile) == json);
}

void test_profile_rejects_bad_input() {
	CHECK(!rp::parse_profile("{").ok);
	CHECK(!rp::parse_profile("[]").ok);
	CHECK(!rp::parse_profile("{\"schema\":\"rp-profile@2\"}").ok);
	CHECK(!rp::parse_profile("{\"schema\":\"rp-profile@1\",\"schema_version\":2,\"relationships\":{},\"meta_unlocks\":[],\"points\":0,\"wins\":0}").ok);
	CHECK(!rp::parse_profile("{\"schema\":\"rp-profile@1\",\"schema_version\":1,\"relationships\":{\"a\":\"x\"},\"meta_unlocks\":[],\"points\":0,\"wins\":0}").ok);
	CHECK(!rp::parse_profile("{\"schema\":\"rp-profile@1\",\"schema_version\":1,\"relationships\":{},\"meta_unlocks\":[],\"points\":-1,\"wins\":0}").ok);
}

void test_snapshot_hash_is_stable_and_sensitive() {
	rp::ProfileState a;
	rp::ProfileState b;
	CHECK(rp::profile_snapshot_hash(a) == rp::profile_snapshot_hash(rp::default_profile()));
	CHECK(rp::profile_snapshot_hash(a) == rp::profile_snapshot_hash(b));
	b.points = 1;
	CHECK(rp::profile_snapshot_hash(a) != rp::profile_snapshot_hash(b));
	b.points = 0;
	b.relationships["charlotte"] = 1;
	CHECK(rp::profile_snapshot_hash(a) != rp::profile_snapshot_hash(b));
	// Hash matches the FNV-1a of the canonical serialization.
	CHECK(rp::profile_snapshot_hash(b) == rp::fnv1a64(rp::serialize_profile(b)));
}

void test_replay_header_round_trip() {
	rp::ProfileState snapshot;
	snapshot.relationships["charlotte"] = 4;
	snapshot.meta_unlocks = {"annex"};
	snapshot.wins = 2;
	const std::string line = rp::make_replay_header_line(42, rp::kVersion, "0123456789abcdef", snapshot);
	CHECK(!line.empty() && line.back() == '\n');
	const rp::ReplayHeaderParseResult parsed = rp::parse_replay_header(line.substr(0, line.size() - 1));
	CHECK(parsed.ok);
	if (!parsed.ok) {
		std::fprintf(stderr, "header parse error: %s\n", parsed.error.c_str());
		return;
	}
	CHECK(parsed.header.seed == 42);
	CHECK(parsed.header.rules_version == rp::kVersion);
	CHECK(parsed.header.content_version == "0123456789abcdef");
	CHECK(parsed.header.snapshot_hash == rp::profile_snapshot_hash(snapshot));
	// The embedded frozen snapshot parses as a profile and hashes identically.
	const rp::ProfileParseResult inner = rp::parse_profile(parsed.header.profile_json);
	CHECK(inner.ok);
	CHECK(inner.ok && rp::profile_snapshot_hash(inner.profile) == parsed.header.snapshot_hash);
	// Round-trips byte-identically.
	CHECK(rp::serialize_replay_header(parsed.header) == line.substr(0, line.size() - 1));
}

void test_replay_header_rejects_bad_input() {
	CHECK(!rp::parse_replay_header("{\"schema\":\"nope\"}").ok);
	CHECK(!rp::parse_replay_header("{\"schema\":\"rp-replay-header@1\",\"seed\":-1,\"rules_version\":\"0.2.0\",\"content_version\":\"x\",\"snapshot_hash\":\"0000000000000000\"}").ok);
	CHECK(!rp::parse_replay_header("{\"schema\":\"rp-replay-header@1\",\"seed\":1,\"rules_version\":\"0.2.0\",\"content_version\":\"x\",\"snapshot_hash\":\"zz\"}").ok);
}

} // namespace

int main() {
	test_profile_round_trip();
	test_profile_rejects_bad_input();
	test_snapshot_hash_is_stable_and_sensitive();
	test_replay_header_round_trip();
	test_replay_header_rejects_bad_input();
	if (g_failures != 0) {
		std::fprintf(stderr, "profile_test: %d failures\n", g_failures);
		return 1;
	}
	std::printf("profile_test: OK\n");
	return 0;
}
