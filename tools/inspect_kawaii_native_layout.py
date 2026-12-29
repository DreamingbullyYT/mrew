#!/usr/bin/env python3
"""Static ELF layout report for Kawaii's ARM64 JNI library.

Accepts the original package ZIP, the APK, or the .so itself. It reports
program-header mappings, dynamic initialization metadata, relevant exports,
and memory-management imports. It does not execute or modify the binary.
Only Python's standard library is required.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import io
import os
import struct
import zipfile

LIB_NAME = "libzstd-jni-1.5.7-6.so"
PT_LOAD, PT_DYNAMIC = 1, 2
DT_NULL, DT_NEEDED, DT_INIT, DT_FINI = 0, 1, 12, 13
DT_STRTAB, DT_SYMTAB, DT_STRSZ, DT_SYMENT = 5, 6, 10, 11
DT_RELA, DT_RELASZ, DT_RELAENT, DT_JMPREL, DT_PLTRELSZ = 7, 8, 9, 23, 2
DT_INIT_ARRAY, DT_INIT_ARRAYSZ, DT_FINI_ARRAY, DT_FINI_ARRAYSZ = 25, 27, 26, 28
DT_SONAME, DT_GNU_HASH, DT_HASH = 14, 0x6FFFFEF5, 4
IMPORT_CLUES = {
    "mmap", "mprotect", "munmap", "dlopen", "dlsym", "dlclose",
    "AAssetManager_open", "AAsset_read", "AAsset_close", "open", "read",
    "readlink", "process_vm_readv",
}
AUTH_SUFFIXES = (
    "nativeBeginAuthorization", "nativeAuthorize", "nativeAuthorizationValid",
    "nativeSuspendExpiredAuthorization", "nativeRevokeAuthorization",
    "nativeBootstrap",
)


def extract_library(path: str) -> tuple[bytes, str]:
    with open(path, "rb") as handle:
        magic = handle.read(4)
    if magic == b"\x7fELF":
        with open(path, "rb") as handle:
            return handle.read(), os.path.basename(path)
    if not zipfile.is_zipfile(path):
        raise ValueError("Input is neither an ELF library nor a ZIP/APK archive.")
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        for name in names:
            if name.endswith("/lib/arm64-v8a/" + LIB_NAME) or name == "lib/arm64-v8a/" + LIB_NAME:
                return archive.read(name), name
        base_apks = [n for n in names if n.endswith("/base.apk") or n == "base.apk"]
        for apk_name in base_apks:
            with zipfile.ZipFile(io.BytesIO(archive.read(apk_name))) as apk:
                target = "lib/arm64-v8a/" + LIB_NAME
                if target in apk.namelist():
                    return apk.read(target), apk_name + "!" + target
        for name in names:
            if name.endswith("/lib/arm64/" + LIB_NAME):
                return archive.read(name), name
    raise ValueError(f"Could not locate {LIB_NAME} in the supplied archive.")


def sign_extend(value: int, bits: int) -> int:
    sign = 1 << (bits - 1)
    return (value ^ sign) - sign


def inspect(data: bytes, source: str) -> None:
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError("Not an ELF file.")
    if data[4] != 2 or data[5] != 1:
        raise ValueError("Expected ELF64 little-endian input.")
    e_type, machine = struct.unpack_from("<HH", data, 16)
    if machine != 183 or e_type != 3:
        raise ValueError("Expected an AArch64 ET_DYN shared library.")

    entry = struct.unpack_from("<Q", data, 24)[0]
    phoff = struct.unpack_from("<Q", data, 32)[0]
    phentsize, phnum = struct.unpack_from("<HH", data, 54)
    shentsize, shnum = struct.unpack_from("<HH", data, 58)

    loads: list[dict] = []
    dynamic = None
    for index in range(phnum):
        pos = phoff + index * phentsize
        p_type, p_flags = struct.unpack_from("<II", data, pos)
        p_offset, p_vaddr, _, p_filesz, p_memsz, p_align = struct.unpack_from("<QQQQQQ", data, pos + 8)
        if p_type == PT_LOAD:
            loads.append({"index": index, "offset": p_offset, "va": p_vaddr,
                          "filesz": p_filesz, "memsz": p_memsz,
                          "flags": p_flags, "align": p_align})
        elif p_type == PT_DYNAMIC:
            dynamic = (p_offset, p_filesz)

    def mapping(address: int, length: int = 1) -> tuple[dict | None, int | None, str]:
        for seg in loads:
            start, end = seg["va"], seg["va"] + seg["memsz"]
            if start <= address < end:
                delta = address - start
                if delta < seg["filesz"] and delta + max(length, 1) <= seg["filesz"]:
                    return seg, seg["offset"] + delta, "file-backed"
                return seg, None, "memory-only"
        return None, None, "unmapped"

    def va_to_offset(address: int) -> int:
        seg, offset, status = mapping(address)
        if status != "file-backed" or offset is None:
            raise ValueError(f"ELF VA 0x{address:x} is {status}.")
        return offset

    if dynamic is None:
        raise ValueError("Missing PT_DYNAMIC.")
    dyn_off, dyn_size = dynamic
    dyn_entries = []
    for i in range(dyn_size // 16):
        tag, value = struct.unpack_from("<qQ", data, dyn_off + 16 * i)
        if tag == DT_NULL:
            break
        dyn_entries.append((tag, value))
    tags = dict(dyn_entries)

    needed_names: list[str] = []
    if DT_STRTAB not in tags or DT_STRSZ not in tags:
        raise ValueError("Missing dynamic string table metadata.")
    dynstr_off = va_to_offset(tags[DT_STRTAB])
    dynstr_size = tags[DT_STRSZ]

    def getstr(offset: int) -> str:
        if offset < 0 or offset >= dynstr_size:
            return "<bad-string-offset>"
        start = dynstr_off + offset
        end = data.find(b"\0", start, dynstr_off + dynstr_size)
        if end < 0:
            return "<unterminated-string>"
        return data[start:end].decode("utf-8", "replace")

    for tag, value in dyn_entries:
        if tag == DT_NEEDED:
            needed_names.append(getstr(value))

    symoff = va_to_offset(tags[DT_SYMTAB])
    syment = tags[DT_SYMENT]
    if syment != 24:
        raise ValueError(f"Unexpected ELF64 dynsym size {syment}.")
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
        raise ValueError("Missing GNU/SysV hash table; cannot size dynsym.")

    symbols = []
    for index in range(symbol_count):
        pos = symoff + index * syment
        st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from("<IBBHQQ", data, pos)
        if not st_name:
            continue
        name = getstr(st_name)
        if name.startswith("<"):
            continue
        if st_shndx == 0 and st_value == 0:
            symbols.append({"index": index, "name": name, "value": 0,
                            "size": st_size, "info": st_info, "shndx": st_shndx,
                            "kind": "import"})
        elif name.startswith("Java_su_paramore_kawaiilua_ui_") or name == "JNI_OnLoad" or any(name.endswith(s) for s in AUTH_SUFFIXES):
            seg, fileoff, state = mapping(st_value, st_size)
            symbols.append({"index": index, "name": name, "value": st_value,
                            "size": st_size, "info": st_info, "shndx": st_shndx,
                            "kind": "export", "segment": seg, "fileoff": fileoff,
                            "state": state})

    imports = sorted({s["name"] for s in symbols if s["kind"] == "import" and s["name"] in IMPORT_CLUES})
    import_counts = collections.Counter(s["name"] for s in symbols if s["kind"] == "import")
    kawi_exports = [s for s in symbols if s["kind"] == "export" and s["name"].startswith("Java_su_paramore_kawaiilua_ui_")]
    auth_exports = [s for s in symbols if s["kind"] == "export" and any(s["name"].endswith(x) for x in AUTH_SUFFIXES)]

    def describe_address(label: str, va: int, length: int = 1) -> None:
        seg, off, state = mapping(va, length)
        if seg:
            print(f"{label}: VA=0x{va:x} {state}; PT_LOAD[{seg['index']}] "
                  f"range=0x{seg['va']:x}-0x{seg['va'] + seg['memsz']:x}; "
                  f"fileoff={('0x%x' % off) if off is not None else 'none'}")
        else:
            print(f"{label}: VA=0x{va:x} unmapped")

    print(f"Source: {source}")
    print(f"File size: {len(data):,} bytes")
    print(f"SHA-256: {hashlib.sha256(data).hexdigest()}")
    print(f"ELF: AArch64 ET_DYN; entry=0x{entry:x}; program_headers={phnum}; section_headers={shnum}")
    print("\nPT_LOAD mappings:")
    for seg in loads:
        flags = "".join(c for bit, c in ((4, "R"), (2, "W"), (1, "X")) if seg["flags"] & bit)
        print(f"  [{seg['index']}] VA=0x{seg['va']:08x} fileoff=0x{seg['offset']:08x} "
              f"filesz=0x{seg['filesz']:x} memsz=0x{seg['memsz']:x} flags={flags} align=0x{seg['align']:x}")

    print("\nDynamic initialization:")
    if DT_INIT in tags:
        describe_address("  DT_INIT", tags[DT_INIT], 4)
        seg, off, state = mapping(tags[DT_INIT], 4)
        if state == "file-backed" and off is not None:
            insn = struct.unpack_from("<I", data, off)[0]
            if (insn & 0x7C000000) == 0x14000000:
                displacement = sign_extend(insn & 0x03FFFFFF, 26) << 2
                target = tags[DT_INIT] + displacement
                print(f"  DT_INIT first instruction: B to 0x{target:x}")
                describe_address("  DT_INIT branch target", target, 4)
                target_seg, target_off, target_state = mapping(target, 0x20)
                if target_state == "file-backed" and target_off is not None:
                    branch_pc = target + 0x10
                    branch_off = target_off + 0x10
                    branch_insn = struct.unpack_from("<I", data, branch_off)[0]
                    if (branch_insn & 0x7C000000) == 0x14000000:
                        branch_disp = sign_extend(branch_insn & 0x03FFFFFF, 26) << 2
                        branch_target = branch_pc + branch_disp
                        print(f"  early branch at 0x{branch_pc:x}: B to 0x{branch_target:x}")
                        describe_address("  second branch target", branch_target, 4)
                tseg, toff, tstate = mapping(target, 4)
                if tstate == "file-backed" and toff is not None:
                    target_insn = struct.unpack_from("<I", data, toff)[0]
                    if (target_insn & 0x7C000000) == 0x14000000:
                        disp2 = sign_extend(target_insn & 0x03FFFFFF, 26) << 2
                        target2 = target + disp2
                        print(f"  branch-target first instruction: B to 0x{target2:x}")
                        describe_address("  second branch target", target2, 4)
    for tag, size_tag, label in ((DT_INIT_ARRAY, DT_INIT_ARRAYSZ, "DT_INIT_ARRAY"),
                                 (DT_FINI_ARRAY, DT_FINI_ARRAYSZ, "DT_FINI_ARRAY")):
        if tag in tags:
            size = tags.get(size_tag, 0)
            describe_address(f"  {label} ({size} bytes)", tags[tag], size or 1)
    if DT_FINI in tags:
        describe_address("  DT_FINI", tags[DT_FINI], 4)

    print("\nDependencies:")
    for name in needed_names:
        print("  ", name)
    if DT_SONAME in tags:
        print("  SONAME:", getstr(tags[DT_SONAME]))

    print(f"\nKawaii UI JNI exports: {len(kawi_exports)}")
    print("  name\tELF_VA\tsize\tstate\tPT_LOAD\tsection_index")
    for sym in sorted(kawi_exports, key=lambda x: x["value"]):
        seg = sym.get("segment")
        print(f"  {sym['name']}\t0x{sym['value']:x}\t0x{sym['size']:x}\t{sym['state']}\t"
              f"{seg['index'] if seg else '-'}\t{sym['shndx']}")
    print(f"\nAuthorization/bootstrap exports: {len(auth_exports)}")
    for sym in sorted(auth_exports, key=lambda x: x["value"]):
        seg = sym.get("segment")
        print(f"  {sym['name']}\t0x{sym['value']:x}\t0x{sym['size']:x}\t{sym['state']}\t"
              f"PT_LOAD[{seg['index']}]" if seg else f"  {sym['name']}\t0x{sym['value']:x}\tunmapped")

    print("\nMemory-management / asset / dynamic-loader imports present:")
    for name in imports:
        print(f"  {name} (dynsym entries: {import_counts[name]})")

    out_of_range = collections.Counter(s["shndx"] for s in symbols if s["kind"] == "export" and s["shndx"] >= shnum and s["shndx"] < 0xFF00)
    if out_of_range:
        print(f"\nExport section indices outside e_shnum={shnum}: {dict(out_of_range)}")

    reloc_counts = collections.Counter()
    for address_tag, size_tag, label in ((DT_RELA, DT_RELASZ, "RELA"), (DT_JMPREL, DT_PLTRELSZ, "PLT RELA")):
        if address_tag not in tags or size_tag not in tags:
            continue
        start = va_to_offset(tags[address_tag])
        size = tags[size_tag]
        ent = tags.get(DT_RELAENT, 24)
        if ent != 24:
            continue
        for i in range(size // ent):
            _, r_info, _ = struct.unpack_from("<QQq", data, start + i * ent)
            reloc_counts[(label, r_info & 0xFFFFFFFF)] += 1
    if reloc_counts:
        print("\nDynamic relocation counts (AArch64 relocation type IDs):")
        for (label, typ), count in sorted(reloc_counts.items()):
            print(f"  {label} type={typ}: {count}")

    init_array_state = mapping(tags[DT_INIT_ARRAY], tags.get(DT_INIT_ARRAYSZ, 1))[2] if DT_INIT_ARRAY in tags else None
    if init_array_state == "memory-only":
        print("\nNOTE: The init-array bytes are not file-backed. The on-disk ELF does not reveal the array's runtime contents.")
    if all(s.get("state") == "memory-only" for s in kawi_exports):
        print("NOTE: All exported Kawaii UI JNI entry-point addresses fall in memory-only PT_LOAD space in this on-disk image.")
        print("      The ELF file alone does not reveal the code bytes at those runtime addresses.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Original ZIP, APK, or extracted ARM64 .so")
    args = parser.parse_args()
    data, source = extract_library(args.input)
    inspect(data, source)


if __name__ == "__main__":
    main()
