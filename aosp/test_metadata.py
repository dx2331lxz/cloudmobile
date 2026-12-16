"""Check that a service lookup, a failed IPC or a partial audit cannot pass as success."""

import unittest

from container17.diagnostic.metadata_evidence import validate, validate_odsign


class MetadataTests(unittest.TestCase):
    def odsign_records(self):
        def audit(name, code, allowed):
            return (f"12-15 00:00:00.000 28 45 I CM17Binder: android.system.keystore2.IKeystore{name} "
                    f"uid=0 pid=211 sid=0 code={code} allow={allowed}")

        error = "12-15 00:00:00.000 211 211 E odsign  : "
        failed = error + "Could not create keystore key: Failed to initialize keystore key."
        return ([audit("Service", 1, 0), failed],
                [audit("Service", 1, 1), audit("Service", 2, 0), audit("SecurityLevel", 2, 0),
                 error + "Failed to create new HMAC key: Status(-1, EX_TRANSACTION_FAILED): 'PERMISSION_DENIED'",
                 failed])

    def test_odsign_control_and_real_denials(self):
        control, active = self.odsign_records()
        for enabled, rows in [(False, control), (True, active)]:
            validate_odsign(28, 211, enabled, rows)
            for bad in [rows[1:], rows[:-1], rows + rows, rows[::-1], active if not enabled else control]:
                with self.assertRaises(ValueError):
                    validate_odsign(28, 211, enabled, bad)

    def test_odsign_requires_matching_remote_transactions(self):
        _, rows = self.odsign_records()
        for old, new in [("28 45", "29 45"), ("pid=211", "pid=212"), ("uid=0", "uid=1000"),
                         ("sid=0", "sid=1"), ("allow=0", "allow=1"), ("SecurityLevel", "Service"),
                         ("code=2", "code=3"), ("211 211", "210 210"),
                         ("PERMISSION_DENIED", "FAILED_TRANSACTION")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                validate_odsign(28, 211, True, [line.replace(old, new) for line in rows])

    def setUp(self):
        self.clients = {}
        self.records = []
        identities = [("android.system.keystore2.IKeystoreService", 10),
                      ("android.security.apc.IProtectedConfirmation", 3),
                      ("android.security.authorization.IKeystoreAuthorization", 8),
                      ("android.security.metrics.IKeystoreMetrics", 1),
                      ("android.security.maintenance.IKeystoreMaintenance", 0),
                      ("android.security.legacykeystore.ILegacyKeystore", 0)]
        for uid, pid in [(0, 101), (1000, 102), (1017, 103)]:
            self.clients[uid] = []
            for descriptor, methods in identities:
                name = descriptor.rsplit(".", 1)[0] if methods != 10 else descriptor + "/default"
                self.clients[uid].append(f"{name} uid={uid} ping=0 descriptor_tx=0 exact=1 pid={pid}")
                if not methods:
                    continue
                calls = [int.from_bytes(code, "big") for code in (b"_PNG", b"_NTF")]
                blocked = [*range(1, methods + 1), 0xffffff, 0xfffffe, int.from_bytes(b"_DMP", "big"), *calls]
                for allow, codes in [(1, calls), (0, blocked)]:
                    for code in codes:
                        self.records.append(f"12-15 00:00:00.000   28  45 I CM17Binder: {descriptor} "
                                            f"uid={uid} pid={pid} sid=0 code={code} allow={allow}")

    def test_complete_only(self):
        validate(28, self.clients, self.records)
        for bad in (self.records[1:], self.records + [self.records[-1]], self.records[:-1], []):
            with self.assertRaises(ValueError):
                validate(28, self.clients, bad)

    def test_reject_wrong_identity_or_grant(self):
        for old, new in [("pid=103", "pid=10"), ("uid=1017", "uid=0"), ("sid=0", "sid=1"),
                         ("allow=0", "allow=1"), ("28  45", "29  45"), ("metrics.", "metrics2.")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                validate(28, self.clients, [*self.records[:-1], self.records[-1].replace(old, new)])

    def test_failed_transaction_is_not_a_rejection(self):
        self.clients[0][0] = self.clients[0][0].replace("ping=0", "ping=-2147483646")
        with self.assertRaises(ValueError):
            validate(28, self.clients, self.records)

    def test_generated_client_needs_separate_denial(self):
        level = "uid=0 gid=1000 pid=110 status=-1 handle=0"
        records = self.records + [line.replace("pid=101", "pid=110") for line in self.records[1:3]]
        validate(28, self.clients, records, level)
        for wrong in (level.replace("handle=0", "handle=1"), level.replace("110", "101"),
                      level.replace("status=-1", "status=-2147483646")):
            with self.assertRaises(ValueError):
                validate(28, self.clients, records, wrong)
        with self.assertRaises(ValueError):
            validate(28, self.clients, records[:-1], level)

    def child_records(self):
        reports, rows = [], self.records.copy()
        for uid, pid in [(1000, 110), (1017, 111), (0, 112)]:
            def record(code, allowed, child=False, oneway=False):
                name = "IKeystoreSecurityLevel" if child else "IKeystoreService"
                rows.append(f"12-15 00:00:01.000 28 43 I CM17Binder: android.system.keystore2.{name} "
                            f"uid={uid} pid={0 if oneway else pid} sid=0 code={code} allow={allowed}" +
                            (" oneway" if oneway else ""))

            ping, descriptor, dump = [int.from_bytes(code, "big") for code in (b"_PNG", b"_NTF", b"_DMP")]
            record(descriptor, 1)
            report = f"uid={uid} gid=1000 pid={pid}"
            if uid != 0:
                reports.append(report + " status=-1 handle=0")
                record(1, 0)
                continue
            reports.append(report + " status=0 handle=1 ping=0 exact=1")
            for _ in range(6):
                record(1, 0)
            record(1, 1)
            record(ping, 1, True)
            record(descriptor, 1, True)
            for code in [1, 2, 3, 4, 5, 6, 7, 0xfffffe, 0xffffff, dump, ping, descriptor]:
                record(code, 0, True)
            record(ping, 0, True, True)
        return reports, rows

    def test_child_restrictions_and_oneway_audit(self):
        reports, rows = self.child_records()
        validate(28, self.clients, rows, children=reports)
        for wrong in (rows[:-1], rows + rows[-1:], rows[:-2] + rows[-1:],
                      [line.replace("pid=0 sid", "pid=111 sid") for line in rows],
                      [line.replace("IKeystoreSecurityLevel", "IKeystoreService") for line in rows]):
            with self.assertRaises(ValueError):
                validate(28, self.clients, wrong, children=reports)

    def test_no_child_for_other_callers(self):
        reports, rows = self.child_records()
        for index, old, new in [(0, "handle=0", "handle=1"), (1, "status=-1", "status=0"),
                                (2, "pid=112", "pid=111"), (2, "exact=1", "exact=0")]:
            bad = reports.copy()
            bad[index] = bad[index].replace(old, new)
            with self.assertRaises(ValueError):
                validate(28, self.clients, rows, children=bad)
        for i, line in enumerate(rows):
            if "IKeystoreSecurityLevel" in line and "allow=0" in line:
                bad = rows.copy()
                bad[i] = line.replace("allow=0", "allow=1")
                with self.assertRaises(ValueError):
                    validate(28, self.clients, bad, children=reports)
