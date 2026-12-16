"""One-shot platform storage for the temporary offline init fixture."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from container17.diagnostic.aconfig import select_init, verify_storage


class AconfigTests(unittest.TestCase):
    def test_only_platform_init_and_post_fs_directories(self):
        service = ("service system_aconfigd_platform_init /system/bin/aconfigd-system platform-init\n"
                   "    class core\n    user system\n    group system\n    oneshot\n"
                   "    disabled # does not start with the core class\n    file /dev/kmsg w\n")
        action = ("    mkdir /metadata/aconfig 0775 root system\n"
                  "    mkdir /metadata/aconfig/flags 0770 root system\n"
                  "    mkdir /metadata/aconfig/maps 0775 root system\n"
                  "    mkdir /metadata/aconfig/boot 0775 root system\n"
                  "    exec_start system_aconfigd_platform_init\n")
        stock = (service + "\nservice unrelated /system/bin/aconfigd-system start-socket\n\n"
                 "on post-fs\n" + action + "\non property:sys.boot_completed=1\n    rm /other\n")
        self.assertEqual(select_init(stock), (service, action))
        for bad in (stock + stock, stock.replace("user system", "user root"),
                    stock.replace("0770", "0777"), stock.replace("oneshot", "socket unwanted"),
                    stock.replace("    exec_start", "    start unwanted\n    exec_start")):
            with self.assertRaises(ValueError):
                select_init(bad)

    def test_all_platform_maps_and_values_match_the_read_only_product(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "metadata/aconfig"
            for part in ("system", "system_ext", "product", "vendor"):
                for original, sub, ext in (("package.map", "maps", "package.map"), ("flag.map", "maps", "flag.map"),
                                           ("flag.val", "boot", "val"), ("flag.info", "boot", "info"),
                                           ("flag.val", "flags", "val"), ("flag.info", "flags", "info")):
                    for path in (root / part / "etc/aconfig" / original, data / sub / f"{part}.{ext}"):
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes((part + original).encode())
            self.assertEqual(len(verify_storage(root, root)), 24)
            target = data / "boot/system.val"
            for payload in (b"", b"overridden", None):
                if payload is None:
                    target.unlink()
                else:
                    target.write_bytes(payload)
                with self.assertRaises(ValueError):
                    verify_storage(root, root)
            target.symlink_to(root / "system/etc/aconfig/flag.val")
            with self.assertRaises(ValueError):
                verify_storage(root, root)
