"""Host-only validation of synthetic namespace observations. No mounts or devices."""

from unittest import TestCase

from container17.diagnostic.mount_views import validate


class MountViewsTest(TestCase):
    def setUp(self):
        self.rows = [
            dict(pid=11, user=1, mnt=10, pidns=5, files=[], effective=0),
            dict(pid=12, user=2, mnt=20, pidns=5, files=[], effective=1 << 21),
            dict(pid=13, user=2, mnt=21, pidns=5, files=["one"], effective=0),
            dict(pid=14, user=2, mnt=22, pidns=5, files=["two"], effective=0),
        ]

    def test_private_views(self):
        validate(self.rows)

    def test_reject_leaks_and_bad_identities(self):
        for index, field, value in (
                (0, "files", ["one"]), (1, "files", ["two"]), (2, "files", ["one", "two"]),
                (3, "files", []), (3, "files", ["one"]), (1, "user", 1), (2, "user", 1),
                (1, "mnt", 10), (3, "mnt", 21), (3, "pid", 13), (2, "pidns", 6),
                (2, "effective", 1 << 21), (0, "effective", 1 << 21)):
            with self.subTest(index=index, field=field), self.assertRaises(ValueError):
                rows = [r.copy() for r in self.rows]
                rows[index][field] = value
                validate(rows)
