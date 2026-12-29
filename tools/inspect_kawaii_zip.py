#!/usr/bin/env python3
"""Static inventory for a Kawaii/Roblox Android package ZIP.

Uses Python's standard library only. Does not install, execute, or modify the APK.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import io
import json
import re
import struct
import zipfile
from pathlib import Path


class BinaryXml:
    def __init__(self, data: bytes):
        self.data = data
        self.strings: list[str] = []

    def u16(self, offset: int) -> int:
        return struct.unpack_from("<H", self.data, offset)[0]

    def u32(self, offset: int) -> int:
        return struct.unpack_from("<I", self.data, offset)[0]

    def _length8(self, offset: int) -> tuple[int, int]:
        first = self.data[offset]
        if first & 0x80:
            return ((first & 0x7F) << 8) | self.data[offset + 1], offset + 2
        return first, offset + 1

    def _length16(self, offset: int) -> tuple[int, int]:
        first = self.u16(offset)
        if first & 0x8000:
            return ((first & 0x7FFF) << 16) | self.u16(offset + 2), offset + 4
        return first, offset + 2

    def _parse_string_pool(self, offset: int) -> None:
        count = self.u32(offset + 8)
        flags = self.u32(offset + 16)
        strings_start = self.u32(offset + 20)
        is_utf8 = bool(flags & 0x100)
        offsets = [self.u32(offset + 28 + i * 4) for i in range(count)]
        for relative in offsets:
            cursor = offset + strings_start + relative
            if is_utf8:
                _, cursor = self._length8(cursor)
                byte_count, cursor = self._length8(cursor)
                value = self.data[cursor : cursor + byte_count].decode("utf-8", "replace")
            else:
                char_count, cursor = self._length16(cursor)
                value = self.data[cursor : cursor + char_count * 2].decode("utf-16le", "replace")
            self.strings.append(value)

    def _string(self, index: int) -> str | None:
        if index == 0xFFFFFFFF or index >= len(self.strings):
            return None
        return self.strings[index]

    def elements(self) -> list[tuple[str, dict[str, object]]]:
        if len(self.data) < 8:
            raise ValueError("Manifest is too short to be Android binary XML")
        root_type, _, root_size = struct.unpack_from("<HHI", self.data, 0)
        if root_type != 0x0003 or root_size > len(self.data):
            raise ValueError("AndroidManifest.xml is not valid binary XML")

        out: list[tuple[str, dict[str, object]]] = []
        offset = 8
        while offset + 8 <= root_size:
            chunk_type, header_size, chunk_size = struct.unpack_from("<HHI", self.data, offset)
            if chunk_size < header_size or offset + chunk_size > root_size:
                raise ValueError(f"Invalid binary XML chunk at 0x{offset:x}")
            if chunk_type == 0x0001:
                self._parse_string_pool(offset)
            elif chunk_type == 0x0102:
                name = self._string(self.u32(offset + 20)) or "?"
                attribute_start = self.u16(offset + 24)
                attribute_size = self.u16(offset + 26)
                attribute_count = self.u16(offset + 28)
                attrs: dict[str, object] = {}
                cursor = offset + 16 + attribute_start
                for index in range(attribute_count):
                    item = cursor + index * attribute_size
                    attr_name = self._string(self.u32(item + 4)) or f"attr_{index}"
                    raw_value = self._string(self.u32(item + 8))
                    data_type = self.data[item + 15]
                    value_data = self.u32(item + 16)
                    if raw_value is not None:
                        value: object = raw_value
                    elif data_type == 0x03:
                        value = self._string(value_data) or ""
                    elif data_type == 0x12:
                        value = bool(value_data)
                    elif data_type == 0x10:
                        value = value_data
                    elif data_type == 0x11:
                        value = hex(value_data)
                    else:
                        value = f"resource/type=0x{data_type:02x} data={hex(value_data)}"
                    attrs[attr_name] = value
                out.append((name, attrs))
            offset += chunk_size
        return out


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dex_sort_key(name: str) -> tuple[int, int]:
    if name == "classes.dex":
        return (0, 1)
    match = re.search(r"classes(\d+)\.dex", name)
    return (0, int(match.group(1))) if match else (1, 0)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="package ZIP containing base.apk")
    args = parser.parse_args()
    if not args.archive.is_file():
        parser.error(f"file not found: {args.archive}")

    archive_bytes = args.archive.read_bytes()
    print(f"Archive: {args.archive}")
    print(f"Archive size: {len(archive_bytes):,} bytes")
    print(f"Archive SHA-256: {sha256(archive_bytes)}")

    with zipfile.ZipFile(args.archive) as outer:
        apk_paths = [
            name for name in outer.namelist()
            if name.endswith("/base.apk") or name == "base.apk"
        ]
        if len(apk_paths) != 1:
            raise SystemExit(f"Expected exactly one base.apk; found {len(apk_paths)}")
        apk_data = outer.read(apk_paths[0])

    print(f"APK entry: {apk_paths[0]}")
    print(f"APK size: {len(apk_data):,} bytes")
    print(f"APK SHA-256: {sha256(apk_data)}")

    with zipfile.ZipFile(io.BytesIO(apk_data)) as apk:
        elements = BinaryXml(apk.read("AndroidManifest.xml")).elements()
        for wanted in ("manifest", "uses-sdk", "application"):
            for name, attrs in elements:
                if name == wanted:
                    print(f"Manifest {wanted}: {json.dumps(attrs, ensure_ascii=False, sort_keys=True)}")

        dex_names = sorted(
            (name for name in apk.namelist() if re.fullmatch(r"classes\d*\.dex", name)),
            key=dex_sort_key,
        )
        print(f"DEX files ({len(dex_names)}):")
        needles = re.compile(
            rb"Kawaii|kawaiilua|hookfunction|hookmetamethod|identifyexecutor|Kawaii-MCP|"
            rb"Compatibility Mode|Autoexec|Fast flags|RobloxScripts",
            re.IGNORECASE,
        )
        for dex_name in dex_names:
            dex = apk.read(dex_name)
            hits = [
                raw.decode("latin1", "replace")
                for raw in re.findall(rb"[ -~]{6,}", dex)
                if needles.search(raw)
            ]
            print(f"  {dex_name}: {len(dex):,} bytes; {len(hits)} matching string(s)")
            for value in hits[:12]:
                print(f"    {value[:180]}")

        reference_path = "assets/ai/kawaii-api-reference.json"
        if reference_path in apk.namelist():
            reference = json.loads(apk.read(reference_path))
            categories = collections.Counter(
                item.get("category", "(uncategorized)")
                for item in reference.get("functions", [])
            )
            print(
                "Kawaii API reference: "
                f"{reference.get('function_count')} functions, "
                f"{reference.get('alias_count')} aliases, "
                f"{reference.get('public_path_count')} public paths; "
                f"date={reference.get('date')}"
            )
            for category, count in categories.most_common():
                print(f"  {category}: {count}")

        origins_path = "assets/content/kawaii-dui/ORIGINS.json"
        if origins_path in apk.namelist():
            origins = json.loads(apk.read(origins_path))
            delta_items = [name for name, source in origins.items() if "Delta" in source]
            print(f"Kawaii DUI assets with Delta provenance listed: {len(delta_items)}")
            for name in delta_items:
                print(f"  {name}: {origins[name]}")


if __name__ == "__main__":
    raise SystemExit(main())
