#!/usr/bin/env python3
"""Package a verified binary with a version/revision name and SHA-256 checksum."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import struct

from elftools.common.exceptions import ELFError
from elftools.elf.elffile import ELFFile

from prepare_update_channel import RELEASE_PROFILE, validate_release_flash


def validate_image(binary):
    # ESP8266 Arduino 3.1.2 elf2bin writes these words at the start of irom.
    length_offset = 4096 + 16
    if len(binary) < length_offset + 8 or binary[0] != 0xe9:
        raise ValueError('Expected an uncompressed ESP8266 Arduino firmware BIN')
    length, expected_crc = struct.unpack_from('<II', binary, length_offset)
    if length != len(binary):
        raise ValueError('ESP8266 image length mismatch')

    # CRC-32/MPEG-2 over the entire image, with both patched words set to zero.
    data = bytearray(binary)
    struct.pack_into('<II', data, length_offset, 0, 0)
    crc = 0xffffffff
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            polynomial = 0x04c11db7 if crc & 0x80000000 else 0
            crc = ((crc << 1) ^ polynomial) & 0xffffffff
    if crc != expected_crc:
        raise ValueError('ESP8266 image CRC mismatch')


def filesystem_size(binary, elf_path):
    """Match the ESP8266 Arduino application segments before trusting its linker symbols."""
    with elf_path.open('rb') as stream:
        elf = ELFFile(stream)
        sections = ('.irom0.text', '.text', '.text1', '.data', '.rodata')
        offset = 4096  # The first sector contains eboot.
        magic, count, mode, size_freq, entry = struct.unpack_from('<BBBBI', binary, offset)
        if (magic, count, entry) != (0xe9, len(sections), elf.header.e_entry) or binary[2:4] != bytes([mode, size_freq]):
            raise ValueError('BIN application header does not match the ESP8266 build')
        offset += 8
        for name in sections:
            section = elf.get_section_by_name(name)
            address, length = struct.unpack_from('<II', binary, offset)
            offset += 8
            if section is None or (address, length) != (section['sh_addr'], section['sh_size']):
                raise ValueError(f'BIN and ELF disagree on {name}')
            # elf2bin patches image length and CRC into the first two irom words.
            skip = 8 if name == '.irom0.text' else 0
            if binary[offset + skip:offset + length] != section.data()[skip:]:
                raise ValueError(f'BIN and ELF disagree on {name}')
            offset += length

        symbols = elf.get_section_by_name('.symtab')
        bounds = []
        for name in ('_FS_start', '_FS_end'):
            matches = symbols.get_symbol_by_name(name) if symbols else None
            if not matches or len(matches) != 1:
                raise ValueError(f'ELF must contain a fixed filesystem layout ({name})')
            bounds.append(matches[0]['st_value'])
        return bounds[1] - bounds[0]


def cpu_mhz(database):
    for entry in json.loads(database.read_text()):
        if Path(entry['file']).name == 'core_esp8266_main.cpp':
            argv = entry.get('arguments') or shlex.split(entry['command'])
            for flag in reversed(argv):
                match = re.fullmatch(r'-DF_CPU=(80000000|160000000)[uUlL]*', flag)
                if match:
                    return int(match[1]) // 1_000_000
    raise ValueError(f'No supported ESP8266 core CPU setting in {database}')


def build_metadata(binary, elf, commands):
    versions = set(re.findall(rb'TJ-56-654 NTP Clock with OTA v([A-Za-z0-9][A-Za-z0-9._-]*)\x00', binary))
    if len(versions) != 1:
        raise ValueError('Expected one unambiguous Weather Clock startup version in the BIN')
    modes = {0: 'QIO', 1: 'QOUT', 2: 'DIO', 3: 'DOUT'}
    flash_kib = {0: 512, 1: 256, 2: 1024, 3: 2048, 4: 4096, 8: 8192, 9: 16384}.get(binary[3] >> 4)
    flash_mhz = {0: 40, 1: 26, 2: 20, 15: 80}.get(binary[3] & 0x0f)
    if not flash_kib or not flash_mhz or binary[2] not in modes:
        raise ValueError('Unsupported ESP8266 flash header')
    fs = filesystem_size(binary, elf)
    if fs < 0 or fs > flash_kib * 1024 or fs % 1024:
        raise ValueError('Invalid filesystem bounds in ELF')
    flash = f'{flash_kib // 1024}MB' if flash_kib >= 1024 else f'{flash_kib}KB'
    target = f'ESP-01S, {flash} / {fs // 1024}KB filesystem, {modes[binary[2]]}, {cpu_mhz(commands)} MHz'
    return versions.pop().decode('ascii'), target, flash_mhz


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('binary', type=Path)
parser.add_argument('--release', action='store_true', help='Require the published release channel hardware profile')
parser.add_argument('--revision', required=True, help='Git commit or local-<source-digest> for unpublished changes')
parser.add_argument('--output', type=Path, default=Path('build/artifacts'))
parser.add_argument('--elf', type=Path, help='Matching application ELF (defaults to sibling .elf)')
parser.add_argument('--compile-commands', type=Path, help='Compile database from the build (defaults to compile_commands.json beside ELF)')
args = parser.parse_args()
if not re.fullmatch(r'[a-zA-Z0-9-]{7,64}', args.revision):
    parser.error('revision must be 7-64 letters, digits or hyphens')
elf = args.elf or args.binary.with_suffix('.elf')
try:
    binary = args.binary.read_bytes()
    validate_image(binary)
    if args.release:
        validate_release_flash(binary)
    version, profile, flash_mhz = build_metadata(binary, elf, args.compile_commands or elf.with_name('compile_commands.json'))
    if args.release and profile != RELEASE_PROFILE:
        raise ValueError(f'Expected release target: {RELEASE_PROFILE}')
except (OSError, ValueError, ELFError, struct.error, KeyError) as error:
    parser.error(str(error))
revision = args.revision if args.revision.startswith('local-') else args.revision[:12]
name = f'weather_clock-v{version}-{revision}.bin'
args.output.mkdir(parents=True, exist_ok=True)
target = args.output / name
target.write_bytes(binary)
digest = hashlib.sha256(binary).hexdigest()
(args.output / 'SHA256SUMS').write_text(f'{digest}  {name}\n')
(args.output / 'BUILD_INFO.txt').write_text(f'Firmware: {version}\nRevision: {args.revision}\nTarget: {profile}\nFlash frequency: {flash_mhz} MHz\nUse the .bin in the Firmware upload field. No filesystem image is needed.\n')
print(target)
