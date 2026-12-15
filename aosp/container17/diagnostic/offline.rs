// Compiled only into the disposable diagnostic keystore2, in a copy of maintenance.rs.
use super::{ModuleInfo, OctetString};
use anyhow::{Context, Result, ensure};
use bssl_crypto::digest;
use rustutils::android::system_properties;
use std::fs;
use std::path::Path;
use std::sync::OnceLock;

static INVENTORY: OnceLock<Vec<(String, i64)>> = OnceLock::new();

pub(crate) fn active() -> bool {
    INVENTORY.get().is_some()
}

fn mount_mode(table: &str, path: &str, mode: &str, kind: Option<&str>) -> bool {
    let mut rows = table.lines().filter(|line| line.split_whitespace().nth(4) == Some(path));
    let Some(row) = rows.next() else { return false };
    rows.next().is_none()
        && row.split_whitespace().nth(5).is_some_and(|v| v.split(',').any(|s| s == mode))
        && kind.is_none_or(|k| row.split_once(" - ").and_then(|p| p.1.split_whitespace().next()) == Some(k))
}

fn attr<'a>(line: &'a str, prefix: &str) -> Result<&'a str> {
    // Only called after exact byte comparison with the fully checked build input.
    line.split_once(prefix).and_then(|p| p.1.split_once('"')).map(|p| p.0).context("attribute")
}

fn validate() -> Result<Vec<(String, i64)>> {
    ensure!(std::env::args().skip(1).eq(["/data/misc/keystore", "--cm17-offline"]), "arguments");
    ensure!(Path::new("/.dockerenv").exists() && !Path::new("/dev/kvm").try_exists()?, "container");
    ensure!(!fs::read_to_string("/proc/filesystems")?.contains("selinuxfs"), "SELinux host");
    ensure!(system_properties::read("ro.build.type")?.as_deref() == Some("userdebug"), "build");
    ensure!(system_properties::read("ro.product.name")?.as_deref() == Some("cloudmobile_x86_64"), "product");
    let mount = fs::read_to_string("/proc/self/mountinfo")?;
    let manifest = "/vendor/etc/vintf/manifest.xml";
    let hal = "/vendor/bin/hw/android.hardware.security.keymint-service.nonsecure";
    ensure!(mount_mode(&mount, manifest, "ro", None) && mount_mode(&mount, hal, "ro", None)
        && fs::read(manifest)? == include_bytes!("cm17-vintf.xml")
        && hex::encode(digest::Sha256::hash(&fs::read(hal)?)) == include_str!("hal.sha256"),
        "unverified KeyMint deployment");
    ensure!(mount_mode(&mount, "/", "ro", None)
        && mount_mode(&mount, "/apex", "ro", None)
        && mount_mode(&mount, "/system/bin/keystore2", "ro", None)
        && mount_mode(&mount, "/data", "rw", Some("tmpfs")), "mount mode");
    ensure!(!mount.lines().any(|line| line.split_whitespace().nth(4)
        .is_some_and(|p| p.starts_with("/apex/") || p.starts_with("/data/"))), "nested mounts");
    let xml = fs::read_to_string("/apex/apex-info-list.xml")?;
    ensure!(xml == include_str!("apex-info-list.xml"), "unexpected APEX XML");
    let mut pins = include_str!("manifests.txt").lines();
    let mut result = Vec::new();
    for line in xml.lines().filter(|s| s.trim_start().starts_with("<apex-info ")) {
        let name = attr(line, " moduleName=\"")?;
        let version = attr(line, " versionCode=\"")?.parse::<i64>()?;
        let (expected, hash) = pins.next().and_then(|p| p.split_once(' ')).context("missing pin")?;
        ensure!(name == expected && version > 0, "module mismatch");
        let dir = Path::new("/apex").join(name);
        let pb = dir.join("apex_manifest.pb");
        ensure!(!dir.is_symlink() && !pb.is_symlink()
            && hex::encode(digest::Sha256::hash(&fs::read(pb)?)) == hash, "payload mismatch");
        result.push((name.to_owned(), version));
    }
    ensure!(!result.is_empty() && pins.next().is_none()
        && fs::read_dir("/apex")?.count() == result.len() + 1, "package set mismatch");
    Ok(result)
}

pub(super) fn init() {
    // The original binary and init rules never supply this opt-in.
    if std::env::args().nth(2).as_deref() == Some("--cm17-offline") {
        let entries = validate().expect("CM17 offline preflight failed");
        INVENTORY.set(entries).expect("CM17 duplicate inventory");
    }
}

pub(super) fn modules() -> Result<Vec<ModuleInfo>> {
    INVENTORY.get().context("offline inventory unavailable")?.iter().map(|(n, v)| {
        let name = OctetString::new(n.as_bytes()).map_err(|_| anyhow::anyhow!("module name"))?;
        Ok(ModuleInfo { name, version: *v })
    }).collect()
}

pub(super) fn authorize(early_boot: bool) -> binder::Result<()> {
    if !active() {
        return Ok(());
    }
    let uid = binder::ThreadState::get_calling_uid();
    let pid = binder::ThreadState::get_calling_pid();
    let allowed = early_boot && uid == 0 && binder::ThreadState::is_handling_transaction();
    log::info!("CM17 maintenance uid={uid} early={early_boot} allowed={allowed} pid={pid}");
    if !allowed {
        return Err(binder::Status::new_exception(binder::ExceptionCode::SECURITY, None));
    }
    Ok(())
}
