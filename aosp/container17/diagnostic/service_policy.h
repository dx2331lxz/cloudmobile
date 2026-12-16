#pragma once

#include <initializer_list>
#include <string_view>
#include <sys/types.h>

// Only for the disposable, offline CloudMobile userdebug image. Binder supplies the UID.
namespace cm17 {
constexpr uid_t kRoot = 0;
constexpr uid_t kSystem = 1000;
constexpr uid_t kKeystore = 1017;
constexpr uid_t kDebugKeyMint = 2900;
#if defined(CM17_GATEKEEPER) && !defined(CM17_NAS_OFFLINE)
#error "Software Gatekeeper requires the offline NAS fixture"
#endif
#ifdef CM17_NAS_OFFLINE
#if !defined(CM17_NETD_LISTENER) || !defined(CM17_OFFLINE_DNS) || !defined(CM17_ARTD) || \
    !defined(CM17_PLATFORM_SERVICES) || !defined(CM17_JOINT_DISPLAY) || !defined(CM17_MINIGBM) || \
    !defined(CM17_COMPOSER) || !defined(CM17_POWER_INSTALL) || !defined(CM17_HEALTH) || \
    !defined(CM17_POWER_HAL) || !defined(CM17_SUPERVISION)
#error "NAS offline requires the complete joint service fixture"
#endif
#elif defined(CM17_OFFLINE_DNS)
#if !defined(CM17_NETD_LISTENER) || defined(CM17_ARTD) || defined(CM17_PLATFORM_SERVICES)
#error "The offline DNS fixture requires its own standalone listener"
#endif
#endif
#ifdef CM17_OFFLINE_DNS
// ServiceManager checks the live table before Access makes its normal UID decision.
// Neither a second root process nor a replacement registration may take over the pair.
template <typename Services>
bool NetworkOwnerAllowed(const Services& services, std::string_view name, pid_t pid, bool isolated) {
    if (name != "netd" && name != "dnsresolver") return true;
    if (pid <= 1 || isolated || services.count("dnsresolver")) return false;
    auto owner = services.find("netd");
    if (name == "netd") return owner == services.end();
    return owner != services.end() && owner->second.ctx.uid == kRoot &&
           owner->second.ctx.debugPid == pid;
}
#endif
constexpr std::string_view kVendorVold = "android.system.vold.IVold/default";

constexpr bool IsVoldService(std::string_view name) {
    return name == "vold" || name == kVendorVold;
}

constexpr bool IsKeyMintService(std::string_view name) {
    return name == "android.hardware.security.keymint.IKeyMintDevice/default" ||
           name == "android.hardware.security.keymint.IRemotelyProvisionedComponent/default" ||
           name == "android.hardware.security.secureclock.ISecureClock/default" ||
           name == "android.hardware.security.sharedsecret.ISharedSecret/default";
}

constexpr bool IsKeystoreService(std::string_view name) {
    return name == "android.system.keystore2.IKeystoreService/default" ||
           name == "android.security.apc" || name == "android.security.authorization" ||
           name == "android.security.metrics" || name == "android.security.maintenance" ||
           name == "android.security.legacykeystore";
}

#ifdef CM17_PLATFORM_SERVICES
inline constexpr std::string_view kPlatformServices[] = {
#include "platform_services.inc"
};
#endif

constexpr bool IsPlatformService(std::string_view name) {
#ifdef CM17_PLATFORM_SERVICES
    for (auto service : kPlatformServices) {
        if (service == name) return true;
    }
#else
    (void)name;
#endif
    return false;
}

constexpr bool IsSuspendService(std::string_view name) {
    return name == "suspend_control" || name == "suspend_control_internal" ||
           name == "android.system.suspend.ISystemSuspend/default";
}

constexpr bool IsPowerOrInstall(std::string_view name) {
#ifdef CM17_POWER_INSTALL
    return IsSuspendService(name) || name == "installd";
#else
    (void)name;
    return false;
#endif
}

constexpr std::string_view kComposer = "android.hardware.graphics.composer3.IComposer/default";
constexpr std::string_view kAllocator = "android.hardware.graphics.allocator.IAllocator/default";
constexpr std::string_view kHealth = "android.hardware.health.IHealth/default";

constexpr std::string_view kPowerHal = "android.hardware.power.IPower/default";

constexpr bool IsHealth(std::string_view name) {
#ifdef CM17_HEALTH
    return name == kHealth || name == "batteryproperties";
#else
    (void)name;
    return false;
#endif
}

constexpr bool IsAllocator(std::string_view name) {
#ifdef CM17_MINIGBM
    return name == kAllocator;
#else
    (void)name;
    return false;
#endif
}

constexpr bool IsComposer(std::string_view name) {
#ifdef CM17_COMPOSER
    return name == kComposer;
#else
    (void)name;
    return false;
#endif
}

#ifdef CM17_NAS_OFFLINE
constexpr uid_t kAudio = 1041;
constexpr std::string_view kConfig = "android.hardware.audio.core.IConfig/default";
constexpr std::string_view kAudioModule = "android.hardware.audio.core.IModule/default";
constexpr std::string_view kEffects = "android.hardware.audio.effect.IFactory/default";

constexpr bool IsOfflineAudio(std::string_view name) {
    return name == kConfig || name == kAudioModule || name == kEffects ||
           name == "media.audio_flinger" || name == "media.audio_policy";
}

constexpr bool AudioLookup(std::string_view name) {
    return IsOfflineAudio(name) || name == "permission" || name == "permission_checker" ||
           name == "appops" || name == "package_native" || name == "package" ||
           name == "activity" || name == "power" || name == "sensor_privacy" ||
           name == "scheduling_policy";
}

// The software HAL owns the three defaults. Stock audioserver owns the media pair.
template <class Services, class Name>
bool AudioOwnerAllowed(const Services& services, const Name& name, uid_t uid, pid_t pid, bool isolated) {
    if (!IsOfflineAudio(name)) return true;
    if (uid != kAudio || pid <= 1 || isolated || services.count(name)) return false;
    if (name == kConfig || name == "media.audio_flinger") return true;
    const auto owner = services.find(name == "media.audio_policy" ? "media.audio_flinger"
                                                                 : kConfig.data());
    return owner != services.end() && owner->second.ctx.uid == uid &&
           owner->second.ctx.debugPid == pid;
}
#endif

#ifdef CM17_GATEKEEPER
constexpr std::string_view kGatekeeperSecret = "android.hardware.security.sharedsecret.ISharedSecret/gatekeeper";
constexpr std::string_view kGatekeeperHal = "android.hardware.gatekeeper.IGatekeeper/default";
constexpr std::string_view kGatekeeperService = "android.service.gatekeeper.IGateKeeperService";

constexpr bool IsGatekeeper(std::string_view name) {
    return name == kGatekeeperSecret || name == kGatekeeperHal || name == kGatekeeperService;
}

// r2 service.cpp publishes the shared secret first. gatekeeperd is a separate process.
template <class Services, class Name>
bool GatekeeperOwnerAllowed(const Services& services, const Name& name, uid_t uid, pid_t pid,
                            bool isolated) {
    if (!IsGatekeeper(name)) return true;
    if (uid != kSystem || pid <= 1 || isolated || services.count(name) ||
        services.count(kGatekeeperService.data())) return false;
    auto secret = services.find(kGatekeeperSecret.data());
    auto hal = services.find(kGatekeeperHal.data());
    if (name == kGatekeeperSecret) return hal == services.end();
    if (secret == services.end() || secret->second.ctx.uid != kSystem ||
        secret->second.ctx.debugPid <= 1) return false;
    auto owner = secret->second.ctx.debugPid;
    if (name == kGatekeeperHal) return pid == owner;
    return pid != owner && hal != services.end() && hal->second.ctx.uid == kSystem &&
           hal->second.ctx.debugPid == owner;
}
#endif

constexpr bool AuditCaller(std::string_view name) {
#ifdef CM17_GATEKEEPER
    if (IsGatekeeper(name) || name == "android.hardware.security.sharedsecret.ISharedSecret/default" ||
        name == "biometric" || name == "auth" || name == "lock_settings") return true;
#endif
#ifdef CM17_NAS_OFFLINE
    if (IsOfflineAudio(name) || name == "idmap" || name == "mapper/minigbm" ||
        name == "activity") return true;
#endif
#ifdef CM17_OFFLINE_DNS
    if (name == "dnsresolver") return true;
#endif
#ifdef CM17_NETD_LISTENER
    if (name == "netd") return true;
#ifdef CM17_ARTD
    if (name == "network_management") return true;
#endif
#endif
#ifdef CM17_ARTD
    if (name == "artd") return true;
#endif
#ifdef CM17_SUPERVISION
    if (name == "supervision") return true;
#endif
#ifdef CM17_POWER_HAL
    if (name == kPowerHal || name == "performance_hint") return true;
#endif
#ifdef CM17_HEALTH
    if (IsHealth(name) || name == "battery") return true;
#endif
#ifdef CM17_JOINT_DISPLAY
    if (name == "SurfaceFlingerAIDL" || name == "SurfaceFlinger" || name == "display") return true;
#endif
    return IsPowerOrInstall(name) || IsComposer(name) || IsAllocator(name);
}

constexpr bool ShouldAudit(std::string_view name) {
    if (AuditCaller(name)) return true;
    return name == "manager" || IsVoldService(name) || IsKeyMintService(name) ||
           IsKeystoreService(name) || name == "android.security.compat" || IsPlatformService(name);
}

constexpr bool CanList(uid_t uid) {
    return uid == kRoot || uid == kSystem;
}

constexpr bool CanFind(uid_t uid) {
    return CanList(uid) || uid == kKeystore;
}

#ifdef CM17_OFFLINE_DNS
constexpr bool CanFind(uid_t uid, std::string_view name) {
#ifdef CM17_GATEKEEPER
    if (IsGatekeeper(name)) return uid == kSystem || (uid == kKeystore && name == kGatekeeperSecret);
#endif
#ifdef CM17_NAS_OFFLINE
    if (uid == kAudio) return AudioLookup(name);
    if (uid == 1003) return name == "SurfaceFlinger" || name == "SurfaceFlingerAIDL" ||
                            name == kAllocator || name == "mapper/minigbm";
#endif
    return name == "dnsresolver" ? uid == kSystem : CanFind(uid);
}
#endif

constexpr bool CanAdd(uid_t uid, std::string_view name, bool self) {
#ifdef CM17_GATEKEEPER
    if (IsGatekeeper(name)) return uid == kSystem && !self;
#endif
#ifdef CM17_NAS_OFFLINE
    if (IsOfflineAudio(name) || uid == kAudio) return uid == kAudio && IsOfflineAudio(name) && !self;
    if (name == "idmap") return uid == kSystem && !self;
#endif
#ifdef CM17_OFFLINE_DNS
    if (name == "dnsresolver") return uid == kRoot && !self;
#endif
#ifdef CM17_NETD_LISTENER
    if (name == "netd") return uid == kRoot;
#endif
#ifdef CM17_ARTD
    if (name == "artd") return uid == 1082;
#endif
#ifdef CM17_SUPERVISION
    if (name == "supervision") return uid == kSystem;
#endif
#ifdef CM17_POWER_HAL
    if (name == kPowerHal) return uid == 9999;  // r2 power-default.rc uses AID_NOBODY.
#endif
    if (IsHealth(name)) return uid == kSystem;
    if (name == kComposer) return uid == kSystem && IsComposer(name);
    if (name == kAllocator) return uid == kSystem && IsAllocator(name);
    if (IsPowerOrInstall(name)) return uid == (IsSuspendService(name) ? kSystem : kRoot);
    if (name == "manager") return self && uid == kSystem;
    if (name == "SurfaceFlinger" || name == "SurfaceFlingerAIDL") return uid == kSystem;
    if (uid == kSystem) return IsPlatformService(name);
    if (uid == kKeystore) return IsKeystoreService(name);
    if (uid == kDebugKeyMint) return IsKeyMintService(name);
    return uid == kRoot && (IsVoldService(name) || name == "apexservice");
}

static_assert(CanAdd(kSystem, "manager", true));
#ifdef CM17_NETD_LISTENER
static_assert(CanAdd(kRoot, "netd", false) && AuditCaller("netd"));
static_assert(!CanAdd(kSystem, "netd", false) && !CanAdd(kRoot, "netd_listener", false));
#else
static_assert(!CanAdd(kRoot, "netd", false));
#endif
#ifdef CM17_ARTD
static_assert(CanAdd(1082, "artd", false) && AuditCaller("artd"));
#else
static_assert(!CanAdd(1082, "artd", false));
#endif
static_assert(!CanAdd(1082, "artd_pre_reboot", false) && !CanAdd(1082, "dexopt_chroot_setup", false));
static_assert(!CanFind(1082) && !CanList(1082));
#ifdef CM17_COMPOSER
static_assert(CanAdd(kSystem, kComposer, false) && AuditCaller(kComposer));
#else
static_assert(!CanAdd(kSystem, kComposer, false));
#endif
static_assert(!CanAdd(kRoot, kComposer, false) && !CanAdd(1003, kComposer, false));
static_assert(!CanAdd(kSystem, "android.hardware.graphics.composer3.IComposer/default2", false));
#ifdef CM17_MINIGBM
static_assert(CanAdd(kSystem, kAllocator, false) && AuditCaller(kAllocator));
#else
static_assert(!CanAdd(kSystem, kAllocator, false));
#endif
static_assert(!CanAdd(kRoot, kAllocator, false) && !CanAdd(1003, kAllocator, false));
static_assert(!CanAdd(kSystem, "android.hardware.graphics.allocator.IAllocator/Default", false));
static_assert(!CanAdd(kSystem, "manager", false));
#ifdef CM17_PLATFORM_SERVICES
static_assert(CanAdd(kSystem, "system_server_dumper", false));
static_assert(ShouldAudit("system_server_dumper"));
#else
static_assert(!CanAdd(kSystem, "system_server_dumper", false));
#endif
static_assert(!CanAdd(kRoot, "system_server_dumper", false));
static_assert(!CanAdd(kSystem, "system_server_dumper2", false));
static_assert(!CanAdd(kSystem, "ranging", false));
#ifdef CM17_SUPERVISION
static_assert(CanAdd(kSystem, "supervision", false) && AuditCaller("supervision"));
static_assert(!CanAdd(kRoot, "supervision", false) && !CanAdd(kSystem, "supervision2", false));
#else
static_assert(!CanAdd(kSystem, "supervision", false));
#endif
static_assert(!CanAdd(kSystem, "android.system.vmtethering.IVmTethering", false));
static_assert(!CanAdd(kRoot, "manager", true));
static_assert(CanAdd(kSystem, "SurfaceFlinger", false));
static_assert(!CanAdd(1003, "SurfaceFlinger", false));
static_assert(!CanAdd(kRoot, "SurfaceFlinger", false));
static_assert(CanAdd(kKeystore, "android.security.apc", false));
static_assert(!CanAdd(kKeystore, "vold", false));
static_assert(CanAdd(kRoot, "vold", false) && CanAdd(kRoot, kVendorVold, false));
static_assert(!CanAdd(kSystem, kVendorVold, false) && !CanAdd(kKeystore, kVendorVold, false));
static_assert(!CanAdd(2000, kVendorVold, false) && !CanAdd(10000, kVendorVold, false));
static_assert(!CanAdd(kRoot, "android.system.vold.IVold", false));
static_assert(!CanAdd(kRoot, "android.system.vold.IVold/other", false));
static_assert(!CanAdd(kRoot, "android.system.vold.IVold/default2", false));
static_assert(!CanAdd(kRoot, "android.system.vold.IVold/Default", false));
static_assert(!CanAdd(kSystem, "unknown", false));
static_assert(!CanAdd(10000, "vold", false) && !CanFind(10000) && !CanList(10000));
static_assert(!CanAdd(kKeystore, "android.security.compat", false));
static_assert(!CanAdd(kDebugKeyMint, "android.security.maintenance", false));
static_assert(!CanAdd(kDebugKeyMint, "android.security.compat", false));
static_assert(!CanFind(kDebugKeyMint) && !CanList(kDebugKeyMint));
static_assert(!IsKeyMintService("android.hardware.security.keymint.IKeyMintDevice/strongbox"));
static_assert(!IsKeyMintService("android.hardware.security.keymint.IKeyMintDevice/default2"));
static_assert([] {
    for (auto name : {"android.hardware.security.keymint.IKeyMintDevice/default",
                      "android.hardware.security.keymint.IRemotelyProvisionedComponent/default",
                      "android.hardware.security.secureclock.ISecureClock/default",
                      "android.hardware.security.sharedsecret.ISharedSecret/default"}) {
        if (!CanAdd(kDebugKeyMint, name, false) || !ShouldAudit(name)) return false;
        for (uid_t uid : {0, 1000, 1017, 2000, 2901, 9999, 10000}) {
            if (CanAdd(uid, name, false)) return false;
        }
    }
    return true;
}());
}  // namespace cm17
