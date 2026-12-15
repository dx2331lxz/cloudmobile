"""Check inode metadata in memory on hosts without Linux mounts."""

from io import BytesIO
import tarfile
import unittest

from container17.link_metadata import copy_archive


class ArchiveTests(unittest.TestCase):
    @staticmethod
    def android_layout(target="/system/etc", include_config=True):
        source = BytesIO()
        with tarfile.open(fileobj=source, mode="w") as tar:
            for path, link in [("./etc", target), ("./init", "/system/bin/init")]:
                member = tarfile.TarInfo(path)
                member.type, member.linkname = tarfile.SYMTYPE, link
                member.mode, member.gid = 0o750, 2000
                tar.addfile(member)
            if include_config:
                for path in ["./system/etc", "./system/etc/init"]:
                    member = tarfile.TarInfo(path)
                    member.type, member.mode = tarfile.DIRTYPE, 0o755
                    tar.addfile(member)
                for path in ["init/hw.rc", "hosts", "passwd", "resolv.conf", "mtab", "hostname"]:
                    tar.addfile(tarfile.TarInfo("./system/etc/" + path))
        source.seek(0)
        return source

    def test_android_docker_paths(self):
        result = BytesIO()
        copy_archive(self.android_layout(), result)
        result.seek(0)
        with tarfile.open(fileobj=result) as tar:
            self.assertTrue(tar.getmember("./etc").isdir())
            self.assertEqual(tar.getmember("./etc").mode, 0o755)
            self.assertEqual(tar.getmember("./init").gid, 2000)
            self.assertEqual(tar.getmember("./init").mode, 0o777)
            self.assertEqual(tar.getmember("./init").linkname, "/system/bin/init")
            self.assertEqual({m.name for m in tar if m.name.startswith("./etc/")}, {"./etc/init", "./etc/passwd"})
            link = tar.getmember("./etc/init")
            self.assertTrue(link.issym())
            self.assertEqual((link.linkname, link.mode), ("/system/etc/init", 0o777))
            self.assertTrue(tar.getmember("./system/etc/hosts").isfile())

    def test_etc_regular_files_support_nofollow(self):
        source, result = self.android_layout(), BytesIO()
        with tarfile.open(fileobj=source, mode="a") as tar:
            for name in ("cgroups.json", "task_profiles.json"):
                item = tarfile.TarInfo("./system/etc/" + name)
                item.uid, item.gid, item.mode, item.size = 1000, 2000, 0o640, 2
                tar.addfile(item, BytesIO(b"{}"))
        source.seek(0)
        copy_archive(source, result)
        result.seek(0)
        with tarfile.open(fileobj=result) as tar:
            for name in ("cgroups.json", "task_profiles.json"):
                item = tar.getmember("./etc/" + name)
                self.assertTrue(item.islnk(), "O_NOFOLLOW rejects a final symlink")
                self.assertEqual(item.linkname, "./system/etc/" + name)
                self.assertEqual((item.uid, item.gid, item.mode), (1000, 2000, 0o640))
                self.assertEqual(tar.extractfile(item).read(), b"{}")

    def test_reject_unexpected_etc(self):
        for source in (self.android_layout("/tmp"), self.android_layout(include_config=False)):
            with self.assertRaises(ValueError):
                copy_archive(source, BytesIO())

    def test_offline_protolog_archive_changes_one_alias(self):
        from container17.diagnostic.protolog import relink
        source = self.android_layout()
        with tarfile.open(fileobj=source, mode="a") as tar:
            for name in ("cgroups.json", "core.protolog.pb", "task_profiles.json", "other.protolog.pb"):
                item = tarfile.TarInfo("./system/etc/" + name)
                item.size = 3
                item.pax_headers["SCHILY.xattr.security.selinux"] = "system_file\0"
                tar.addfile(item, BytesIO(b"abc"))
        source.seek(0)
        baseline, result = BytesIO(), BytesIO()
        copy_archive(source, baseline)
        original = baseline.getvalue()
        relink(baseline, result)
        self.assertEqual(baseline.getvalue(), original)
        result.seek(0)
        with tarfile.open(fileobj=result) as tar:
            alias = tar.getmember("./etc/core.protolog.pb")
            self.assertTrue(alias.issym())
            self.assertEqual((alias.linkname, alias.mode), ("/system/etc/core.protolog.pb", 0o777))
            self.assertEqual(tar.extractfile("./system/etc/core.protolog.pb").read(), b"abc")
            for name in ("cgroups.json", "task_profiles.json", "other.protolog.pb"):
                self.assertTrue(tar.getmember("./etc/" + name).islnk())
            self.assertEqual(result.getvalue()[:alias.offset], original[:alias.offset])
            self.assertEqual(result.getvalue()[alias.offset_data:], original[alias.offset_data:])
        with self.assertRaises(ValueError):
            relink(result, BytesIO())

    def test_offline_protolog_rejects_ambiguous_or_untrusted_aliases(self):
        from container17.diagnostic.protolog import relink
        name = "./etc/core.protolog.pb"
        target = "./system/etc/core.protolog.pb"
        for link, count, kind in [(target, 0, "ok"), (target, 2, "ok"), ("./data/core.protolog.pb", 1, "ok"),
                                  (target, 1, "missing"), (target, 1, "symlink"), (target, 1, "extra")]:
            source = BytesIO()
            with tarfile.open(fileobj=source, mode="w") as tar:
                item = tarfile.TarInfo(target)
                if kind == "symlink":
                    item.type, item.linkname = tarfile.SYMTYPE, "/data/fake"
                    tar.addfile(item)
                elif kind != "missing":
                    item.size = 1
                    tar.addfile(item, BytesIO(b"x"))
                for _ in range(count):
                    alias = tarfile.TarInfo(name)
                    alias.type, alias.linkname = tarfile.LNKTYPE, link
                    tar.addfile(alias)
                if kind == "extra":
                    other = tarfile.TarInfo("./etc/other")
                    other.type, other.linkname = tarfile.LNKTYPE, name
                    tar.addfile(other)
            with self.subTest(link=link, count=count, kind=kind), self.assertRaises(ValueError):
                relink(source, BytesIO())

    def test_only_same_inode_gets_original_capability(self):
        key = "SCHILY.xattr.security.capability"
        value = bytes.fromhex("0100000280000000000000000000000000000000")
        source, result = BytesIO(), BytesIO()
        with tarfile.open(fileobj=source, mode="w") as tar:
            name = "./system/bin/" + "a" * 115
            init = tarfile.TarInfo(name)
            init.pax_headers[key] = value.decode("utf-8", "surrogateescape")
            init.pax_headers["SCHILY.xattr.security.selinux"] = "u:object_r:init_exec:s0\0"
            init.size = 4
            tar.addfile(init, BytesIO(b"test"))
            tar.addfile(tarfile.TarInfo("plain"))
            for filename, kind, link in [
                ("alias", tarfile.LNKTYPE, name), ("another", tarfile.LNKTYPE, name),
                ("plain-hardlink", tarfile.LNKTYPE, "plain"), ("symlink", tarfile.SYMTYPE, name),
            ]:
                entry = tarfile.TarInfo(filename)
                entry.type = kind
                entry.linkname = link
                tar.addfile(entry)
        source.seek(0)
        copy_archive(source, result)
        result.seek(0)
        with tarfile.open(fileobj=result) as tar:
            self.assertEqual(tar.extractfile(name).read(), b"test")
            self.assertEqual(tar.getmember(name).pax_headers["SCHILY.xattr.security.selinux"],
                             "u:object_r:init_exec:s0\0")
            for filename in (name, "alias", "another"):
                actual = tar.getmember(filename).pax_headers[key]
                self.assertEqual(actual.encode("utf-8", "surrogateescape"), value)
            for filename in ("plain", "plain-hardlink", "symlink"):
                self.assertNotIn(key, tar.getmember(filename).pax_headers)
