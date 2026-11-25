cmake_minimum_required(VERSION 3.20)
project(rp_desk_dataset LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Qt-free C++17 core: Dataset stats parsing + alarm derivations.
add_library(dataset_core STATIC
    dataset_model.cpp
)
target_include_directories(dataset_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/../review  # shared minimal JSON header
)
target_compile_options(dataset_core PRIVATE -Wall -Wextra -Wpedantic)

enable_testing()

add_executable(dataset_core_tests
    test/dataset_core_test.cpp
)
target_link_libraries(dataset_core_tests PRIVATE dataset_core)
target_compile_options(dataset_core_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME dataset_core_tests COMMAND dataset_core_tests)
