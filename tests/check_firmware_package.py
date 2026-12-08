#!/usr/bin/env python3
"""Check an actual package against the expected build and its original firmware."""
import argparse
import hashlib
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('package', type=Path)
parser.add_argument('original', type=Path)
parser.add_argument('--version', required=True)
parser.add_argument('--revision', required=True)
parser.add_argument('--target', required=True)
args = parser.parse_args()

info = (args.package / 'BUILD_INFO.txt').read_text().splitlines()
assert info[:3] == [f'Firmware: {args.version}', f'Revision: {args.revision}', f'Target: {args.target}'], info
revision = args.revision if args.revision.startswith('local-') else args.revision[:12]
name = f'weather_clock-v{args.version}-{revision}.bin'
original = args.original.read_bytes()
assert (args.package / name).read_bytes() == original, 'Packaged BIN differs from the original'
digest = hashlib.sha256(original).hexdigest()
assert (args.package / 'SHA256SUMS').read_text() == f'{digest}  {name}\n'
print(f'PASS: {name}, {len(original)} bytes, {args.target}')
