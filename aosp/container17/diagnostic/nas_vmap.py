"""Read just the VMAP_STACK bit for the running Linux kernel on the NAS."""

import os
from pathlib import Path
import re
import stat


def setting(text):
    lines = [line for line in text.splitlines()
             if re.match(r"^(?:# )?CONFIG_VMAP_STACK\b", line)]
    if lines == ["CONFIG_VMAP_STACK=y"]:
        return "y"
    if lines == ["# CONFIG_VMAP_STACK is not set"]:
        return "n"
    raise ValueError("Missing, repeated or invalid VMAP_STACK setting")


def kernel_setting():
    release = os.uname().release
    if not re.fullmatch(r"[a-zA-Z0-9._+-]+", release):
        raise ValueError("Unexpected kernel release")
    path = Path("/boot") / ("config-" + release)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "r") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise ValueError("Expected a protected kernel configuration")
        return setting(stream.read())


if __name__ == "__main__":
    print(kernel_setting())
