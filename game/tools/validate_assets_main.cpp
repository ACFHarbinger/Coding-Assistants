#include "validate_assets.hpp"

#include <iostream>

int main(int argc, char **argv) {
	if (argc != 2) {
		std::cerr << "Usage: rp_validate_assets <manifest>\n";
		return 1;
	}
	const rp::AssetReport report = rp::validate_assets_file(argv[1]);
	if (!report.ok) {
		for (const rp::AssetIssue &issue : report.issues) {
			std::cerr << issue.format() << "\n";
		}
		return 1;
	}
	return 0;
}
