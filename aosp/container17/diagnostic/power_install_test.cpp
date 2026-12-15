// Compile against both the previous manager header and the expanded fixture.
#include "service_policy.h"

#include <string>

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    const std::string mode(argv[1]);
    if (mode != "baseline" && mode != "power-install") return 2;
    const bool enabled = mode == "power-install";
    for (std::string name : {"suspend_control", "suspend_control_internal",
                             "android.system.suspend.ISystemSuspend/default", "installd"}) {
        if (cm17::ShouldAudit(name) != enabled) return 3;
        for (uid_t uid : {0, 999, 1000, 1001, 1017, 1036, 2000, 2900, 10000}) {
            const bool allow = enabled && uid == (name == "installd" ? 0u : 1000u);
            for (bool self : {false, true}) {
                if (cm17::CanAdd(uid, name, self) != allow) return 4;
                for (auto other : {"x" + name, name + "2", name + "/default",
                                   name.substr(0, name.size() - 1), name + std::string(1, '\0')}) {
                    if (cm17::CanAdd(uid, other, self)) return 5;
                }
            }
        }
    }
    return 0;
}
