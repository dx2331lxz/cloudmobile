// Only built into the disposable r2 user-0 fixture. AIDL dispatch remains in keystore2.
use super::first_user_policy::{fresh, server, Phase, Session};
use crate::error::{Error, ErrorCode};
use android_hardware_security_keymint::aidl::android::hardware::security::keymint::{
    Algorithm::Algorithm, BlockMode::BlockMode, KeyParameter::KeyParameter,
    KeyParameterValue::KeyParameterValue as Value, KeyPurpose::KeyPurpose,
    PaddingMode::PaddingMode, SecurityLevel::SecurityLevel, Tag::Tag,
};
use android_system_keystore2::aidl::android::system::keystore2::{
    Domain::Domain, KeyDescriptor::KeyDescriptor, KeyMetadata::KeyMetadata,
};
use anyhow::{ensure, Result};
use binder::ThreadState;
use rustutils::android::system_properties::read;
use std::fs;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::sync::Mutex;

static SESSION: Mutex<Session> = Mutex::new(Session::empty());

// Runs in offline::validate, before DB_PATH is set or Binder is started.
pub(super) fn preflight() -> Result<()> {
    for var in [
        "CM17_BINDER_METADATA",
        "CM17_BINDER_LEVEL",
        "CM17_NAS_DEVICE_REFUSAL",
        "CM17_NAS_FIRST_USER",
    ] {
        ensure!(
            std::env::var(var).as_deref() == Ok("1"),
            "private deployment required"
        );
    }
    let dir = Path::new("/data/misc/keystore");
    let md = dir.symlink_metadata()?;
    ensure!(
        md.uid() == 1017
            && md.gid() == 1017
            && md.mode() & 0o7777 == 0o700
            && md.dev() == fs::metadata("/data")?.dev()
            && fresh(dir)?
            && read("ro.build.version.release")?.as_deref() == Some("17")
            && read("ro.cm17.boot_server")?.is_none()
            && read("sys.boot_completed")?.is_none()
            && read("dev.bootcomplete")?.is_none(),
        "fresh user-0 fixture required"
    );
    log::info!("CM17 first user blank preflight");
    Ok(())
}

fn check(ok: bool) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(Error::perm().into())
    }
}

fn caller() -> Result<()> {
    let pid = ThreadState::get_calling_pid();
    let uid = ThreadState::get_calling_uid();
    check(
        super::offline::active()
            && ThreadState::is_handling_transaction()
            && uid == 1000
            && pid > 1
            && read("ro.cm17.offline_system_server")?.as_deref() == Some("1"),
    )?;
    let pin = read("ro.cm17.boot_server")?.unwrap_or_default();
    let stat = fs::read_to_string(format!("/proc/{pid}/stat"))?;
    check(server(pid, uid, &pin, &stat))?;
    let system = read("sys.boot_completed")?;
    let device = read("dev.bootcomplete")?;
    let phase = SESSION.lock().unwrap().phase;
    check(phase.matches_boot(system.as_deref(), device.as_deref()))
}

fn lock_settings(key: &KeyDescriptor) -> bool {
    key.domain == Domain::SELINUX && key.nspace == 103 && key.blob.is_none()
}

fn key_id(key: &KeyDescriptor) -> bool {
    key.domain == Domain::KEY_ID && key.alias.is_none() && key.blob.is_none()
}

pub(crate) fn level(level: SecurityLevel) -> Result<()> {
    caller()?;
    check(level == SecurityLevel::TRUSTED_ENVIRONMENT)
}

// Match exactly the r2 KeyProtection and Cipher parameter sets, in any order.
fn parameters(params: &[KeyParameter], import: bool) -> Result<bool> {
    let mut seen = 0;
    for p in params {
        let bit = match (p.tag, &p.value) {
            (Tag::ALGORITHM, Value::Algorithm(Algorithm::AES)) => 1,
            (Tag::PURPOSE, Value::KeyPurpose(KeyPurpose::DECRYPT)) => 2,
            (Tag::BLOCK_MODE, Value::BlockMode(BlockMode::GCM)) => 4,
            (Tag::PADDING, Value::PaddingMode(PaddingMode::NONE)) => 8,
            (Tag::MIN_MAC_LENGTH, Value::Integer(96)) if import => 16,
            (Tag::NO_AUTH_REQUIRED, Value::BoolValue(true)) if import => 32,
            (Tag::ROLLBACK_RESISTANCE, Value::BoolValue(true)) if import => 64,
            (Tag::MAC_LENGTH, Value::Integer(128)) if !import => 16,
            (Tag::NONCE, Value::Blob(n)) if !import && n.len() == 12 => 32,
            _ => return Err(Error::perm().into()),
        };
        check(seen & bit == 0)?;
        seen |= bit;
    }
    check(seen == 63 || (import && seen == 127))?;
    Ok(seen == 127)
}

pub(crate) fn import(
    key: &KeyDescriptor,
    attest: Option<&KeyDescriptor>,
    params: &[KeyParameter],
    flags: i32,
    size: usize,
    security_level: SecurityLevel,
) -> Result<()> {
    level(security_level)?;
    check(lock_settings(key) && attest.is_none() && flags == 1 && size == 32)?;
    let rollback = parameters(params, true)?;
    let alias = key.alias.as_deref().ok_or_else(Error::perm)?;
    check(SESSION.lock().unwrap().start_import(alias, rollback))
}

pub(crate) fn imported(result: &Result<KeyMetadata>) -> Result<()> {
    let unavailable = matches!(
        result
            .as_ref()
            .err()
            .and_then(|e| e.downcast_ref::<Error>()),
        Some(Error::Km(ErrorCode::ROLLBACK_RESISTANCE_UNAVAILABLE))
    );
    let id = result
        .as_ref()
        .ok()
        .filter(|v| key_id(&v.key))
        .map(|v| v.key.nspace);
    SESSION.lock().unwrap().imported(id, unavailable);
    log::info!(
        "CM17 first user import ok={} rollback_unavailable={unavailable}",
        id.is_some()
    );
    check(result.is_err() || id.is_some())
}

pub(crate) fn initialize(user: i32, existing: bool, len: usize) -> Result<()> {
    caller()?;
    check(SESSION.lock().unwrap().initialize(user, existing, len))
}

pub(crate) fn initialized(ok: bool) {
    SESSION
        .lock()
        .unwrap()
        .complete(Phase::Initializing, Phase::Ready, ok);
    log::info!("CM17 first user initialized ok={ok}");
}

pub(crate) fn lookup(key: &KeyDescriptor) -> Result<()> {
    caller()?;
    check(lock_settings(key))?;
    let alias = key.alias.as_deref().ok_or_else(Error::perm)?;
    check(SESSION.lock().unwrap().read(alias))
}

pub(crate) fn retrieved(key: &KeyDescriptor, granted: bool) -> Result<()> {
    caller()?;
    let s = SESSION.lock().unwrap();
    check(
        !granted
            && s.phase == Phase::Reading
            && lock_settings(key)
            && key.alias.as_ref() == Some(&s.alias),
    )
}

pub(crate) fn decrypt(
    key: &KeyDescriptor,
    params: &[KeyParameter],
    forced: bool,
    security_level: SecurityLevel,
) -> Result<()> {
    level(security_level)?;
    check(!forced && key_id(key))?;
    parameters(params, false)?;
    check(SESSION.lock().unwrap().decrypt(key.nspace))
}

pub(crate) fn use_key(key: &KeyDescriptor, granted: bool) -> Result<()> {
    caller()?;
    check(
        !granted
            && lock_settings(key)
            && key.alias.is_none()
            && SESSION.lock().unwrap().phase == Phase::Decrypting,
    )
}

pub(crate) fn operation(size: usize, signature: bool) -> Result<()> {
    caller()?;
    check(size <= 256 && !signature && SESSION.lock().unwrap().phase == Phase::Decrypting)
}

pub(crate) fn finished(ok: bool) {
    SESSION
        .lock()
        .unwrap()
        .complete(Phase::Decrypting, Phase::Decrypted, ok);
    log::info!("CM17 first user operation ok={ok}");
}

pub(crate) fn unlock(user: i32, size: usize) -> Result<()> {
    caller()?;
    check(SESSION.lock().unwrap().unlock(user, size))
}
