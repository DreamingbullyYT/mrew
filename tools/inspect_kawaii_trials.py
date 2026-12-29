#!/usr/bin/env python3
"""Inspect Kawaii's Free trials schema and UI strings from classes4.dex.

Accepts classes4.dex, the Kawaii APK, or the original package ZIP. This is a
static DEX metadata reader: it does not install or execute the application.
Only Python's standard library is required. It deliberately reports only
trial-related JSON keys, enum states and user-facing strings.
"""
from __future__ import annotations

import argparse
import io
import os
import struct
import zipfile

APK_SUFFIX = "/base.apk"
U2_CLASS = "Lsu/paramore/kawaiilua/ui/u2;"
TRIAL_UI_CLASS = "Lsu/paramore/kawaiilua/ui/t2$b0;"
PAGE_CLASS = "Lsu/paramore/kawaiilua/ui/t2;"


def uleb(data: bytes, pos: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        if pos >= len(data):
            raise ValueError("Unexpected end of DEX while reading ULEB128")
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            return value, pos
        shift += 7
        if shift > 35:
            raise ValueError("Invalid ULEB128")


def extract_dex(path: str) -> tuple[bytes, str]:
    with open(path, "rb") as handle:
        magic = handle.read(4)
    if magic == b"dex\n":
        with open(path, "rb") as handle:
            return handle.read(), os.path.basename(path)
    if not zipfile.is_zipfile(path):
        raise ValueError("Input must be a DEX, APK, or ZIP archive")
    with zipfile.ZipFile(path) as archive:
        if "classes4.dex" in archive.namelist():
            return archive.read("classes4.dex"), "classes4.dex"
        candidates = [n for n in archive.namelist() if n.endswith(APK_SUFFIX) or n == "base.apk"]
        for apk_name in candidates:
            with zipfile.ZipFile(io.BytesIO(archive.read(apk_name))) as apk:
                if "classes4.dex" in apk.namelist():
                    return apk.read("classes4.dex"), apk_name + "!classes4.dex"
    raise ValueError("Could not find classes4.dex in the supplied archive")


class Dex:
    def __init__(self, data: bytes):
        if data[:4] != b"dex\n":
            raise ValueError("Not a DEX file")
        self.data = data
        self.u16 = lambda p: struct.unpack_from("<H", data, p)[0]
        self.u32 = lambda p: struct.unpack_from("<I", data, p)[0]
        self.strings = self._strings()
        self.types = self._types()
        self.protos = self._protos()
        self.methods = self._methods()
        self.class_defs_off = self.u32(0x64)
        self.class_defs_size = self.u32(0x60)

    def _strings(self):
        count, off = self.u32(0x38), self.u32(0x3C)
        out = []
        for i in range(count):
            pos = self.u32(off + 4 * i)
            _, pos = uleb(self.data, pos)
            end = self.data.index(b"\0", pos)
            out.append(self.data[pos:end].decode("utf-8", "replace"))
        return out

    def _types(self):
        count, off = self.u32(0x40), self.u32(0x44)
        return [self.strings[self.u32(off + 4 * i)] for i in range(count)]

    def _protos(self):
        count, off = self.u32(0x48), self.u32(0x4C)
        out = []
        for i in range(count):
            p = off + 12 * i
            ret = self.types[self.u32(p + 4)]
            params_off = self.u32(p + 8)
            params = []
            if params_off:
                n = self.u32(params_off)
                params = [self.types[self.u16(params_off + 4 + 2 * j)] for j in range(n)]
            out.append((ret, tuple(params)))
        return out

    def _methods(self):
        count, off = self.u32(0x58), self.u32(0x5C)
        out = []
        for i in range(count):
            p = off + 8 * i
            owner = self.types[self.u16(p)]
            ret, params = self.protos[self.u16(p + 2)]
            name = self.strings[self.u32(p + 4)]
            out.append((owner, name, ret, params))
        return out

    def class_methods(self, wanted_class: str):
        for i in range(self.class_defs_size):
            p = self.class_defs_off + 32 * i
            class_name = self.types[self.u32(p)]
            if class_name != wanted_class:
                continue
            pos = self.u32(p + 24)
            if not pos:
                return []
            static_fields, pos = uleb(self.data, pos)
            instance_fields, pos = uleb(self.data, pos)
            direct_methods, pos = uleb(self.data, pos)
            virtual_methods, pos = uleb(self.data, pos)
            for _ in range(static_fields + instance_fields):
                _, pos = uleb(self.data, pos)
                _, pos = uleb(self.data, pos)
            found = []
            for count in (direct_methods, virtual_methods):
                method_idx = 0
                for _ in range(count):
                    diff, pos = uleb(self.data, pos)
                    method_idx += diff
                    _, pos = uleb(self.data, pos)
                    code_off, pos = uleb(self.data, pos)
                    found.append((self.methods[method_idx], code_off))
            return found
        return []

    def code_strings(self, code_off: int):
        if not code_off:
            return []
        n_units = self.u32(code_off + 12)
        pos = code_off + 16
        end = pos + n_units * 2
        pc = 0
        values = []
        widths = [1] * 256
        for op in (0x13, 0x15, 0x16, 0x19, 0x1A, 0x1C, 0x1F, 0x20, 0x22, 0x23,
                   0x29, 0x2D, 0x2E, 0x2F, 0x30, 0x31, *range(0x32, 0x3E),
                   *range(0x44, 0x6E), *range(0x90, 0xB0), *range(0xD0, 0xE3),
                   *range(0xE3, 0xEC), *range(0xEC, 0xFA)):
            widths[op] = 2
        for op in (0x14, 0x17, 0x1B, 0x24, 0x25, 0x26, 0x2A, 0x2B, 0x2C,
                   *range(0x6E, 0x73), *range(0x74, 0x79), 0xFC, 0xFD):
            widths[op] = 3
        widths[0x18] = 5
        widths[0xFA] = widths[0xFB] = 4
        widths[0xFE] = widths[0xFF] = 2

        while pos + 2 <= end:
            word = self.u16(pos)
            op = word & 0xFF
            if word in (0x0100, 0x0200):
                size = self.u16(pos + 2)
                units = (4 + 2 * size) if word == 0x0100 else (2 + 4 * size)
                pos += 2 * units
                pc += units
                continue
            if word == 0x0300:
                width = self.u16(pos + 2)
                size = self.u32(pos + 4)
                units = 4 + (width * size + 1) // 2
                pos += 2 * units
                pc += units
                continue
            width = max(widths[op], 1)
            if op == 0x1A and pos + 4 <= end:
                index = self.u16(pos + 2)
                if index < len(self.strings):
                    values.append((pc, index, self.strings[index]))
            elif op == 0x1B and pos + 6 <= end:
                index = self.u32(pos + 2)
                if index < len(self.strings):
                    values.append((pc, index, self.strings[index]))
            pos += 2 * width
            pc += width
        return values


def decode_trial_key(value: str, key: int, index_xor: bool = False) -> str:
    return "".join(chr(ord(ch) ^ key ^ (i if index_xor else 0)) for i, ch in enumerate(value))


def find_method(methods, owner, name, ret, params):
    wanted = (owner, name, ret, tuple(params))
    for method, code_off in methods:
        if method == wanted and code_off:
            return code_off
    raise ValueError(f"Method not found: {owner}->{name}{params} -> {ret}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="classes4.dex, APK, or original Kawaii ZIP")
    args = parser.parse_args()
    data, source = extract_dex(args.input)
    dex = Dex(data)
    print(f"DEX source: {source}")

    u2_methods = dex.class_methods(U2_CLASS)
    u2_ctor = find_method(u2_methods, U2_CLASS, "<init>", "V",
                          ["Lorg/json/JSONObject;", "J"])
    print("\nDecoded account/trial schema keys:")
    for _, _, encoded in dex.code_strings(u2_ctor):
        decoded = decode_trial_key(encoded, 0x9BAA, index_xor=True)
        if decoded.isascii() and decoded and all(ch.isprintable() for ch in decoded):
            print(f"  {decoded}")

    trial_methods = dex.class_methods(TRIAL_UI_CLASS)
    for name, ret, params, title in [
        ("a", "Ljava/lang/String;", ["Landroid/content/Context;", U2_CLASS, "J"], "trial status messages"),
        ("a", "Lorg/json/JSONObject;", [], "trial UI state keys"),
    ]:
        code_off = find_method(trial_methods, TRIAL_UI_CLASS, name, ret, params)
        print(f"\nDecoded {title}:")
        for _, _, encoded in dex.code_strings(code_off):
            decoded = decode_trial_key(encoded, 0x7C0)
            if decoded.isascii() and decoded and all(ch.isprintable() for ch in decoded):
                print(f"  {decoded}")

    page_methods = dex.class_methods(PAGE_CLASS)
    page_ctor = find_method(page_methods, PAGE_CLASS, "<init>", "V",
                            ["Landroid/content/Context;", "I", "I", "I", "I", "I", "Z"])
    print("\nPlain UI labels and explanation from the Free trials page:")
    for _, _, value in dex.code_strings(page_ctor):
        if any(term in value.lower() for term in
               ("trial", "keysystem", "savings", "refresh", "license", "total time", "personal", "global")):
            print(f"  {value}")


if __name__ == "__main__":
    main()
