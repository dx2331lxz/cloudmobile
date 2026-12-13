add_executable(cloudmobile_host_tests sdk_lock_test.cpp)
target_compile_features(cloudmobile_host_tests PRIVATE cxx_std_20)
target_link_libraries(cloudmobile_host_tests PRIVATE GTest::gtest_main)
if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(cloudmobile_host_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()

if(CLOUDMOBILE_SANITIZERS)
    if(NOT CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
        message(FATAL_ERROR "The sanitizers preset requires Clang or GCC")
    endif()
    target_compile_options(cloudmobile_host_tests PRIVATE
        -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all)
    target_link_options(cloudmobile_host_tests PRIVATE -fsanitize=address,undefined)
endif()

include(GoogleTest)
gtest_discover_tests(cloudmobile_host_tests WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}")
