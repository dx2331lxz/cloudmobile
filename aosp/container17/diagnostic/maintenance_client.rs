//! Direct AIDL control for the disposable Android service fixture only.
use android_security_maintenance::aidl::android::security::maintenance::IKeystoreMaintenance::IKeystoreMaintenance;
use binder::{ExceptionCode, IBinder};

fn main() {
    assert!(std::path::Path::new("/.dockerenv").exists());
    assert!(!std::path::Path::new("/dev/kvm").exists());
    assert!(std::path::Path::new("/system/bin/cm17-maintenance-test").exists());
    let mode = std::env::args().nth(1).expect("mode");
    let name = "android.security.maintenance";
    let mut handle = binder::check_service(name).expect("maintenance object");
    let ping = handle.ping_binder();
    println!("ping={ping:?}");
    let service = binder::check_interface::<dyn IKeystoreMaintenance>(name);
    if mode == "stock" {
        assert_eq!(ping, Err(binder::StatusCode::FAILED_TRANSACTION));
        assert!(service.is_err());
        println!("stock descriptor unavailable");
        return;
    }
    ping.expect("ordinary Binder transaction");
    let service = service.expect("maintenance descriptor");
    let status = match mode.as_str() {
        "query" => service.getAppUidsAffectedBySid(0, 0).map(|_| ()),
        "deny" | "early" => service.earlyBootEnded(),
        _ => panic!("invalid operation"),
    };
    if mode == "early" {
        status.expect("earlyBootEnded");
        println!("earlyBootEnded OK");
    } else {
        assert_eq!(status.expect_err("expected rejection").exception_code(), ExceptionCode::SECURITY);
        println!("{mode} EX_SECURITY");
    }
}
