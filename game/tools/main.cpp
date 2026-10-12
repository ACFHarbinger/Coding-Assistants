#include "validate_cards.hpp"

#include <iostream>

int main(int argc, char **argv) {
	if (argc < 2) {
		std::cerr << "Usage: rp_validate_cards <file_or_directory>...\n";
		return 1;
	}

	bool any_failure = false;
	for (int i = 1; i < argc; ++i) {
		const rp::ValidationReport report = rp::validate_card_path(argv[i]);
		if (!report.ok) {
			any_failure = true;
			for (const auto &issue : report.issues) {
				std::cerr << issue.format() << "\n";
			}
		}
	}

	return any_failure ? 1 : 0;
}
