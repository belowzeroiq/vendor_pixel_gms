#!/usr/bin/env python3
#
# SPDX-FileCopyrightText: The PixelOS Project
# SPDX-License-Identifier: Apache-2.0
#

import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_APEX_NAME = 'com.google.android.extservices.apex'
_APEX_SEARCH_PATHS = [
    'system/apex',
    'system/system/apex',
]


def _sha1(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def main():
    if len(sys.argv) < 2:
        print('Missing source', file=sys.stderr)
        sys.exit(1)

    src = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('common')
    script_dir = Path(__file__).resolve().parent

    apex_path = None
    for search in _APEX_SEARCH_PATHS:
        candidate = src / search / _APEX_NAME
        if candidate.is_file():
            apex_path = candidate
            break

    if apex_path is None:
        print('APEX file not found in expected locations!', file=sys.stderr)
        sys.exit(1)

    with tempfile.TemporaryDirectory() as tmpdir_str:
        tmpdir = Path(tmpdir_str)

        subprocess.run(
            ['apktool', 'd', str(apex_path), '-o', str(tmpdir / 'out')],
            check=False, capture_output=True,
        )
        subprocess.run(
            ['7z', 'e', str(tmpdir / 'out' / 'unknown' / 'original_apex'),
             f'-o{tmpdir / "extracted_apex"}'],
            check=False, capture_output=True,
        )
        subprocess.run(
            ['7z', 'e', str(tmpdir / 'extracted_apex' / 'apex_payload.img'),
             f'-o{tmpdir}'],
            check=False, capture_output=True,
        )

        apk_dst = out / 'proprietary' / 'system' / 'priv-app' / 'GoogleExtServices'
        apk_dst.mkdir(parents=True, exist_ok=True)
        shutil.copy(tmpdir / 'GoogleExtServices.apk', apk_dst / 'GoogleExtServices.apk')

        xml_name = 'privapp_allowlist_com.google.android.ext.services.xml'
        xml_dst = out / 'proprietary' / 'system' / 'etc' / 'permissions'
        xml_dst.mkdir(parents=True, exist_ok=True)
        shutil.copy(tmpdir / xml_name, xml_dst / xml_name)

    prop_files = script_dir / 'proprietary-files.txt'
    if prop_files.is_file():
        apk_sha1 = _sha1(apk_dst / 'GoogleExtServices.apk')
        xml_sha1 = _sha1(xml_dst / xml_name)
        text = prop_files.read_text()
        text = re.sub(
            r'system/priv-app/GoogleExtServices/GoogleExtServices\.apk.*',
            f'system/priv-app/GoogleExtServices/GoogleExtServices.apk'
            f';OVERRIDES=ExtServices;PRESIGNED|{apk_sha1}',
            text,
        )
        text = re.sub(
            r'system/etc/permissions/privapp_allowlist_com\.google\.android\.ext\.services\.xml.*',
            f'system/etc/permissions/privapp_allowlist_com.google.android.ext.services.xml|{xml_sha1}',
            text,
        )
        prop_files.write_text(text)

    print('Updated GoogleExtServices!')


if __name__ == '__main__':
    main()
