#!/usr/bin/env python3
"""Inspect Kawaii's stripped ARM64 ELF dynamic symbols without executing it.

Accepts the native .so itself, an APK containing the library, or the original
package ZIP containing base.apk. Uses only Python's standard library.
Reports symbol addresses and whether their PT_LOAD segment has file-backed
bytes at those addresses. This is an inventory tool, not a disassembler.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import os
import struct
import zipfile

LIB_NAME = "libzstd-jni-1.5.7-6.so"
AUTH_NAMES = {
    "Java_su_paramore_kawaiilua_ui_KawaiiLuaRuntimeBridge_nativeBeginAuthorization",
    "Java_su_paramore_kawaiilua_ui_KawaiiLuaRuntimeBridge_nativeAuthorize",
    "Java_su_paramore_kawaiilua_ui_KawaiiLuaRuntimeBridge_nativeAuthorizationValid",
    "Java_su_paramore_kawaiilua_ui_KawaiiLuaRuntimeBridge_nativeRevokeAuthorization",
    "Java_su_paramore_kawaiilua_ui_KawaiiLuaRuntimeBridge_nativeSuspendExpiredAuthorization",
    "JNI_OnLoad",
}
PT_LOAD = 1
PT_DYNAMIC = 2
DT_NULL = 0
DT_HASH = 4
DT_STRTAB = 5
DT_SYMTAB = 6
DT_STRSZ = 10
DT_SYMENT = 11
DT_GNU_HASH = 0x6FFFFEF5


def extract_library(path: str) -> tuple[bytes, str]:
    with open(path, "rb") as handle:
        prefix = handle.read(4)
    if prefix == b"\x7fELF":
        with open(path, "rb") as handle:
            return handle.read(), os.path.basename(path)

    if not zipfile.is_zipfile(path):
        raise ValueError("Input is neither an ELF library nor a ZIP/APK archive.")

    with zipfile.ZipFile(path) as outer:
        names = outer.namelist()
        for name in names:
            if name.endswith("/lib/arm64-v8a/" + LIB_NAME) or name == "lib/arm64-v8a/" + LIB_NAME:
                return outer.read(name), name
        apks = [name for name in names if name.endswith("/base.apk") or name == "base.apk"]
        if apks:
            with zipfile.ZipFile(io.BytesIO(outer.read(apks[0]))) as apk:
                for name in apk.namelist():
                    if name == "lib/arm64-v8a/" + LIB_NAME:
                        return apk.read(name), apks[0] + "!" + name
        for name in names:
            if name.endswith("/lib/arm64/" + LIB_NAME):
                return outer.read(name), name
    raise ValueError(f"Could not find {LIB_NAME} in input archive.")


def inspect_elf(data: bytes, source: str) -> None:
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError("Not an ELF file.")
    if data[4] != 2 or data[5] != 1:
        raise ValueError("Expected ELF64 little-endian input.")
    machine = struct.unpack_from("<H", data, 18)[0]
    if machine != 183:
        raise ValueError(f"Expected AArch64 (e_machine=183), got {machine}.")

    phoff = struct.unpack_from("<Q", data, 32)[0]
    phentsize, phnum = struct.unpack_from("<HH", data, 54)
    loads, dynamic = [], None
    for i in range(phnum):
        pos = phoff + i * phentsize
        p_type, p_flags = struct.unpack_from("<II", data, pos)
        p_offset, p_vaddr, _, p_filesz, p_memsz, _ = struct.unpack_from("<QQQQQQ", data, pos + 8)
        if p_type == PT_LOAD:
            loads.append((p_vaddr, p_offset, p_filesz, p_memsz, p_flags))
        elif p_type == PT_DYNAMIC:
            dynamic = (p_offset, p_filesz)

    def va_to_offset(address: int) -> int:
        for vaddr, offset, filesz, _, _ in loads:
            if vaddr <= address < vaddr + filesz:
                return offset + address - vaddr
        raise ValueError(f"Virtual address 0x{address:x} has no file-backed PT_LOAD mapping.")

    if dynamic is None:
        raise ValueError("ELF has no PT_DYNAMIC segment.")
    dyn_off, dyn_size = dynamic
    tags = {}
    for i in range(dyn_size // 16):
        tag, value = struct.unpack_from("<qQ", data, dyn_off + i * 16)
        if tag == DT_NULL:
            break
        tags[tag] = value

    for tag in (DT_SYMTAB, DT_STRTAB, DT_STRSZ, DT_SYMENT):
        if tag not in tags:
            raise ValueError("Missing required dynamic symbol/string table entries.")
    sym_off = va_to_offset(tags[DT_SYMTAB])
    str_off = va_to_offset(tags[DT_STRTAB])
    str_size, sym_ent = tags[DT_STRSZ], tags[DT_SYMENT]
    if sym_ent != 24:
        raise ValueError(f"Unexpected ELF64 symbol entry size: {sym_ent}.")

    if DT_GNU_HASH in tags:
        h = va_to_offset(tags[DT_GNU_HASH])
        bucket_count, sym_offset, bloom_count, _ = struct.unpack_from("<IIII", data, h)
        buckets_off = h + 16 + bloom_count * 8
        chains_off = buckets_off + bucket_count * 4
        buckets = struct.unpack_from("<" + "I" * bucket_count, data, buckets_off)
        symbol_count = sym_offset
        for bucket in buckets:
            if bucket < sym_offset:
                continue
            index = bucket
            while True:
                chain = struct.unpack_from("<I", data, chains_off + (index - sym_offset) * 4)[0]
                index += 1
                if chain & 1:
                    break
            symbol_count = max(symbol_count, index)
    elif DT_HASH in tags:
        h = va_to_offset(tags[DT_HASH])
        _, symbol_count = struct.unpack_from("<II", data, h)
    else:
        raise ValueError("Neither GNU nor SysV hash table is available to size .dynsym.")

    print(f"Source: {source}")
    print(f"Size: {len(data):,} bytes")
    print(f"SHA-256: {hashlib.sha256(data).hexdigest()}")
    print(f"Dynamic symbols scanned: {symbol_count}")
    print("\nname\tELF_VA\tsize\tbinding/type\tfile_backed\tsection_index\tsegment")

    found = set()
    for index in range(symbol_count):
        pos = sym_off + index * sym_ent
        st_name, st_info, _, st_shndx, st_value, st_size = struct.unpack_from("<IBBHQQ", data, pos)
        if st_name == 0 or st_name >= str_size:
            continue
        start = str_off + st_name
        end = data.find(b"\0", start, str_off + str_size)
        if end < 0:
            continue
        name = data[start:end].decode("utf-8", "replace")
        if name not in AUTH_NAMES:
            continue
        found.add(name)
        binding = {0: "LOCAL", 1: "GLOBAL", 2: "WEAK"}.get(st_info >> 4, str(st_info >> 4))
        sym_type = {0: "NOTYPE", 1: "OBJECT", 2: "FUNC", 3: "SECTION", 4: "FILE"}.get(st_info & 0xF, str(st_info & 0xF))
        segment_desc, file_backed = "unmapped", False
        for vaddr, _, filesz, memsz, flags in loads:
            if vaddr <= st_value < vaddr + memsz:
                file_backed = st_value < vaddr + filesz
                segment_desc = (
                    f"PT_LOAD VA 0x{vaddr:x}-0x{vaddr + memsz:x}; "
                    f"file_size=0x{filesz:x}; mem_size=0x{memsz:x}; flags=0x{flags:x}"
                )
                break
        print(f"{name}\t0x{st_value:x}\t0x{st_size:x}\t{binding}/{sym_type}\t{str(file_backed).lower()}\t{st_shndx}\t{segment_desc}")

    missing = AUTH_NAMES - found
    if missing:
        print("\nNot found:", ", ".join(sorted(missing)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="ELF .so, APK, or original Kawaii ZIP")
    args = parser.parse_args()
    data, source = extract_library(args.input)
    inspect_elf(data, source)


if __name__ == "__main__":
    main()
