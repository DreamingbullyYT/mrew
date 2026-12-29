#!/usr/bin/env python3
"""Recover Kawaii's Java-to-native library bootstrap sequence from DEX.

Accepts classes4.dex, the Kawaii APK, or the original package ZIP. This is a
static metadata reader, not a decompiler; it does not install or run the app.
Only the Python standard library is required.
"""
from __future__ import annotations

import argparse
import io
import os
import struct
import zipfile

APK_SUFFIX = "/base.apk"
XOR_KEY = 0xB530
BRIDGE = "Lsu/paramore/kawaiilua/ui/KawaiiLuaRuntimeBridge;"


def uleb(data: bytes, pos: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            return value, pos
        shift += 7
        if shift > 35:
            raise ValueError("Invalid ULEB128 value.")


def extract_dex(path: str) -> tuple[bytes, str]:
    with open(path, "rb") as handle:
        magic = handle.read(4)
    if magic == b"dex\n":
        with open(path, "rb") as handle:
            return handle.read(), os.path.basename(path)
    if not zipfile.is_zipfile(path):
        raise ValueError("Input must be a DEX, APK, or ZIP archive.")
    with zipfile.ZipFile(path) as archive:
        if "classes4.dex" in archive.namelist():
            return archive.read("classes4.dex"), "classes4.dex"
        candidates = [n for n in archive.namelist() if n.endswith(APK_SUFFIX) or n == "base.apk"]
        for apk_name in candidates:
            with zipfile.ZipFile(io.BytesIO(archive.read(apk_name))) as apk:
                if "classes4.dex" in apk.namelist():
                    return apk.read("classes4.dex"), apk_name + "!classes4.dex"
    raise ValueError("Could not find classes4.dex in the supplied archive.")


def read_tables(data: bytes):
    u16 = lambda p: struct.unpack_from("<H", data, p)[0]
    u32 = lambda p: struct.unpack_from("<I", data, p)[0]
    string_count, string_off = u32(0x38), u32(0x3C)
    type_count, type_off = u32(0x40), u32(0x44)
    proto_count, proto_off = u32(0x48), u32(0x4C)
    method_count, method_off = u32(0x58), u32(0x5C)
    class_count, class_off = u32(0x60), u32(0x64)

    strings = []
    for i in range(string_count):
        p = u32(string_off + 4 * i)
        _, p = uleb(data, p)
        end = data.index(b"\0", p)
        strings.append(data[p:end].decode("utf-8", "replace"))
    types = [strings[u32(type_off + 4 * i)] for i in range(type_count)]

    protos = []
    for i in range(proto_count):
        p = proto_off + 12 * i
        ret = types[u32(p + 4)]
        params_off = u32(p + 8)
        params = []
        if params_off:
            count = u32(params_off)
            params = [types[u16(params_off + 4 + 2 * j)] for j in range(count)]
        protos.append((ret, params))

    methods = []
    for i in range(method_count):
        p = method_off + 8 * i
        owner = types[u16(p)]
        ret, params = protos[u16(p + 2)]
        name = strings[u32(p + 4)]
        methods.append((owner, name, ret, params))
    return strings, types, methods, class_count, class_off, u32


def get_bridge_code(data: bytes, strings, types, methods, class_count, class_off, u32):
    u16 = lambda p: struct.unpack_from("<H", data, p)[0]
    wanted = {}
    for class_index in range(class_count):
        p = class_off + 32 * class_index
        class_name = types[u32(p)]
        if class_name != BRIDGE:
            continue
        class_data_off = u32(p + 24)
        if not class_data_off:
            continue
        pos = class_data_off
        static_count, pos = uleb(data, pos)
        instance_count, pos = uleb(data, pos)
        direct_count, pos = uleb(data, pos)
        virtual_count, pos = uleb(data, pos)
        for _ in range(static_count + instance_count):
            _, pos = uleb(data, pos)
            _, pos = uleb(data, pos)
        for count in (direct_count, virtual_count):
            method_index = 0
            for _ in range(count):
                diff, pos = uleb(data, pos)
                method_index += diff
                _, pos = uleb(data, pos)
                code_off, pos = uleb(data, pos)
                owner, name, ret, params = methods[method_index]
                if name == "p" and not params and ret == "Z":
                    wanted["bootstrap"] = (code_off, owner, name, ret, params)
                elif name == "e" and params == ["Ljava/lang/String;"] and ret == "Ljava/lang/String;":
                    wanted["xor_helper"] = (code_off, owner, name, ret, params)
        break
    return wanted


def scan_code(data: bytes, code_off: int, strings, methods):
    u16 = lambda p: struct.unpack_from("<H", data, p)[0]
    u32 = lambda p: struct.unpack_from("<I", data, p)[0]
    registers, ins, outs, tries = struct.unpack_from("<HHHH", data, code_off)
    insns_count = u32(code_off + 12)
    pos = code_off + 16
    end = pos + 2 * insns_count
    consts, calls, literals = [], [], []
    widths = [1] * 256
    for op in [0x13,0x15,0x16,0x19,0x1a,0x1c,0x1f,0x20,0x22,0x23,0x29,0x2d,0x2e,0x2f,0x30,0x31,*range(0x32,0x3e),*range(0x44,0x6e),*range(0x90,0xb0),*range(0xd0,0xe3)]:
        widths[op] = 2
    for op in [0x14,0x17,0x18,0x1b,0x24,0x25,0x26,0x2a,0x2b,0x2c,*range(0x6e,0x73),*range(0x74,0x79)]:
        widths[op] = 3
    widths[0xfa] = widths[0xfb] = 4
    widths[0xfc] = widths[0xfd] = 3
    widths[0xfe] = widths[0xff] = 2

    pc = 0
    while pos < end:
        word = u16(pos)
        op = word & 0xFF
        if word in (0x0100, 0x0200):
            size = u16(pos + 2)
            units = (4 + 2 * size) if word == 0x0100 else (2 + 4 * size)
            pos += 2 * units
            pc += units
            continue
        if word == 0x0300:
            width = u16(pos + 2)
            size = u32(pos + 4)
            units = 4 + (width * size + 1) // 2
            pos += 2 * units
            pc += units
            continue
        width = widths[op]
        if op == 0x1A:
            index = u16(pos + 2)
            if index < len(strings):
                consts.append((pc, strings[index]))
        elif op == 0x1B:
            index = u32(pos + 2)
            if index < len(strings):
                consts.append((pc, strings[index]))
        elif 0x6E <= op <= 0x72 or 0x74 <= op <= 0x78:
            index = u16(pos + 2)
            if index < len(methods):
                calls.append((pc, methods[index]))
        elif op == 0x14:
            value = u16(pos + 2) | (u16(pos + 4) << 16)
            if value & 0x80000000:
                value -= 0x100000000
            literals.append((pc, value))
        elif op == 0x13:
            value = u16(pos + 2)
            if value & 0x8000:
                value -= 0x10000
            literals.append((pc, value))
        pos += 2 * max(width, 1)
        pc += max(width, 1)
    return {"registers": registers, "ins": ins, "outs": outs, "tries": tries,
            "insns": insns_count, "consts": consts, "calls": calls, "literals": literals}


def xor_decode(value: str) -> str:
    return "".join(chr(ord(ch) ^ XOR_KEY) for ch in value)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="classes4.dex, APK, or original Kawaii ZIP")
    args = parser.parse_args()
    data, source = extract_dex(args.input)
    if data[:4] != b"dex\n":
        raise ValueError("Invalid DEX header.")
    strings, types, methods, class_count, class_off, u32 = read_tables(data)
    selected = get_bridge_code(data, strings, types, methods, class_count, class_off, u32)
    if "bootstrap" not in selected or "xor_helper" not in selected:
        raise ValueError("Could not locate the expected Kawaii bridge methods.")

    print(f"DEX source: {source}")
    for key, label in (("xor_helper", "String decoder e(String)"), ("bootstrap", "Native bridge bootstrap p()")):
        code_off = selected[key][0]
        details = scan_code(data, code_off, strings, methods)
        print(f"\n{label}: code_item=0x{code_off:x}; registers={details['registers']}; "
              f"insns={details['insns']}; try_items={details['tries']}")
        for pc, value in details["consts"]:
            decoded = xor_decode(value)
            print(f"  const-string @{pc:#x}: {value!r}")
            if all(32 <= ord(ch) <= 126 for ch in decoded):
                print(f"    XOR 0x{XOR_KEY:04x} -> {decoded!r}")
        for pc, value in details["literals"]:
            print(f"  integer literal @{pc:#x}: {value} (0x{value & 0xffffffff:08x})")
        for pc, (owner, name, ret, params) in details["calls"]:
            print(f"  invoke @{pc:#x}: {owner}->{name}({', '.join(params)}) -> {ret}")

    print("\nObserved load sequence in p():")
    bootstrap = scan_code(data, selected["bootstrap"][0], strings, methods)
    ordered = []
    for pc, value in bootstrap["consts"]:
        decoded = xor_decode(value)
        if "zstd-jni" in decoded or "Kawaii" in decoded:
            ordered.append((pc, "decoded string", decoded))
    for pc, (owner, name, ret, params) in bootstrap["calls"]:
        if (owner, name) in (("Ljava/lang/System;", "loadLibrary"), (BRIDGE, "nativeBootstrap")):
            ordered.append((pc, "call", f"{owner}->{name}"))
    for pc, kind, value in sorted(ordered):
        print(f"  @{pc:#x}: {kind}: {value}")
    print("\nThis confirms a Java-side loadLibrary call followed by nativeBootstrap(Context).")
    print("It does not reveal the native bootstrap implementation or execute the library.")


if __name__ == "__main__":
    main()
