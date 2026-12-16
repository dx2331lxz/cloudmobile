// Only query the stock service. No modes, boosts, or hint sessions.
#include <aidl/android/hardware/power/IPower.h>
#include <android/binder_manager.h>
#include <android/binder_process.h>

#include <cstdio>
#include <string_view>
#include <unistd.h>

namespace power = aidl::android::hardware::power;

namespace {
constexpr char kService[] = "android.hardware.power.IPower/default";
constexpr char kHash[] = "4642211f44ad39c8c592b3611e62d29974b784b5";

bool check(const char* method, const ndk::ScopedAStatus& result) {
    if (!result.isOk()) fprintf(stderr, "%s failed %s\n", method, result.getDescription().c_str());
    return result.isOk();
}
}  // namespace

int main(int argc, char** argv) {
    if (argc != 2 || getuid() != 1000) return 2;
    const std::string_view mode(argv[1]);
    if (mode != "absent" && mode != "query") return 2;
    ABinderProcess_startThreadPool();
    if (!AServiceManager_isDeclared(kService)) return 3;
    ndk::SpAIBinder binder(AServiceManager_checkService(kService));
    if (mode == "absent") {
        if (binder.get()) return 4;
        puts("Power declared and absent before start");
        return 0;
    }
    if (!binder.get() || !AIBinder_isRemote(binder.get()) || AIBinder_ping(binder.get())) return 5;
    auto service = power::IPower::fromBinder(binder);
    if (!service) return 6;
    int32_t version = 0;
    std::string hash;
    if (!check("version", service->getInterfaceVersion(&version)) ||
        !check("hash", service->getInterfaceHash(&hash)) || version != 7 || hash != kHash ||
        power::IPower::version != version || power::IPower::hash != hash) return 7;
    power::SupportInfo info;
    if (!check("getSupportInfo", service->getSupportInfo(&info))) return 8;
    if (info.usesSessions || info.headroom.isCpuSupported || info.headroom.isGpuSupported) return 9;
    printf("Remote Power client_pid=%d version=%d hash=%s sessions=0 cpu=0 gpu=0\n",
           getpid(), version, hash.c_str());
    return 0;
}
