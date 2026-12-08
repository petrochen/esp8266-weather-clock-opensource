#!/usr/bin/env python3
"""Exercise the packager CLI on copies of a stock BIN and its real build artifacts."""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile


def main():
    binary, elf2bin = (Path(arg).resolve() for arg in sys.argv[1:])
    packager = Path(__file__).resolve().parents[1] / 'tools/package_firmware.py'
    original = binary.read_bytes()
    # Use the pinned core's implementation as the independent reference encoder.
    add_crc = runpy.run_path(str(elf2bin))['add_crc']
    with tempfile.TemporaryDirectory() as tmp:
        image = Path(tmp) / 'candidate.bin'
        output = Path(tmp) / 'package'
        command = [sys.executable, str(packager), str(image), '--elf', str(binary.with_suffix('.elf')),
                   '--revision', 'local-validation', '--output', str(output)]

        def reject(reason):
            result = subprocess.run(command + ['--release'], capture_output=True, text=True)
            if result.returncode == 0 or reason not in result.stderr or output.exists():
                raise AssertionError(f'Expected rejection before packaging: {reason}. {result.stderr}')

        # Cover the stored CRC, the bootloader, application data and trailing checksum.
        for offset in (4116, 32, 4120, -1):
            damaged = bytearray(original)
            damaged[offset] ^= 1
            image.write_bytes(damaged)
            reject('image CRC mismatch')

        # Give both ESP image headers an 80 MHz flash clock and a valid CRC.
        fast_flash = bytearray(original)
        for offset in (3, 4096 + 3):
            fast_flash[offset] |= 0x0f
        image.write_bytes(fast_flash)
        add_crc(str(image))
        reject('40 MHz flash image')
        subprocess.run(command, check=True)
        if 'Flash frequency: 80 MHz' not in (output / 'BUILD_INFO.txt').read_text().splitlines():
            raise AssertionError('Local package must report its actual flash frequency')
    print('PASS: whole-image CRC, release flash frequency and local 80 MHz packaging')


if __name__ == '__main__':
    main()
