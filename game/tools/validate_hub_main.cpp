#include "validate_hub.hpp"

#include <iostream>
#include <system_error>

int main(int argc, char **argv) {
	if (argc != 2) {
		std::cerr << "Usage: rp_validate_hub <hub-dir-or-file>\n";
		return 1;
	}
	const std::filesystem::path path = argv[1];
	std::error_code ec;
	const rp::HubReport report = std::filesystem::is_directory(path, ec)
			? rp::validate_hub_dir(path)
			: rp::validate_hub_file(path);
	if (!report.ok) {
		for (const rp::HubIssue &issue : report.issues) {
			std::cerr << issue.format() << "\n";
		}
		return 1;
	}
	return 0;
}
