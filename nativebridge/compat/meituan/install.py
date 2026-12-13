"""Install a verified build or restore its original file on a ReDroid host."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess


ORIGINAL = 'd7d1ca4594aa7e0879f6fb185451cf91758ca7ac37b4040fd1adf5c1b507064c'
VERIFIED = 'b1589845fe4e067efbd124fdc6ac9a56059ff9d66398db03c7379bf4209d2060'
PACKAGE = 'com.sankuai.meituan'
TARGET = f'/data/data/{PACKAGE}/files/dynlib/arm64-v8a/libmquic.so'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['install', 'restore'])
    parser.add_argument('backup', type=Path, help='Original library outside Android')
    parser.add_argument('--patched', type=Path, help='Tested patched library')
    parser.add_argument('--container', default='cloudmobile-redroid-android-1')
    args = parser.parse_args()

    def shell(command, data=None):
        return subprocess.check_output([
            'docker', 'exec', '-i', args.container, '/system/bin/sh', '-ec', command,
        ], input=data or b'')

    def digest():
        return shell(f'sha256sum {TARGET}').decode().split()[0]

    install = args.action == 'install'
    source = args.patched if install else args.backup
    if source is None:
        parser.error('Install requires --patched')
    previous, expected = (ORIGINAL, VERIFIED) if install else (VERIFIED, ORIGINAL)
    content = source.read_bytes()
    if sha256(content).hexdigest() != expected:
        parser.error('Unverified input; refusing to replace the installed library')
    current = digest()
    if current == expected:
        print(f'Already in requested state: {current}')
        return
    if current != previous:
        parser.error('Unknown installed library; check the app version before proceeding')
    shell(f'am force-stop {PACKAGE}')
    if digest() != previous:
        parser.error('Library changed during shutdown')
    if install:
        if not args.backup.exists():
            original = shell(f'cat {TARGET}')
            if sha256(original).hexdigest() != ORIGINAL:
                parser.error('Cannot verify original library')
            with args.backup.open('xb') as stream:
                stream.write(original)
        if sha256(args.backup.read_bytes()).hexdigest() != ORIGINAL:
            parser.error('Invalid backup; refusing to overwrite it')

    # Write beside the original so the final rename is atomic on the data volume.
    shell(f'''
        target={TARGET}
        test -f "$target" && test ! -L "$target" || exit 1
        temp=$(mktemp "$target.XXXXXX")
        trap 'rm -f "$temp"' EXIT
        cp -p "$target" "$temp"
        cat > "$temp"
        test "$(sha256sum "$temp" | cut -d ' ' -f 1)" = {expected}
        test "$(stat -c '%u:%g:%a' "$temp")" = "$(stat -c '%u:%g:%a' "$target")"
        test "$(sha256sum "$target" | cut -d ' ' -f 1)" = {previous}
        mv "$temp" "$target"
    ''', content)
    if digest() != expected:
        raise RuntimeError('Unexpected library digest after replacement')
    print(f'{args.action} complete: {expected}')


if __name__ == '__main__':
    main()
