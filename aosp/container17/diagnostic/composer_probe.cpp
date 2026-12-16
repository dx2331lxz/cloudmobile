// Query the stock Ranchu no-output backend. No layers, buffers or display power calls.
#include <aidl/android/hardware/graphics/composer3/BnComposerCallback.h>
#include <aidl/android/hardware/graphics/composer3/IComposer.h>
#include <android/binder_manager.h>
#include <android/binder_process.h>

#include <atomic>
#include <cstdio>
#include <unistd.h>

namespace gfx = aidl::android::hardware::graphics;
namespace hwc = gfx::composer3;
using Status = ndk::ScopedAStatus;

namespace {
constexpr char kService[] = "android.hardware.graphics.composer3.IComposer/default";
constexpr char kHash[] = "07c2ff93a65553c0f274ab0f688fd55f42402fac";

class Observer final : public hwc::BnComposerCallback {
  public:
    std::atomic<int> events{0};
    std::atomic<int64_t> display{-1};

    Status onHotplug(int64_t id, bool connected) override {
        display = connected ? id : -1;
        ++events;
        return Status::ok();
    }
    Status onHotplugEvent(int64_t id, gfx::common::DisplayHotplugEvent event) override {
        return onHotplug(id, event == gfx::common::DisplayHotplugEvent::CONNECTED);
    }
    Status onRefresh(int64_t) override { return Status::ok(); }
    Status onSeamlessPossible(int64_t) override { return Status::ok(); }
    Status onVsync(int64_t, int64_t, int32_t) override { return Status::ok(); }
    Status onVsyncIdle(int64_t) override { return Status::ok(); }
    Status onVsyncPeriodTimingChanged(int64_t, const hwc::VsyncPeriodChangeTimeline&) override {
        return Status::ok();
    }
    Status onRefreshRateChangedDebug(const hwc::RefreshRateChangedDebugData&) override {
        return Status::ok();
    }
    Status onHdcpLevelsChanged(int64_t, const aidl::android::hardware::drm::HdcpLevels&) override {
        return Status::ok();
    }
};

bool check(const char* method, const Status& status) {
    if (!status.isOk()) fprintf(stderr, "%s failed %s\n", method, status.getDescription().c_str());
    return status.isOk();
}
}  // namespace

int main(int argc, char** argv) {
    setvbuf(stdout, nullptr, _IONBF, 0);
    if (argc != 2 || getuid() != 1000) return 2;
    const std::string_view mode(argv[1]);
    if (mode != "absent" && mode != "query" && mode != "enumerate") return 2;
    ABinderProcess_startThreadPool();
    if (!AServiceManager_isDeclared(kService)) return 3;
    ndk::SpAIBinder binder(AServiceManager_checkService(kService));
    if (mode == "absent") {
        if (binder.get()) return 4;
        puts("Composer declared, no service before start");
        return 0;
    }
    if (!binder.get() || !AIBinder_isRemote(binder.get()) || AIBinder_ping(binder.get())) return 5;
    auto service = hwc::IComposer::fromBinder(binder);
    if (!service) return 6;
    int32_t version = 0;
    std::string hash;
    std::vector<hwc::Capability> caps;
    if (!check("version", service->getInterfaceVersion(&version)) ||
        !check("hash", service->getInterfaceHash(&hash)) ||
        !check("capabilities", service->getCapabilities(&caps))) return 7;
    printf("Remote composer client_pid=%d version=%d hash=%s capabilities=%zu\n",
           getpid(), version, hash.c_str(), caps.size());
    if (version != 5 || hash != kHash || hwc::IComposer::version != version ||
        hwc::IComposer::hash != hash) return 8;
    if (caps != std::vector<hwc::Capability>{hwc::Capability::PRESENT_FENCE_IS_NOT_RELIABLE,
                                             hwc::Capability::BOOT_DISPLAY_CONFIG,
                                             hwc::Capability::DISPLAY_COMMAND_CONFIG_CHANGE}) return 8;
    if (mode == "query") return 0;

    std::shared_ptr<hwc::IComposerClient> client;
    if (!check("createClient", service->createClient(&client)) || !client ||
        !client->isRemote()) return 9;
    auto observer = ndk::SharedRefBase::make<Observer>();
    if (!check("registerCallback", client->registerCallback(observer))) return 10;
    for (int i = 0; i < 100 && !observer->events; ++i) usleep(10000);
    const int64_t display = observer->display;
    if (observer->events != 1 || display != 0) return 11;
    int32_t active = -1;
    std::vector<hwc::DisplayConfiguration> configs;
    if (!check("getActiveConfig", client->getActiveConfig(display, &active)) ||
        !check("getDisplayConfigurations", client->getDisplayConfigurations(display, 0, &configs)) ||
        configs.size() != 1) return 12;
    const auto& config = configs.front();
    printf("No-output display id=%lld active=%d %s\n", static_cast<long long>(display),
           active, config.toString().c_str());
    if (active != 0 || config.configId != active || config.width != 720 || config.height != 1280 ||
        !config.dpi || config.dpi->x != 320 || config.dpi->y != 320 ||
        config.vsyncPeriod != 1000000000 / 30) return 13;
    auto bad = client->getActiveConfig(-1, &active);
    if (bad.getExceptionCode() != EX_SERVICE_SPECIFIC ||
        bad.getServiceSpecificError() != hwc::IComposerClient::EX_BAD_DISPLAY ||
        observer->events != 1 || AIBinder_ping(binder.get())) return 14;
    // The older attribute API can query an invalid config without changing display state.
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
    auto invalid = client->getDisplayAttribute(display, -1, hwc::DisplayAttribute::WIDTH, &active);
#pragma clang diagnostic pop
    if (invalid.getExceptionCode() != EX_SERVICE_SPECIFIC ||
        invalid.getServiceSpecificError() != hwc::IComposerClient::EX_BAD_CONFIG) return 15;
    puts("Enumerated Ranchu placeholder and rejected unknown display and config");
    return 0;
}
