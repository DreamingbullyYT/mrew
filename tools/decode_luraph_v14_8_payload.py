#!/usr/bin/env python3
"""Decode the embedded LPH% base-85 buffer in a Luraph v14.8 Luau file.

This performs only the visible string-to-buffer transformation from the sample.
It does not execute Lua/Luau code, interpret the VM, or recover the original source.
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path


OPEN = "[=["
CLOSE = "]=]"
MAGIC = "LPH%"


def decode_payload(source: str) -> bytes:
    start = source.find(OPEN)
    if start < 0:
        raise ValueError("could not find the long-bracket [=[ payload")
    end = source.find(CLOSE, start + len(OPEN))
    if end < 0:
        raise ValueError("could not find the matching ]=] payload terminator")
    if source.find(OPEN, start + len(OPEN)) >= 0:
        raise ValueError("multiple long-bracket blocks found; refusing ambiguous input")

    payload = source[start + len(OPEN) : end]
    if not payload.startswith(MAGIC):
        raise ValueError(f"unexpected payload marker: {payload[:4]!r}")

    # The protected decoder expands ASCII85's 'z' shorthand to five '!' digits.
    encoded = payload[len(MAGIC) :].replace("z", "!!!!!")
    if not encoded:
        raise ValueError("encoded payload is empty")
    if len(encoded) % 5:
        raise ValueError(f"encoded payload length {len(encoded)} is not divisible by 5")

    decoded = bytearray()
    for offset in range(0, len(encoded), 5):
        group = encoded[offset : offset + 5]
        digits = [ord(ch) - 33 for ch in group]
        if any(digit < 0 or digit >= 85 for digit in digits):
            raise ValueError(f"invalid base-85 character in group at offset {offset}")

        value = (
            digits[0] * 85**4
            + digits[1] * 85**3
            + digits[2] * 85**2
            + digits[3] * 85
            + digits[4]
        )
        if value > 0xFFFFFFFF:
            raise ValueError(f"32-bit overflow in group at offset {offset}")

        # The Luau decoder writes each decoded word with buffer.writeu32;
        # Luau's integer buffer operations use little-endian byte order.
        decoded.extend(value.to_bytes(4, byteorder="little", signed=False))

    return bytes(decoded)


def extract_printable_string_entries(data: bytes) -> list[tuple[int, str]]:
    """Best-effort scan for the payload's 0x11 + length + ASCII entries.

    This is not a full parser for the VM data format; results are candidates.
    """
    entries: list[tuple[int, str]] = []
    for offset in range(len(data) - 2):
        if data[offset] != 0x11:
            continue
        size = data[offset + 1]
        end = offset + 2 + size
        if size == 0 or end > len(data):
            continue
        raw = data[offset + 2 : end]
        if all(0x20 <= byte <= 0x7E for byte in raw):
            entries.append((offset, raw.decode("ascii")))
    return entries


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="protected .lua/.luau source file")
    parser.add_argument("-o", "--output", type=Path, help="decoded binary output path")
    parser.add_argument(
        "--strings-output",
        type=Path,
        help="optional TSV of printable 0x11-prefixed string candidates",
    )
    args = parser.parse_args()

    try:
        source = args.input.read_bytes().decode("latin-1")
        decoded = decode_payload(source)
    except (OSError, UnicodeError, ValueError) as exc:
        parser.error(str(exc))

    output = args.output or args.input.with_name(args.input.stem + ".lph.bin")
    output.write_bytes(decoded)
    print(f"[+] wrote {output} ({len(decoded)} bytes)")
    print(f"[+] sha256 {hashlib.sha256(decoded).hexdigest()}")

    if args.strings_output:
        entries = extract_printable_string_entries(decoded)
        rows = ["offset\tlength\tvalue"]
        rows.extend(f"{offset}\t{len(value)}\t{value}" for offset, value in entries)
        args.strings_output.write_text("\n".join(rows) + "\n", encoding="utf-8")
        print(f"[+] wrote {args.strings_output} ({len(entries)} candidate entries)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
