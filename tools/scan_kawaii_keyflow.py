#!/usr/bin/env python3
"""Static DEX navigation aid for Kawaii key/license and execution-protocol code.

This is not a decompiler. It indexes const-string values and invoke references
from DEX code items in the Kawaii package namespace. It does not execute or
modify the APK. Uses only the Python standard library.
"""
import argparse
import os
import re
import struct
import zipfile

KEY_RE = re.compile(
    r"key.?system|license|free time|save key|no key|skip the keysystem|"
    r"paid plan|refreshlicense|licenseremaining|isKeySystem|noKeySystem|verify",
    re.IGNORECASE,
)
EXEC_RE = re.compile(
    r"/api/(?:client|farmer)/(?:execution|usage)|execution|protocol|"
    r"instanceId|hwid|nonce|accountType|farmer",
    re.IGNORECASE,
)
NAMESPACE = "Lsu/paramore/kawaiilua/"


def uleb(data, pos):
    value = shift = 0
    while True:
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            return value, pos
        shift += 7
        if shift > 35:
            raise ValueError("invalid ULEB128")


def mutf8(data, pos):
    _, pos = uleb(data, pos)
    end = data.index(0, pos)
    return data[pos:end].decode("utf-8", "replace")


def read_dex(data, label):
    u32 = lambda p: struct.unpack_from("<I", data, p)[0]
    u16 = lambda p: struct.unpack_from("<H", data, p)[0]
    if data[:4] != b"dex\n":
        raise ValueError(f"{label}: not a DEX file")

    string_count, string_off = u32(0x38), u32(0x3C)
    type_count, type_off = u32(0x40), u32(0x44)
    proto_count, proto_off = u32(0x48), u32(0x4C)
    field_count, field_off = u32(0x50), u32(0x54)
    method_count, method_off = u32(0x58), u32(0x5C)
    class_count, class_off = u32(0x60), u32(0x64)

    strings = [mutf8(data, u32(string_off + i * 4)) for i in range(string_count)]
    types = [strings[u32(type_off + i * 4)] for i in range(type_count)]

    protos = []
    for i in range(proto_count):
        base = proto_off + i * 12
        return_type, params_off = u32(base + 4), u32(base + 8)
        params = []
        if params_off:
            count = u32(params_off)
            params = [types[u16(params_off + 4 + 2 * j)] for j in range(count)]
        protos.append((types[return_type], params))

    fields = []
    for i in range(field_count):
        base = field_off + i * 8
        class_idx, type_idx, name_idx = u16(base), u16(base + 2), u32(base + 4)
        fields.append((types[class_idx], types[type_idx], strings[name_idx]))

    methods = []
    for i in range(method_count):
        base = method_off + i * 8
        class_idx, proto_idx, name_idx = u16(base), u16(base + 2), u32(base + 4)
        ret, params = protos[proto_idx]
        methods.append((types[class_idx], strings[name_idx], ret, params))

    # Instruction lengths in 16-bit code units for ordinary DEX instructions.
    widths = [1] * 256
    for op in [
        0x13, 0x15, 0x16, 0x19, 0x1A, 0x1C, 0x1F, 0x20, 0x22, 0x23,
        0x29, 0x2D, 0x2E, 0x2F, 0x30, 0x31, *range(0x32, 0x3E),
        *range(0x44, 0x6E), *range(0x90, 0xB0), *range(0xD0, 0xE3),
    ]:
        widths[op] = 2
    for op in [
        0x14, 0x17, 0x18, 0x1B, 0x24, 0x25, 0x26, 0x2A, 0x2B, 0x2C,
        *range(0x6E, 0x73), *range(0x74, 0x79),
    ]:
        widths[op] = 3
    widths[0xFA] = widths[0xFB] = 4
    widths[0xFC] = widths[0xFD] = 3
    widths[0xFE] = widths[0xFF] = 2

    def scan_code(code_off):
        if not code_off:
            return [], [], []
        insn_count = u32(code_off + 12)
        pos = code_off + 16
        end = pos + 2 * insn_count
        consts, calls, field_refs = [], [], []
        while pos + 2 <= end:
            word = u16(pos)
            op = word & 0xFF

            # Skip packed-switch, sparse-switch and fill-array payloads.
            if word in (0x0100, 0x0200):
                size = u16(pos + 2)
                units = (4 + size * 2) if word == 0x0100 else (2 + size * 4)
                pos += 2 * units
                continue
            if word == 0x0300:
                element_width = u16(pos + 2)
                size = u32(pos + 4)
                pos += 2 * (4 + (element_width * size + 1) // 2)
                continue

            width = max(widths[op], 1)
            if op == 0x1A and pos + 4 <= end:
                index = u16(pos + 2)
                if index < string_count:
                    consts.append(strings[index])
            elif op == 0x1B and pos + 6 <= end:
                index = u32(pos + 2)
                if index < string_count:
                    consts.append(strings[index])

            if (0x6E <= op <= 0x72 or 0x74 <= op <= 0x78) and pos + 4 <= end:
                index = u16(pos + 2)
                if index < method_count:
                    calls.append(methods[index])
            if 0x52 <= op <= 0x6D and pos + 4 <= end:
                index = u16(pos + 2)
                if index < field_count:
                    field_refs.append(fields[index])
            pos += 2 * width

        return consts, calls, field_refs

    print(f"\n## {label}")
    matches = []
    matched_classes = set()

    for i in range(class_count):
        base = class_off + i * 32
        class_idx, class_data_off = u32(base), u32(base + 24)
        class_name = types[class_idx]
        if not class_data_off or not class_name.startswith(NAMESPACE):
            continue

        pos = class_data_off
        static_fields, pos = uleb(data, pos)
        instance_fields, pos = uleb(data, pos)
        direct_methods, pos = uleb(data, pos)
        virtual_methods, pos = uleb(data, pos)

        for _ in range(static_fields + instance_fields):
            _, pos = uleb(data, pos)
            _, pos = uleb(data, pos)

        for count in (direct_methods, virtual_methods):
            method_idx = 0
            for _ in range(count):
                diff, pos = uleb(data, pos)
                method_idx += diff
                _, pos = uleb(data, pos)  # access flags
                code_off, pos = uleb(data, pos)
                if method_idx >= len(methods):
                    continue
                consts, calls, field_refs = scan_code(code_off)
                hits = list(dict.fromkeys(s for s in consts if KEY_RE.search(s)))
                execution_hits = list(dict.fromkeys(s for s in consts if EXEC_RE.search(s)))
                # Include the execution endpoint helper and every in-package
                # caller that references it. This was missing from the first pass.
                f2_calls = any(
                    call_owner.endswith("/f2;")
                    for call_owner, call_name, _, _ in calls
                )
                is_execution_helper = class_name.endswith("/f2;")
                # Keep the coordinator, key/license strings, native bridge,
                # execution helper, and methods crossing those boundaries.
                bridge_calls = any(
                    call_owner.endswith("/q2;")
                    or call_owner.endswith("/r2;")
                    or (call_owner.endswith("/KawaiiLuaRuntimeBridge;") and call_name.startswith("native"))
                    for call_owner, call_name, _, _ in calls
                )
                is_bridge = class_name.endswith("/KawaiiLuaRuntimeBridge;")
                is_paid_link_class = class_name.endswith("/r2;")
                if (
                    hits or execution_hits or class_name.endswith("/q2;")
                    or bridge_calls or is_bridge or is_paid_link_class
                    or is_execution_helper or f2_calls
                ):
                    owner, name, ret, params = methods[method_idx]
                    matches.append((
                        class_name, name, ret, params, code_off,
                        hits, execution_hits, calls, field_refs
                    ))
                    matched_classes.add(class_name)

    for class_name in sorted(matched_classes):
        print(f"\n### CLASS {class_name}")
        for owner, name, ret, params, code_off, hits, execution_hits, calls, field_refs in matches:
            if owner != class_name:
                continue
            args = ", ".join(params)
            print(f"\nMETHOD {name}({args}) -> {ret}  code_off=0x{code_off:x}")
            for value in hits:
                print("  KEY/LICENSE STRING:", repr(value[:300]))
            for value in execution_hits:
                print("  EXECUTION/PROTOCOL STRING:", repr(value[:300]))
            for call_owner, call_name, call_ret, call_args in calls:
                print(f"  CALL: {call_owner}->{call_name}({', '.join(call_args)}) -> {call_ret}")
            for field_owner, field_type, field_name in field_refs:
                print(f"  FIELD: {field_owner}->{field_name}:{field_type}")

        declared = sorted({
            (name, ret, tuple(params))
            for owner, name, ret, params in methods
            if owner == class_name
        })
        print("\n  Declared names (for navigation):")
        for name, ret, params in declared:
            print(f"    {name}({', '.join(params)}) -> {ret}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Kawaii APK or one of its DEX files")
    args = parser.parse_args()
    source = args.input
    if source.lower().endswith(".dex"):
        with open(source, "rb") as handle:
            read_dex(handle.read(), os.path.basename(source))
        return

    with zipfile.ZipFile(source) as archive:
        dex_names = [
            name for name in archive.namelist()
            if re.fullmatch(r"classes\d*\.dex", os.path.basename(name))
        ]
        if not dex_names:
            raise SystemExit("No classes*.dex files found in input APK/archive.")
        for name in sorted(dex_names):
            read_dex(archive.read(name), name)


if __name__ == "__main__":
    main()
