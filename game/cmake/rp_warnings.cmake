# Warning flags for project targets only. godot-cpp is not linked to this.
add_library(rp_warnings INTERFACE)

target_compile_options(
	rp_warnings
	INTERFACE
		$<$<CXX_COMPILER_ID:MSVC>:/W4 /WX>
		$<$<OR:$<CXX_COMPILER_ID:GNU>,$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>>:
			-Wall
			-Wextra
			-Wpedantic
			-Werror
		>
)
