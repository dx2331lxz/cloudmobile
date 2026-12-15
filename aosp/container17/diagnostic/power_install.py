"""Extract only the r2 service declarations and tmpfs directory modes for this fixture."""

import hashlib
from pathlib import Path
import sys


STOCK = {
    "system_suspend": """service system_suspend /system/bin/hw/android.system.suspend-service
    class early_hal
    user system
    group system wakelock
    capabilities BLOCK_SUSPEND
""",
    "installd": """
service installd /system/bin/installd
    class main
    user root
    capabilities CHOWN DAC_OVERRIDE DAC_READ_SEARCH FOWNER FSETID KILL SETGID SETUID SYS_ADMIN
""",
}
DIRS = (
    "/data/misc/user 0771 root root",
    "/data/misc/installd 0700 root root",
    "/data/app 0771 system system encryption=Require",
    "/data/media 0550 media_rw media_rw encryption=None",
    "/data/misc_ce 0551 system misc encryption=None",
    "/data/misc_de 0551 system misc encryption=None",
    "/data/system_ce 0550 system system encryption=None",
    "/data/system_de 0550 system system encryption=None",
    "/data/user 0511 system system encryption=None",
    "/data/user_de 0511 system system encryption=None",
)


def checked(path, digest):
    data = path.read_bytes()
    if path.is_symlink() or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Different r2 input: {path}")
    return data


def service(name, text):
    block, sep, _ = text.partition("\non ")
    if not sep or block != STOCK[name] or text.count("service ") != 1:
        raise ValueError(f"Unexpected service declaration: {name}")
    return block.replace(" BLOCK_SUSPEND", "").replace(" DAC_READ_SEARCH", "")


def layout(text):
    paths = {d.split()[0] for d in DIRS}
    selected = [line.split() for line in text.splitlines() if line.strip().startswith("mkdir ")]
    selected = [words for words in selected if len(words) > 1 and words[1] in paths]
    if selected != [["mkdir", *d.split()] for d in DIRS]:
        raise ValueError("Unexpected r2 directory order, flags, mode or owner")
    # Only recreate the mode and ownership on the empty tmpfs. No FBE operations.
    return "".join("    " + " ".join(words[:5]) + "\n" for words in selected)


def prepare(system, work):
    source = system / "etc/init"
    rules = checked(source / "hw/init.rc", "e5d354b99480a14df80c6e28e7466dff3d322b52edd54e2b094e0eb4b2f4c7b7")
    dirs = layout(rules.decode())
    for name, exe, rc_digest, exe_digest in (
            ("system_suspend", "hw/android.system.suspend-service",
             "957c6d8bbce641fc3bf1c64fd38bd84e7ce223f9299646d84ff63402a595860b",
             "642d4df98bff758162855df1f7845fb8aaebd002e8b0128504e4ab072fa37eaa"),
            ("installd", "installd",
             "fcb59d1c3f8e49c5348d383805ca287b54c24d8f8fc3b70378078736676ed4a2",
             "ab4273457996f4c92f46a944a421c419534aa509dbe32054386e23849958573e")):
        checked(system / "bin" / exe, exe_digest)
        text = checked(source / (Path(exe).name + ".rc"), rc_digest).decode()
        output = work / (name + ".rc")
        with output.open("x") as stream:
            stream.write(service(name, text))
        output.chmod(0o644)
    with (work / "hw/init.rc").open("a") as stream:
        stream.write("\non init\n" + dirs)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
