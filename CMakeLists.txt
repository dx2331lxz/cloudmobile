cmake_minimum_required(VERSION 3.25)
project(CloudMobile VERSION 0.0.1 LANGUAGES CXX)

set(CMAKE_CXX_EXTENSIONS OFF)
option(CLOUDMOBILE_SANITIZERS "Enable ASan and UBSan for host tests" OFF)
include(CTest)
if(BUILD_TESTING)
    include(FetchContent)
    set(BUILD_GMOCK OFF)
    set(INSTALL_GTEST OFF)
    FetchContent_Declare(
        googletest
        URL https://codeload.github.com/google/googletest/tar.gz/refs/tags/v1.17.0
        URL_HASH SHA256=65fab701d9829d38cb77c14acdc431d2108bfdbf8979e40eb8ae567edf10b27c
        TLS_VERIFY ON
        FIND_PACKAGE_ARGS 1.17.0 EXACT CONFIG
    )
    FetchContent_MakeAvailable(googletest)
    add_subdirectory(tests/host)
endif()
