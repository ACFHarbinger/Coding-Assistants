add_executable(rp_validate_cards
	validate_cards.cpp
	main.cpp
)
target_link_libraries(rp_validate_cards PRIVATE rules_core rp_warnings)
target_include_directories(rp_validate_cards PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
target_compile_definitions(rp_validate_cards PRIVATE
	RP_DATA_CARDS_DIR="${CMAKE_SOURCE_DIR}/data/cards"
)

add_executable(rp_validate_assets
	validate_assets.cpp
	validate_assets_main.cpp
)
target_link_libraries(rp_validate_assets PRIVATE rules_core rp_warnings)
target_include_directories(rp_validate_assets PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
target_compile_definitions(rp_validate_assets PRIVATE
	RP_GAME_DIR="${CMAKE_SOURCE_DIR}"
)

add_executable(rp_validate_hub
	validate_hub.cpp
	validate_hub_main.cpp
)
target_link_libraries(rp_validate_hub PRIVATE rules_core rp_warnings)
target_include_directories(rp_validate_hub PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
