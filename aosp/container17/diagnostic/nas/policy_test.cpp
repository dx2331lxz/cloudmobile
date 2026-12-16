// Offline joint test with a reduced platform service list.
#include <cassert>
#include <cstdint>
#include <map>
#include <string>
#include <sys/types.h>
#include <unistd.h>

#include <service_policy.h>
static void policy() {
    using namespace cm17;
    assert(AuditCaller("dnsresolver") && ShouldAudit("dnsresolver"));
    for (uid_t uid : {0, 1, 999, 1000, 1017, 1051, 1082, 2000, 2900, 9999, 10000, 100000}) {
        for (bool self : {false, true}) {
            assert(CanAdd(uid, "dnsresolver", self) == (uid == 0 && !self));
            assert(CanFind(uid, "dnsresolver") == (uid == 1000));
            assert(CanFind(uid, "netd") == (uid == 0 || uid == 1000 || uid == 1017));
            for (const char* name :
                 {"DnsResolver", "dnsResolver", "dnsresolver2", "dnsresolver ", " dnsresolver",
                  "dnsresolver/default", "dnsproxyd", "mdns", "android.net.IDnsResolver",
                  "android.net.IDnsResolver/default", ""})
                assert(!CanAdd(uid, name, self));
            assert(!CanAdd(uid, std::string("dnsresolver\0", 12), self));
        }
    }

    struct Entry {
        struct {
            uid_t uid;
            pid_t debugPid;
        } ctx;
    };
    std::map<std::string, Entry> services;
    auto allowed = [&](std::string_view name, pid_t pid, bool isolated = false) {
        return NetworkOwnerAllowed(services, name, pid, isolated);
    };
    assert(!allowed("dnsresolver", 42) && allowed("netd", 42));
    assert(!allowed("netd", 1) && !allowed("netd", 42, true));
    services["netd"] = {{0, 42}};
    assert(!allowed("netd", 42) && allowed("dnsresolver", 42));
    assert(!allowed("dnsresolver", 43) && !allowed("dnsresolver", 42, true));
    services["netd"].ctx.uid = 1000;
    assert(!allowed("dnsresolver", 42));
    services["netd"].ctx.uid = 0;
    services["dnsresolver"] = {{0, 42}};
    assert(!allowed("dnsresolver", 42) && !allowed("netd", 43));
    services.erase("netd");
    assert(!allowed("netd", 43));
}

static_assert(cm17::CanFind(1003, "mapper/minigbm"), "boot animation requires mapper/minigbm");
static_assert(!cm17::CanFind(1003, "mapper") && !cm17::CanFind(1003, "mapper/default"));
static_assert(!cm17::CanFind(1003, "mapper/minigbm/") && !cm17::CanFind(1003, "mapper/minigbm2"));
static_assert(!cm17::CanFind(1003, "mapper/minigbm ") && !cm17::CanFind(1003, "mapper/Minigbm"));
static_assert(!cm17::CanFind(1003, std::string_view("mapper/minigbm\0", 15)));
static_assert(!cm17::CanFind(1004, "mapper/minigbm") && !cm17::CanFind(10000, "mapper/minigbm"));
static_assert(!cm17::CanAdd(1003, "mapper/minigbm", false) &&
              !cm17::CanAdd(1003, "mapper/minigbm", true));
static_assert(!cm17::CanList(1003) && !cm17::CanFind(1003, "media.audio_flinger"));

static_assert(cm17::CanAdd(1041, "media.audio_flinger", false) &&
              cm17::CanAdd(1041, "media.audio_policy", false));
static_assert(cm17::CanFind(1041, "android.hardware.audio.core.IModule/default"));
static_assert(cm17::CanAdd(1041, "android.hardware.audio.core.IConfig/default", false));
static_assert(cm17::CanAdd(1041, "android.hardware.audio.effect.IFactory/default", false));
static_assert(!cm17::CanFind(1041, "android.hardware.audio.core.IModule/r_submix"));
static_assert(!cm17::CanAdd(1041, "android.hardware.audio.core.IModule/default2", false));
static_assert(!cm17::CanAdd(1041, "media.audio_policy", true) && !cm17::CanList(1041));
static_assert(!cm17::CanAdd(1041, "audio", false) && !cm17::CanFind(1041, "audio"));
static_assert(!cm17::CanAdd(1041, "power", false) && cm17::CanFind(1041, "power"));
static_assert(!cm17::CanFind(1041, "dnsresolver") && !cm17::CanFind(1041, "netd"));
static_assert(!cm17::CanAdd(1041, "permission", false) && !cm17::CanFind(1041, "SurfaceFlinger"));
static_assert(!cm17::CanFind(1041, "media.aaudio") && !cm17::CanAdd(1041, "media.log", false));
static_assert(!cm17::CanAdd(1003, "media.audio_policy", false) &&
              !cm17::CanAdd(1000, "media.audio_flinger", false));
static_assert(!cm17::CanAdd(0, "android.hardware.audio.core.IModule/default", false));
static_assert(cm17::CanAdd(1000, "audio", false));

static_assert(cm17::CanFind(1003, cm17::kAllocator) && !cm17::CanFind(1003, cm17::kComposer));
static_assert(cm17::CanFind(1003, "SurfaceFlinger") && cm17::CanFind(1003, "SurfaceFlingerAIDL"));
static_assert(!cm17::CanFind(1003, "SurfaceFlinger2") && !cm17::CanFind(1003, "idmap"));
static_assert(cm17::CanAdd(1000, "idmap", false) && !cm17::CanAdd(0, "idmap", false));
static_assert(!cm17::CanAdd(1000, "idmap", true) && !cm17::CanAdd(1003, "idmap", false));
static_assert(!cm17::CanAdd(1000, "idmap2d", false) && cm17::AuditCaller("idmap"));

static bool owners() {
    using namespace cm17;
    struct Entry {
        struct {
            uid_t uid;
            pid_t debugPid;
        } ctx;
    };
    std::map<std::string, Entry> services;
    auto ok = [&](std::string name, int pid) {
        return AudioOwnerAllowed(services, name, 1041, pid, false);
    };
    std::string cfg = "android.hardware.audio.core.IConfig/default",
                mod = "android.hardware.audio.core.IModule/default";
    assert(ok(cfg, 11) && !ok(mod, 11) && !ok(cfg, 1));
    assert(!AudioOwnerAllowed(services, cfg, 1041, 11, true));
    assert(!AudioOwnerAllowed(services, cfg, 1000, 11, false));
    services[cfg] = {{1041, 11}};
    assert(!ok(cfg, 11) && !ok(cfg, 12) && ok(mod, 11) && !ok(mod, 12));
    assert(!ok("media.audio_policy", 12));
    services["media.audio_flinger"] = {{1041, 12}};
    assert(ok("media.audio_policy", 12) && !ok("media.audio_policy", 11));
    services["media.audio_policy"] = {{1041, 12}};
    assert(!ok("media.audio_policy", 12));
    return true;
}
static void gatekeeper() {
    using namespace cm17;
    const std::string secret = "android.hardware.security.sharedsecret.ISharedSecret/gatekeeper";
    const std::string hal = "android.hardware.gatekeeper.IGatekeeper/default";
    const std::string daemon = "android.service.gatekeeper.IGateKeeperService";
#ifdef CM17_GATEKEEPER
    constexpr bool enabled = true;
#else
    constexpr bool enabled = false;
#endif
    for (const auto& name : {secret, hal, daemon}) {
        assert(AuditCaller(name) == enabled);
        for (uid_t uid : {0, 1000, 1003, 1017, 1041, 1082, 2000, 2900, 9999, 10000}) {
            assert(CanAdd(uid, name, false) == (enabled && uid == kSystem));
            assert(!CanAdd(uid, name, true));
            assert(!CanAdd(uid, name + "2", false));
            assert(!CanAdd(uid, name + '\0', false));
            if (enabled) {
                assert(CanFind(uid, name) == (uid == kSystem || (name == secret && uid == kKeystore)));
            }
        }
    }
#ifdef CM17_GATEKEEPER
    struct Entry {
        struct {
            uid_t uid;
            pid_t debugPid;
        } ctx;
    };
    std::map<std::string, Entry> table;
    auto ok = [&](const std::string& name, pid_t pid) {
        return GatekeeperOwnerAllowed(table, name, kSystem, pid, false);
    };
    assert(!ok(hal, 11) && !ok(daemon, 12) && !ok(secret, 1) && ok(secret, 11));
    assert(!GatekeeperOwnerAllowed(table, secret, kSystem, 11, true));
    assert(!GatekeeperOwnerAllowed(table, secret, kKeystore, 11, false));
    table[secret] = {{kSystem, 11}};
    assert(!ok(secret, 11) && !ok(daemon, 12) && ok(hal, 11) && !ok(hal, 12));
    table[hal] = {{kSystem, 11}};
    assert(!ok(hal, 11) && !ok(daemon, 11) && ok(daemon, 12));
    table[secret].ctx.uid = 1017;
    assert(!ok(daemon, 12));
    table[secret].ctx.uid = kSystem;
    table[daemon] = {{kSystem, 12}};
    assert(!ok(daemon, 12) && !ok(daemon, 13));
    table.erase(secret);
    assert(!ok(secret, 13));
    assert(ok("audio", 13));
#endif
}

int main() {
    policy();
    assert(owners());
    gatekeeper();
}
