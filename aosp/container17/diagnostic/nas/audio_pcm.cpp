// Private offline AOSP ModuleStub, phone volume tables, no hardware routing or effects.
#define LOG_TAG "CM17Audio"
#include "core-impl/Configuration.h"
#include "core-impl/ModuleStub.h"
#include <aidl/android/hardware/audio/core/BnConfig.h>
#include <aidl/android/hardware/audio/effect/BnFactory.h>
#include <algorithm>
#include <android-base/properties.h>
#include <android/binder_manager.h>
#include <android/binder_process.h>
#include <android/log.h>
#include <cstdlib>
#include <cstring>
#include <unistd.h>
namespace core = aidl::android::hardware::audio::core;
namespace eff = aidl::android::hardware::audio::effect;
using namespace aidl::android::media::audio::common;
using ndk::ScopedAStatus;
struct PhoneConfig final : core::BnConfig {
    ScopedAStatus getSurroundSoundConfig(core::SurroundSoundConfig* out) override {
        out->formatFamilies.clear();
        return ScopedAStatus::ok();
    }
    ScopedAStatus getEngineConfig(AudioHalEngineConfig* out) override {
        *out = {};
#include "phone_curves.inc"
        return ScopedAStatus::ok();
    }
};
struct NoEffects final : eff::BnFactory {
    ScopedAStatus queryEffects(const std::optional<AudioUuid>&, const std::optional<AudioUuid>&,
                               const std::optional<AudioUuid>&,
                               std::vector<eff::Descriptor>* out) override {
        out->clear();
        return ScopedAStatus::ok();
    }
    ScopedAStatus queryProcessing(const std::optional<eff::Processing::Type>&,
                                  std::vector<eff::Processing>* out) override {
        out->clear();
        return ScopedAStatus::ok();
    }
    ScopedAStatus createEffect(const AudioUuid&, std::shared_ptr<eff::IEffect>*) override {
        return ScopedAStatus::fromExceptionCode(EX_UNSUPPORTED_OPERATION);
    }
    ScopedAStatus destroyEffect(const std::shared_ptr<eff::IEffect>&) override {
        return ScopedAStatus::fromExceptionCode(EX_ILLEGAL_ARGUMENT);
    }
};
template <typename T> bool publish(const std::shared_ptr<T>& obj) {
    std::string name = std::string(T::descriptor) + "/default";
    if (!AServiceManager_isDeclared(name.c_str())) {
        __android_log_print(ANDROID_LOG_ERROR, LOG_TAG, "undeclared %s", name.c_str());
        return false;
    }
    auto r = AServiceManager_addService(obj->asBinder().get(), name.c_str());
    __android_log_print(ANDROID_LOG_INFO, LOG_TAG, "software only %s status=%d", name.c_str(),
                        int(r));
    return r == STATUS_OK;
}
int main() {
    const char* mode = getenv("CM17_AUDIO_OFFLINE");
    if (getuid() != 1041 || !mode || strcmp(mode, "1") || access("/.dockerenv", F_OK) != 0 ||
        access("/dev/snd", F_OK) == 0 || access("/system/bin/cm17-offline-dns", F_OK) != 0 ||
        android::base::GetProperty("ro.build.type", "") != "userdebug") {
        __android_log_print(ANDROID_LOG_ERROR, LOG_TAG, "requires isolated offline userdebug");
        return 2;
    }
    ABinderProcess_setThreadPoolMaxThreadCount(5);
    ABinderProcess_startThreadPool();
    auto cfg = ndk::SharedRefBase::make<PhoneConfig>();
    auto profile = core::internal::getConfiguration(core::Module::Type::DEFAULT);
    // Like the XML converter, leave device configuration to the first stream.
    // Retain only the two software routes, with each device matching its mix profile.
    if (!profile || profile->ports.size() != 10 || profile->routes.size() != 5)
        return 6;
    auto& ports = profile->ports;
    const auto named = [&](const char* name) {
        return std::find_if(ports.begin(), ports.end(),
                            [name](const AudioPort& p) { return p.name == name; });
    };
    auto speaker = named("Speaker"), mic = named("Built-In Mic");
    auto output = named("primary output"), input = named("primary input");
    if (speaker == ports.end() || mic == ports.end() || input == ports.end() ||
        output == ports.end() || output->profiles.empty() || input->profiles.empty())
        return 7;
    speaker->profiles = output->profiles;
    mic->profiles = input->profiles;
    std::erase_if(profile->routes, [&](const auto& r) {
        return !(r.sourcePortIds.size() == 1 &&
                 ((r.sourcePortIds[0] == output->id && r.sinkPortId == speaker->id) ||
                  (r.sourcePortIds[0] == mic->id && r.sinkPortId == input->id)));
    });
    if (profile->routes.size() != 2)
        return 8;
    ports = {*speaker, *mic, *output, *input};
    profile->initialConfigs.clear();
    profile->portConfigs.clear();
    auto mod = ndk::SharedRefBase::make<core::ModuleStub>(std::move(profile));
    auto effects = ndk::SharedRefBase::make<NoEffects>();
    if (!publish(cfg) || !publish(mod) || !publish(effects))
        return 3;
    ABinderProcess_joinThreadPool();
    return 4;
}
