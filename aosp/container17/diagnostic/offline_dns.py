"""Inputs and staged changes for the isolated r2 DNS diagnostics."""

from pathlib import Path
import re
import shutil

if __package__:
    from .composer_inputs import verify
else:
    from composer_inputs import verify


RESOLVER = Path("packages/modules/DnsResolver")
POLICY = Path("system/sepolicy/private")
LIB_SHA256 = "ee704d7d8fae04bcb27acb67e9aaa38dcf346478824d85408751c87f368d3c87"
AIDL_HASH = "be797c0b35262b405033f33534a9bc944c02017a"


PROXY_SHA256 = "3a7956ca3d5162a6a051994f0d058425af3dad4b0a2d2bf0cc3195fec528f261"
# Keep the Android wire format, including the raw signed word for resnsend.
HOST_FAILURE = "return cli->sendBinaryMsg(ResponseCode::DnsProxyOperationFailed, nullptr, 0);"
DENIALS = {
    "GetAddrInfoCmd": "int error = EAI_FAIL;\n        return cli->sendBinaryMsg("
                      "ResponseCode::DnsProxyOperationFailed, &error, sizeof(error));",
    "GetHostByAddrCmd": HOST_FAILURE,
    "GetHostByNameCmd": HOST_FAILURE,
    "ResNSendCommand": "return sendBE32(cli, -ECONNREFUSED) ? 0 : -1;",
    "GetDnsNetIdCommand": "return sendCodeAndBe32(cli, ResponseCode::DnsProxyQueryResult, -EACCES) ? 0 : -1;",
}


def denial_source(root):
    """Generate a separate TU. Never edit the source tree, stock APEX or joint listener."""
    proxy = root / "DnsProxyListener.cpp"
    verify(proxy, PROXY_SHA256)
    data = proxy.read_text()
    if data.count("::runCommand(") != len(DENIALS) or data.count("if (ADnsHelper_init()) abort();") != 1:
        raise ValueError("Unexpected r2 proxy dispatch or initialization")
    data = data.replace('#include "DnsProxyListener.h"', '#include "DnsProxyListener.h"\n#include "dns_denial.h"')
    ctor = "DnsProxyListener::DnsProxyListener()"
    # Only the singleton constructor writes this, before startListener creates any threads.
    data = data.replace(ctor, "static bool cm17DenyQueries = false;\n\n" + ctor)
    data = data.replace("if (ADnsHelper_init()) abort();", """const int status = ADnsHelper_init();
    if (status != 0) {
        LOG(ERROR) << "CM17 offline ADnsHelper_init status=" << status;
        if (!cm17::StandaloneDenial(status)) abort();
        cm17DenyQueries = true;
    }""")
    for command, reply in DENIALS.items():
        start = f"int DnsProxyListener::{command}::runCommand(SocketClient* cli, int argc, char** argv) {{"
        if data.count(start) != 1:
            raise ValueError(f"Missing r2 command {command}")
        # Intercept before argument logging, loopback special cases or worker creation.
        data = data.replace(start, start + "\n    if (cm17DenyQueries) {\n        " + reply + "\n    }")
    return data


def verify_sources(root):
    verify(root / "include/netd_resolv/resolv.h",
           "47b27cfd8dc5cc7682e9bf86725a254727cf86cea969075ee48cf70c4aee6edb")
    verify(root / "DnsResolver.cpp",
           "552311ddc9bb1b4c69410d190661681b2b900fe4c92f34c3e1ba2a93c85b4ff2")
    verify(root / "DnsResolverService.cpp",
           "4285a03bcc04d89b1857e2fb28ee4b9bf7de1c82a4cba2cdb73ba82fb6a49ca8")
    verify(root / "DnsResolverService.h",
           "96ec86dad9d8f13f3d53fe8aff860fbd7f62db73307274b1a442005beac82ff8")
    verify(root / "DnsProxyListener.h",
           "f36667bdfb86360b12afe1fcaeb6b2679bcfe8f4f552d79ca4d33fb30a81948b")


def verify_resolver(apex):
    # Check the API used to link and the distinct, original runtime library.
    verify_sources(RESOLVER)
    verify(Path("system/netd/server/netd.rc"),
           "ce5153357c8c000620e85b769da04808361139334a040a33899f33c93082beff")
    api = RESOLVER / "aidl_api/dnsresolver_aidl_interface/18/.hash"
    if api.is_symlink() or api.read_text().splitlines() != [AIDL_HASH]:
        raise ValueError("Unexpected r2 IDnsResolver")
    verify(apex / "lib64/libnetd_resolv.so", LIB_SHA256)


def app_access(source):
    marker = "        const bool allowed = cm17::CanFind(ctx.uid, name);"
    header = '#include "service_policy.h"'
    if (source.count(marker) != 1 or source.count(header) != 1 or "CurrentBootPackage" in source):
        raise ValueError("Unexpected staged access policy")
    audit = "static int cm17_audit = -1;"
    if source.count(audit) != 1:
        raise ValueError("Missing app audit descriptor")
    return source.replace(header, header + '\n#include "app_queries.h"').replace(audit, audit + r'''

enum class BootQuery { Find, Declared, Apex };

static bool AuditBootQuery(uid_t uid, pid_t pid, const std::string& name,
                           BootQuery query, bool published) {
    const auto pkg = cm17::CurrentBootPackage(uid);
    const bool find = query == BootQuery::Find;
    const bool apex = query == BootQuery::Apex;
    const bool bindingQuery = find && published && pid > 1 && pkg.empty() &&
            (name == "activity" || name == "permission_checker" || name == "appwidget" ||
             name == "overlay" || name == "device_lock" || name == "device_policy" ||
             name == "uri_grants" || (uid == 1073 && cm17::NetworkBootService(name)));
    const auto binding = bindingQuery
            ? cm17::CurrentBootBindingIdentity(uid) : cm17::BootBinding{};
    const bool bindingAllowed = binding.allows(name);
    const bool allowed = pid > 1 && (find ? published && (cm17::AppQuery(pkg, name) ||
                                                        bindingAllowed)
                                          : cm17::GraphicsMetadata(pkg, name, apex));
    const bool printable = name.size() <= 160 && name.find_first_not_of(
            "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/-") ==
            std::string::npos;
    if (cm17_audit < 0 || dprintf(cm17_audit,
            "%s %s uid=%u pid=%d pkg=%s allowed=%d%s%s\n",
            find ? "app find" : (apex ? "app apex" : "app declared"),
            printable ? name.c_str() : "invalid", uid, pid,
            pkg.empty() ? "unknown" : pkg.c_str(), allowed,
            bindingAllowed ? " binding=" : "",
            bindingAllowed ? binding.audit.c_str() : "") < 0) return false;
    return allowed;
}

bool FindBootService(uid_t uid, pid_t pid, const std::string& name, bool published) {
    return AuditBootQuery(uid, pid, name, BootQuery::Find, published);
}

bool QueryBootGraphics(uid_t uid, pid_t pid, const std::string& name, bool apex) {
    return AuditBootQuery(uid, pid, name, apex ? BootQuery::Apex : BootQuery::Declared, false);
}''')


def app_lookup(source):
    # canFindService also checks notification subscriptions and declared instance lists.
    # Grant access only inside tryGetBinder, after resolving a published handle.
    old = ("    if (!mAccess->canFind(ctx, name)) {\n"
           "        return os::ServiceWithMetadata();\n    }\n\n"
           "    if (!out && startIfNotFound) {")
    if source.count(old) != 1 or "FindBootService" in source:
        raise ValueError("Unexpected direct Binder lookup")
    return source.replace(old, """    if (UsingContainerUidPolicy() &&
        ((ctx.uid >= 10000 && ctx.uid <= 19999) ||
         (name == "activity" && (ctx.uid == 1001 || ctx.uid == 1068 || ctx.uid == 1073 ||
                                  ctx.uid == 2000)) ||
         (ctx.uid == 1001 && name == "permission_checker") ||
         (ctx.uid == 1073 && cm17::NetworkBootService(name)))) {
        if (!android::FindBootService(ctx.uid, ctx.debugPid, name, out != nullptr)) {
            return os::ServiceWithMetadata();
        }
    } else if (!mAccess->canFind(ctx, name)) {
        return os::ServiceWithMetadata();
    }

    // r2 statsd is a class main service, with no lazy "aidl/stats" interface.
    // Avoid spawning a thread for a start request that init cannot satisfy.
    if (!out && startIfNotFound && (name != "stats" || !UsingContainerUidPolicy())) {""")


def app_graphics_metadata(source):
    """Scope app metadata to two r2 VINTF methods. Leave canFindService itself intact."""
    if "QueryBootGraphics" in source:
        raise ValueError("Duplicate boot app graphics gate")
    for method, output, result, apex in (
        ("isDeclared", "accessorName", "isVintfDeclared(ctx, name)", "false"),
        ("updatableViaApex", "_accessorName", "getVintfUpdatableApex(name)", "true"),
    ):
        marker = f"Status ServiceManager::{method}("
        if source.count(marker) != 1:
            raise ValueError(f"Unexpected r2 {method} definition")
        start = source.index(marker)
        end = source.index("\n}", start)
        section = source[start:end]
        gate = (f"    if (auto status = canFindService(ctx, name, &{output}); !status.isOk()) {{\n"
                "        return status;\n    }")
        assignment = f"    *outReturn = {result};"
        if (section.count(gate) != 1 or section.count(assignment) != 1 or
                section.index(gate) > section.index(assignment)):
            raise ValueError(f"Unexpected r2 {method} access check or result")
        scoped = """    if (UsingContainerUidPolicy() && ctx.uid >= 10000 && ctx.uid <= 19999) {
        if (!android::QueryBootGraphics(ctx.uid, ctx.debugPid, name, %s) ||
            getVintfAccessorName(name).has_value()) {
            return Status::fromExceptionCode(Status::EX_SECURITY, "Graphics metadata denied.");
        }
    } else """ % apex + gate.lstrip()
        source = source[:start] + section.replace(gate, scoped) + source[end:]
    return source


def stage_manager(work, manager, access, *, nas_offline=False, gatekeeper=False, boot_apps=False):
    if boot_apps and not (gatekeeper and nas_offline):
        raise ValueError("Boot app queries require the NAS Gatekeeper fixture")
    if gatekeeper and not nas_offline:
        raise ValueError("Gatekeeper requires the offline NAS fixture")
    verify(POLICY / "netd.te", "feb66561db13032d5e062e29ce93267071be04349efbc98e8e00e382af822ec8")
    verify(POLICY / "service_contexts",
           "bfcc83bb392fb32466eabf918bae006e53d5384b9068b7d2ded0c7c6e32ec31f")
    verify(manager, "42d1494fc23fdeb7a65dc852c15d7ae0b700c620bdc38aeb0f592bca1c9d79ca")
    staged = work / access
    old = "cm17::CanFind(ctx.uid);"
    source = staged.read_text()
    if source.count(old) != 1:
        raise ValueError("Missing diagnostic lookup gate")
    source = source.replace(old, "cm17::CanFind(ctx.uid, name);")
    if boot_apps:
        source = app_access(source)
        shutil.copyfile(Path(__file__).with_name("nas") / "app_queries.h", staged.with_name("app_queries.h"))
    staged.write_text(source)

    # Apply only in addService, never in the SELinux path or a query for permission.
    source = manager.read_text()
    anchor = '#include "ServiceManager.h"'
    start = source.index("Status ServiceManager::addService(")
    pos = source.index("    auto ctx = mAccess->getCallingContext();\n", start)
    end = source.index("\n", pos) + 1
    gate = """    if (UsingContainerUidPolicy() &&
        !cm17::NetworkOwnerAllowed(mNameToService, name, ctx.debugPid, allowIsolated)) {
        return Status::fromExceptionCode(Status::EX_SECURITY, "Wrong offline service owner.");
    }
"""
    if nas_offline:
        gate += """    if (UsingContainerUidPolicy() &&
        !cm17::AudioOwnerAllowed(mNameToService, name, ctx.uid, ctx.debugPid, allowIsolated)) {
        return Status::fromExceptionCode(Status::EX_SECURITY, "Wrong offline audio owner.");
    }
"""
    if gatekeeper:
        gate += """    if (UsingContainerUidPolicy() &&
        !cm17::GatekeeperOwnerAllowed(mNameToService, name, ctx.uid, ctx.debugPid, allowIsolated)) {
        return Status::fromExceptionCode(Status::EX_SECURITY, "Wrong offline Gatekeeper owner.");
    }
"""
    source = source[:end] + gate + source[end:]
    headers = '\n#include "service_policy.h"'
    if boot_apps:
        source = app_graphics_metadata(app_lookup(source))
        headers += '\n#include "app_queries.h"'
    (work / manager).write_text(source.replace(anchor, anchor + headers))


def stage_rc(work):
    shutil.copyfile(Path(__file__).with_suffix(".rc"), work / "cm17-offline-dns.rc")


def verify_probes(server, owners, audit, results):
    """Compare the isolated check-dns clients to Binder's audit and final owner PIDs."""
    if server <= 1 or tuple(owners) != (server, server):
        raise ValueError("Both services must remain with the original listener")
    clients = (0, 1017, 2000, 10000, 1000)
    if set(results) != set(clients):
        raise ValueError("Incomplete DNS probe set")
    expected = [f"caller add {name} uid=0 pid={server} allowed=1" for name in ("netd", "dnsresolver")]
    seen = {server}
    for uid in clients:
        detail = f"version=18 hash={AIDL_HASH}" if uid == 1000 else "no handle"
        match = re.fullmatch(rf"dnsresolver uid={uid} pid=([1-9][0-9]*) {detail}", results[uid])
        if not match or int(match[1]) <= 1 or int(match[1]) in seen:
            raise ValueError(f"Unexpected DNS reply or client identity for UID {uid}")
        seen.add(int(match[1]))
        expected.append(f"caller find dnsresolver uid={uid} pid={match[1]} allowed={int(uid == 1000)}")
    prefixes = ("caller add netd ", "caller add dnsresolver ", "caller find dnsresolver ")
    if [line for line in audit if line.startswith(prefixes)] != expected:
        raise ValueError("Unexpected DNS publication, lookup identity, or ordering")
