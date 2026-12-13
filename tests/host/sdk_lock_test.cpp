#include <gtest/gtest.h>

#include <fstream>
#include <set>
#include <sstream>
#include <string>

namespace {

// prepare.sh reads two whitespace-separated fields per line, then caches by basename.
TEST(AndroidSdkLock, PinsEveryArchiveWithASha256Digest) {
    std::ifstream manifest("prebuilt17/downloads.lock");
    ASSERT_TRUE(manifest.is_open());
    std::string line;
    while (std::getline(manifest, line)) {
        SCOPED_TRACE(line);
        EXPECT_FALSE(manifest.eof()) << "The shell read loop needs a final newline";
        std::istringstream fields(line);
        std::string digest, path, extra;
        ASSERT_TRUE(fields >> digest >> path);
        EXPECT_FALSE(fields >> extra);
        EXPECT_EQ(digest.size(), 64u);
        EXPECT_EQ(digest.find_first_not_of("0123456789abcdef"), std::string::npos);
        EXPECT_TRUE(path.ends_with(".zip"));
        EXPECT_FALSE(path.starts_with('/'));
        EXPECT_EQ(path.find(".."), std::string::npos);
        EXPECT_EQ(path.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
                                         "0123456789_./-"),
                  std::string::npos);
    }
    EXPECT_TRUE(manifest.eof());
}

TEST(AndroidSdkLock, CoversEachRequiredComponentWithoutCacheCollisions) {
    std::ifstream manifest("prebuilt17/downloads.lock");
    ASSERT_TRUE(manifest.is_open());
    std::set<std::string> names;
    int emulator = 0, tools = 0, image = 0;
    std::string digest, path;
    while (manifest >> digest >> path) {
        const auto name = path.substr(path.rfind('/') + 1);
        EXPECT_TRUE(names.insert(name).second) << "Repeated cache name: " << name;
        emulator += path.starts_with("emulator-linux_x64-");
        tools += path.starts_with("platform-tools_") && path.ends_with("-linux.zip");
        image += path.starts_with("sys-img/google_apis/x86_64-ps16k-37.2_");
    }
    EXPECT_EQ(emulator, 1);
    EXPECT_EQ(tools, 1);
    EXPECT_EQ(image, 1);
}

} // namespace
