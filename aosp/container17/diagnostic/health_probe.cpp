// Read the actual r2 Health HAL and wait for its notifications. Never change charge policy.
#include <aidl/android/hardware/health/BnHealthInfoCallback.h>
#include <aidl/android/hardware/health/IHealth.h>
#include <android/binder_manager.h>
#include <android/binder_process.h>

#include <atomic>
#include <cstdio>
#include <string_view>
#include <unistd.h>

namespace health = aidl::android::hardware::health;

namespace {
constexpr char kService[] = "android.hardware.health.IHealth/default";
constexpr char kHash[] = "33ada6818419126ab45a0ca13d57ffa3cc59a2dd";

class Observer final : public health::BnHealthInfoCallback {
  public:
    std::atomic<int> events{0};

    ndk::ScopedAStatus healthInfoChanged(const health::HealthInfo&) override {
        ++events;
        return ndk::ScopedAStatus::ok();
    }

    bool advanced(int before) const {
        for (int i = 0; i < 100 && events <= before; ++i) usleep(10000);
        return events > before;
    }
};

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
        puts("Health declared and absent before start");
        return 0;
    }
    if (!binder.get() || !AIBinder_isRemote(binder.get()) || AIBinder_ping(binder.get())) return 5;
    auto service = health::IHealth::fromBinder(binder);
    if (!service) return 6;
    int32_t version = 0;
    std::string hash;
    if (!check("version", service->getInterfaceVersion(&version)) ||
        !check("hash", service->getInterfaceHash(&hash)) || version != 5 || hash != kHash ||
        health::IHealth::version != version || health::IHealth::hash != hash) return 7;
    health::HealthInfo info;
    if (!check("getHealthInfo", service->getHealthInfo(&info))) return 8;
    auto observer = ndk::SharedRefBase::make<Observer>();
    if (!check("register", service->registerCallback(observer))) return 9;
    const bool initial = observer->advanced(0);
    const int before = observer->events;
    const bool updated = check("update", service->update()) && observer->advanced(before);
    if (!check("unregister", service->unregisterCallback(observer))) return 10;
    if (!initial || !updated) return 11;
    printf("Remote Health client_pid=%d version=%d hash=%s callbacks=%d present=%d\n",
           getpid(), version, hash.c_str(), observer->events.load(), info.batteryPresent);
    return 0;
}
