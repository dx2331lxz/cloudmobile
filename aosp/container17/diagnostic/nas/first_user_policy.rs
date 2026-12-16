// Only metadata is retained. The key, operation data and derived secrets never enter this state.
#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Phase {
    Empty,
    Importing,
    Retry,
    Imported,
    Initializing,
    Ready,
    Reading,
    Decrypting,
    Decrypted,
    Done,
    Failed,
}

impl Phase {
    // r2 finishBooting publishes both properties before calling onBootComplete.
    // Keep creation and the first user transition in disjoint windows.
    pub fn matches_boot(self, system: Option<&str>, device: Option<&str>) -> bool {
        match self {
            Self::Empty | Self::Retry | Self::Imported => system.is_none() && device.is_none(),
            Self::Ready | Self::Reading | Self::Decrypting | Self::Decrypted => {
                system == Some("1") && device == Some("1")
            }
            _ => false,
        }
    }
}

pub(super) struct Session {
    pub phase: Phase,
    pub alias: String,
    pub id: Option<i64>,
    secret_len: usize,
}

impl Session {
    pub const fn empty() -> Self {
        Self {
            phase: Phase::Empty,
            alias: String::new(),
            id: None,
            secret_len: 0,
        }
    }

    pub fn start_import(&mut self, alias: &str, rollback: bool) -> bool {
        let Some(suffix) = alias.strip_prefix("synthetic_password_") else {
            return false;
        };
        if suffix.is_empty()
            || suffix.len() > 16
            || suffix.starts_with('0')
            || !suffix
                .bytes()
                .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
        {
            return false;
        }
        match self.phase {
            Phase::Empty if rollback => self.alias = alias.to_owned(),
            Phase::Retry if !rollback && self.alias == alias => {}
            _ => return false,
        }
        self.phase = Phase::Importing;
        true
    }

    pub fn imported(&mut self, id: Option<i64>, unavailable: bool) {
        self.phase = match (self.phase, id, unavailable) {
            (Phase::Importing, Some(_), false) => {
                self.id = id;
                Phase::Imported
            }
            (Phase::Importing, None, true) => Phase::Retry,
            _ => Phase::Failed,
        };
    }

    pub fn initialize(&mut self, user: i32, existing: bool, len: usize) -> bool {
        if self.phase != Phase::Imported || user != 0 || existing || !matches!(len, 32 | 64) {
            return false;
        }
        self.secret_len = len;
        self.phase = Phase::Initializing;
        true
    }

    pub fn complete(&mut self, expected: Phase, next: Phase, success: bool) {
        self.phase = if self.phase == expected && success {
            next
        } else {
            Phase::Failed
        };
    }

    pub fn read(&mut self, alias: &str) -> bool {
        if self.phase != Phase::Ready || alias != self.alias {
            return false;
        }
        self.phase = Phase::Reading;
        true
    }

    pub fn decrypt(&mut self, id: i64) -> bool {
        if self.phase != Phase::Reading || self.id != Some(id) {
            return false;
        }
        self.phase = Phase::Decrypting;
        true
    }

    pub fn unlock(&mut self, user: i32, len: usize) -> bool {
        if self.phase != Phase::Decrypted || user != 0 || len != self.secret_len {
            return false;
        }
        self.phase = Phase::Done;
        true
    }
}

pub(super) fn server(pid: i32, uid: u32, pin: &str, stat: &str) -> bool {
    if pid <= 1 || uid != 1000 {
        return false;
    }
    let prefix = format!("{pid} (system_server) ");
    let Some(tail) = stat.strip_prefix(&prefix) else {
        return false;
    };
    let mut it = tail.split_whitespace();
    let (Some(parent), Some(start)) = (it.nth(1), it.nth(17)) else {
        return false;
    };
    parent.parse::<i32>().is_ok_and(|p| p > 1)
        && start.parse::<u64>().is_ok_and(|t| t > 0)
        && pin == format!("{pid}:{parent}:{start}")
}

pub(super) fn fresh(path: &std::path::Path) -> std::io::Result<bool> {
    Ok(path.symlink_metadata()?.is_dir() && path.read_dir()?.next().is_none())
}

#[cfg(test)]
mod tests {
    use super::*;
    const NAME: &str = "synthetic_password_aa12";

    #[test]
    fn match_first_boot_stage() {
        for phase in [Phase::Empty, Phase::Retry, Phase::Imported] {
            assert!(phase.matches_boot(None, None));
            assert!(!phase.matches_boot(Some("1"), Some("1")));
        }
        for phase in [
            Phase::Ready,
            Phase::Reading,
            Phase::Decrypting,
            Phase::Decrypted,
        ] {
            assert!(phase.matches_boot(Some("1"), Some("1")));
            for invalid in [None, Some("0"), Some(""), Some("true"), Some("11")] {
                assert!(!phase.matches_boot(invalid, Some("1")));
                assert!(!phase.matches_boot(Some("1"), invalid));
                assert!(!phase.matches_boot(invalid, invalid));
            }
        }
        for phase in [
            Phase::Importing,
            Phase::Initializing,
            Phase::Failed,
            Phase::Done,
        ] {
            assert!(!phase.matches_boot(None, None));
            assert!(!phase.matches_boot(Some("1"), Some("1")));
        }
    }

    #[test]
    fn one_session() {
        let mut s = Session::empty();
        for invalid in [
            "",
            "synthetic_password_",
            "synthetic_password_0",
            "synthetic_password_A",
            "synthetic_password_11111111111111111",
            "other_a",
            "synthetic_password_../",
        ] {
            assert!(!s.start_import(invalid, true));
        }
        assert!(!s.start_import(NAME, false));
        assert!(!s.initialize(0, false, 32));
        assert!(s.start_import(NAME, true));
        assert!(!s.start_import(NAME, true));
        s.imported(None, true);
        assert!(!s.start_import("synthetic_password_1", false));
        assert!(!s.start_import(NAME, true));
        assert!(s.start_import(NAME, false));
        s.imported(Some(-15), false);
        assert!(!s.start_import(NAME, true));
        assert!(!s.initialize(0, true, 32));
        assert!(!s.initialize(1, false, 32));
        assert!(!s.initialize(0, false, 0));
        assert!(s.initialize(0, false, 32));
        assert!(!s.initialize(0, false, 32));
        s.complete(Phase::Initializing, Phase::Ready, true);
        assert!(!s.unlock(0, 32));
        assert!(!s.read("synthetic_password_1"));
        assert!(!s.decrypt(-15));
        assert!(s.read(NAME));
        assert!(!s.decrypt(15));
        assert!(s.decrypt(-15));
        s.complete(Phase::Decrypting, Phase::Decrypted, true);
        assert!(!s.unlock(1, 32));
        assert!(!s.unlock(0, 64));
        assert!(s.unlock(0, 32));
        assert!(!s.unlock(0, 32));
        assert!(!s.read(NAME));
    }

    #[test]
    fn failure_is_terminal() {
        let mut s = Session::empty();
        assert!(s.start_import(NAME, true));
        s.imported(None, false);
        assert!(!s.start_import(NAME, false));
        let mut s = Session::empty();
        assert!(s.start_import(NAME, true));
        s.imported(Some(4), false);
        assert!(s.initialize(0, false, 64));
        s.complete(Phase::Initializing, Phase::Ready, false);
        assert!(!s.read(NAME) && !s.initialize(0, false, 64));
        s.complete(Phase::Decrypting, Phase::Decrypted, true);
        assert!(!s.unlock(0, 64));
    }

    #[test]
    fn reject_replacement() {
        let stat = "21 (system_server) S 15 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 564 0\n";
        assert!(server(21, 1000, "21:15:564", stat));
        for uid in [0, 1017, 2000, 10001] {
            assert!(!server(21, uid, "21:15:564", stat));
        }
        for pin in ["21:14:564", "21:15:565", "22:15:564", "", "21:15:564:0"] {
            assert!(!server(21, 1000, pin, stat));
        }
    }

    #[test]
    fn refuse_existing_data() {
        let path = std::env::current_dir().unwrap().join("blank");
        std::fs::create_dir(&path).unwrap();
        assert!(fresh(&path).unwrap());
        std::fs::write(path.join(".existing"), []).unwrap();
        assert!(!fresh(&path).unwrap());
    }
}
