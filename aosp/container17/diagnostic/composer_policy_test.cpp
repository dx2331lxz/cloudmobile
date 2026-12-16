// Compile once against the original policy and once against the staged header.
#include <service_policy.h>

#include <string>

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    const std::string mode(argv[1]);
    const bool artd = mode == "artd" || mode == "joint-netd";
    const bool supervision = mode == "supervision" || artd;
    const bool power = mode == "power-hal" || supervision;
    const bool health = mode == "health" || power;
    const bool joint = mode == "joint" || health;
    const bool listener = mode == "netd-listener" || mode == "joint-netd";
    if (cm17::AuditCaller("network_management") != (listener && joint)) return 31;
    if (mode != "baseline" && mode != "composer" && mode != "minigbm" && !joint && !listener) return 2;
    if (cm17::ShouldAudit("netd") != listener || cm17::AuditCaller("netd") != listener) return 27;
    for (uid_t uid : {0, 1000, 1017, 1051, 1082, 2000, 2900, 9999, 10000, 100000}) {
        for (bool self : {false, true}) {
            if (cm17::CanAdd(uid, "netd", self) != (listener && uid == 0)) return 28;
            if (!listener) continue;
            for (auto other : {"Netd", "netd ", " netd", "netd/default", "netd_listener", "dnsresolver",
                               "mdns", "android.system.net.netd.INetd/default", "network_management"}) {
                bool platform = other == std::string_view("network_management") ||
                                other == std::string_view("netd_listener");
                if (cm17::CanAdd(uid, other, self) != (platform && joint && uid == 1000)) return 29;
            }
            if (cm17::CanAdd(uid, std::string("netd\0", 5), self)) return 30;
        }
    }
    if (cm17::AuditCaller("artd") != artd || cm17::ShouldAudit("artd") != artd ||
        cm17::CanFind(1082) || cm17::CanList(1082)) return 22;
    for (uid_t uid : {0, 1000, 1017, 1081, 1082, 1083, 2000, 2900, 9999, 10000, 101082}) {
        for (bool self : {false, true}) {
            if (cm17::CanAdd(uid, "artd", self) != (artd && uid == 1082)) return 23;
            for (auto other : {"artd_pre_reboot", "dexopt_chroot_setup", "art", "artd2", "ARTD",
                               " artd", "artd ", "artd/default", "com.android.server.art.IArtd"}) {
                if (cm17::CanAdd(uid, other, self)) return 24;
            }
            if (cm17::CanAdd(uid, std::string("artd\0", 5), self)) return 25;
        }
    }
    for (auto name : {"manager", "vold", "installd", "supervision", "display", "android.security.apc"}) {
        if (cm17::CanAdd(1082, name, false)) return 26;
    }
    if (cm17::AuditCaller("supervision") != supervision || cm17::ShouldAudit("supervision") != supervision) return 19;
    const std::string powerName("android.hardware.power.IPower/default");
    if (cm17::AuditCaller(powerName) != power || cm17::ShouldAudit(powerName) != power ||
        cm17::AuditCaller("performance_hint") != power) return 13;
    if (cm17::CanFind(9999) || cm17::CanList(9999)) return 14;
    for (uid_t uid : {0, 999, 1000, 1001, 1017, 2000, 2900, 9998, 9999, 10000}) {
        for (bool self : {false, true}) {
            if (cm17::CanAdd(uid, "supervision", self) != (supervision && uid == 1000)) return 20;
            for (auto name : {"supervision2", "Supervision", "supervision/default", " supervision",
                              "ranging", "android.system.vmtethering.IVmTethering"}) {
                if (cm17::CanAdd(uid, name, self)) return 21;
            }
            if (cm17::CanAdd(uid, powerName, self) != (power && uid == 9999)) return 15;
            if (cm17::CanAdd(uid, "performance_hint", self) != (joint && uid == 1000)) return 16;
            for (const auto& other : {powerName + "2", powerName + "/default", "x" + powerName,
                                      powerName.substr(0, powerName.size() - 1), powerName + std::string(1, '\0')}) {
                if (cm17::CanAdd(uid, other, self)) return 17;
            }
            if (cm17::CanAdd(uid, "android.hardware.power.IPower/other", self)) return 18;
        }
    }
    for (auto name : {"SurfaceFlinger", "SurfaceFlingerAIDL", "display"}) {
        if (cm17::AuditCaller(name) != joint) return 7;
    }
    for (const std::string name : {"android.hardware.health.IHealth/default", "batteryproperties"}) {
        if (cm17::AuditCaller(name) != health || cm17::ShouldAudit(name) != health) return 9;
        for (uid_t uid : {0, 999, 1000, 1001, 1017, 2000, 2900, 9999, 10000}) {
            for (bool self : {false, true}) {
                if (cm17::CanAdd(uid, name, self) != (health && uid == 1000)) return 10;
                for (const auto& other : {name + "2", name + "/default", "x" + name,
                                          name.substr(0, name.size() - 1), name + std::string(1, '\0')}) {
                    if (cm17::CanAdd(uid, other, self)) return 11;
                }
                if (cm17::CanAdd(uid, "android.hardware.health.IHealth/other", self)) return 12;
            }
        }
    }
    for (const std::string name : {"android.hardware.graphics.composer3.IComposer/default",
                                   "android.hardware.graphics.allocator.IAllocator/default"}) {
        const bool enabled = joint || mode == "minigbm" || (mode == "composer" && name == cm17::kComposer);
        if (cm17::ShouldAudit(name) != enabled || cm17::AuditCaller(name) != enabled) return 3;
        for (uid_t uid : {0, 999, 1000, 1001, 1003, 1017, 1036, 2000, 2900, 9999, 10000}) {
            for (bool self : {false, true}) {
                if (cm17::CanAdd(uid, name, self) != (enabled && uid == 1000)) return 4;
                for (const auto& other : {"x" + name, name + "2", name + "/default",
                                          name.substr(0, name.size() - 1), name + std::string(1, '\0')}) {
                    if (cm17::CanAdd(uid, other, self)) return 5;
                }
                for (auto other : {"android.hardware.graphics.composer3.IComposer/Default",
                                   "android.hardware.graphics.composer3.IComposer/other",
                                   "android.hardware.graphics.allocator.IAllocator/Default",
                                   "android.hardware.graphics.allocator.IAllocator/other",
                                   "android.hardware.graphics.composer3.IComposer"}) {
                    if (cm17::CanAdd(uid, other, self)) return 6;
                }
                for (const std::string other : {"installd", "suspend_control", "system_server_dumper", "display"}) {
                    const bool allowed = joint && uid == (other == "installd" ? 0u : 1000u);
                    if (cm17::CanAdd(uid, other, self) != allowed) return 8;
                }
            }
        }
    }
    return 0;
}
