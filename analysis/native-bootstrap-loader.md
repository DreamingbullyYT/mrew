# Kawaii native bootstrap and executable memory layout

**Status:** Java library-load sequence recovered; unusual ELF layout confirmed; exact native materialization/unpacking routine not yet isolated.  
**Date:** 2026-12-29  
**Source:** user-supplied Kawaii package ZIP and embedded base.apk.  
**Scope:** only the native initialization needed to understand the key/license bridge. No APK modifications and no runtime instrumentation.

## 1. Java-side bootstrap sequence

The relevant class is su.paramore.kawaiilua.ui.KawaiiLuaRuntimeBridge in classes4.dex.

| Method | DEX code-item offset | Observation |
|---|---:|---|
| e(String) | 0x2b5e2c | Iterates through the input string, XORs each UTF-16 character with 0xB530 (decimal 46384), appends the transformed character, and returns the decoded string. |
| p() | 0x2b7830 | Decodes the native library name, invokes System.loadLibrary(String), then invokes nativeBootstrap(Context). |

The p() method contains these encoded strings:

| DEX string index | Recovered text |
|---:|---|
| 22173 | Kawaii Application context is not initialized |
| 22152 | zstd-jni-1.5.7-6 |
| 22172 | Kawaii native bridge initialization failed |
| 22151 | :  |

The relevant call order in p() is:

1. Decode/check the application-context error text.
2. Decode zstd-jni-1.5.7-6.
3. Call System.loadLibrary("zstd-jni-1.5.7-6").
4. Call KawaiiLuaRuntimeBridge.nativeBootstrap(context).
5. Decode/use the native-bridge initialization failure text on the error path.

This confirms that the Java layer explicitly loads the native library and then performs a second, context-dependent bootstrap call. It does not reveal what nativeBootstrap does internally.

Reproduce this finding with:

    python tools/inspect_kawaii_bootstrap.py /path/to/original-kawaii.zip

The tool accepts the original ZIP, embedded APK, or classes4.dex.

## 2. Native library identity

The library is:

- APK path: lib/arm64-v8a/libzstd-jni-1.5.7-6.so
- SONAME: libzstd-jni-1.5.7-6.so
- Architecture: AArch64 / ELF64 little-endian
- ELF type: ET_DYN
- File size: 63,323,176 bytes
- SHA-256: a5c5299c271c0a7bffa2d5b77496b2b4c3ea1936e7179d6abb11f1f9927d3cac

The original package ZIP also contains a copy at:

com.roblox.client-4C8Qw8zdFasxckG7dyDPog==/lib/arm64/libzstd-jni-1.5.7-6.so

The outer-ZIP copy and embedded-APK copy are byte-identical (same size and SHA-256). They are not two different native builds.

## 3. ELF program-header layout

The library has 11 program headers and only 4 declared section headers. The loadable segments are:

| PT_LOAD | Virtual address | File offset | File size | Memory size | Permissions |
|---:|---:|---:|---:|---:|---|
| 1 | 0x00000000 | 0x00000000 | 0x388 | 0x24e26e0 | R-X |
| 2 | 0x024e4390 | 0x00000390 | 0x0 | 0xb7c70 | RW- |
| 3 | 0x0259c390 | 0x00000390 | 0x0 | 0x1a9978 | RW- |
| 4 | 0x02748390 | 0x00000390 | 0x0 | 0x1ffddb0 | R-X |
| 5 | 0x04748390 | 0x00000390 | 0x39ffc70 | 0x39ffc70 | R-X |
| 6 | 0x08148000 | 0x03a00000 | 0xb98 | 0xb98 | RW- |
| 7 | 0x0814cba0 | 0x03a00ba0 | 0x262f68 | 0x262f68 | RW- |

The significant feature is that PT_LOAD[1] and PT_LOAD[4] reserve large executable memory ranges with no corresponding file bytes (p_filesz=0 for PT_LOAD[4], and only 0x388 file-backed bytes for PT_LOAD[1]). The Kawaii JNI entry-point symbols fall within PT_LOAD[1]'s memory-only portion.

## 4. Kawaii JNI export placement

The dynamic symbol table contains 47 Kawaii UI JNI exports under Java_su_paramore_kawaiilua_ui_. All 47 have symbol values inside PT_LOAD[1]'s memory-only range.

The key symbols are:

| Export | ELF virtual address | Symbol size |
|---|---:|---:|
| nativeBeginAuthorization | 0x138f5ec | 0x1e80 |
| nativeAuthorize | 0x1391574 | 0x2058 |
| nativeAuthorizationValid | 0x1394220 | 0x5bc |
| nativeSuspendExpiredAuthorization | 0x13950a0 | 0xa44 |
| nativeRevokeAuthorization | 0x1395ae4 | 0x8c |
| JNI_OnLoad | 0x1395f74 | 0x10c |
| nativeBootstrap | 0x13960fc | 0x650 |

These are valid dynamic-symbol records with addresses and sizes, but the file does not contain machine-code bytes at those virtual addresses. They therefore cannot be disassembled directly from the on-disk image.

The export records use section index 14 although the ELF declares only 4 section headers. This indicates incomplete or deliberately nonstandard section metadata; it is not, by itself, proof of a particular packer.

## 5. Initialization metadata

The dynamic section reports:

- DT_INIT = 0x71d2f84, file-backed at file offset 0x2a8af84.
- The first instruction at DT_INIT is an AArch64 unconditional branch to 0x71a28cc.
- The block at 0x71a28cc stores a constant and branches at 0x71a28dc to 0x76726e8.
- DT_INIT_ARRAY = 0x2595088, size 0x5f0 (1520 bytes). This address is in PT_LOAD[2], a memory-only segment.
- DT_FINI_ARRAY = 0x2595078, size 0x10. This address is also in PT_LOAD[2], a memory-only segment.
- DT_FINI = 0x494f284, which is file-backed.

The visible DT_INIT branch chain reaches file-backed but heavily obfuscated code. At 0x76726e8, the first instructions build a constant in x22 with MOVZ/MOVK, then apply ORN, LSL/LSR, and UBFX operations before saving registers. This unusual sequence is opaque in context; it is not enough to label the code a decryptor or unpacker. The current static pass has not established which routine copies, decompresses, decrypts, maps, or registers the Kawaii JNI code.

Because JNI_OnLoad itself is located in memory-only space, some initialization/materialization mechanism must make that entry point executable before the VM can successfully use it. The file-backed DT_INIT path is the strongest initialization lead, but its exact behavior is not yet demonstrated.

## 6. Imports that may be relevant

The dynamic symbol table includes imports for:

- mmap, mprotect, munmap
- dlopen, dlsym, dlclose
- AAssetManager_open, AAsset_read, AAsset_close
- read, open, readlink
- process_vm_readv

These imports make memory mapping, dynamic loading, asset access, and process-memory operations available to the library. Import presence is not proof that a particular function is used by the bootstrap path. The current static scan has not assigned reliable call sites for those imports.

The APK file listing did not reveal a separately named native payload file. That does not rule out an embedded or opaque payload inside the large native library or another asset.

## 7. Interpretation

Supported by the evidence:

- Java loads zstd-jni-1.5.7-6 and then calls nativeBootstrap(context).
- All 47 Kawaii UI JNI exports and JNI_OnLoad point into memory-only executable space in the on-disk ELF.
- The library has a file-backed DT_INIT entry point and large zero-file-size executable/writable load regions.
- Several memory-management, dynamic-loader, and Android asset APIs are imported.

Not established:

- Whether the runtime image is decrypted, decompressed, copied, generated, or registered from another representation.
- Which exact DT_INIT routine populates each memory-only symbol.
- Whether mmap/mprotect are used for that task or for another subsystem.
- The machine-code logic of the authorization functions.
- The remote authorization protocol.

The structure is consistent with a custom packed/virtualized runtime layout, but static file metadata alone is insufficient to identify the exact mechanism.

## 8. Next practical step

The next decisive input is a vendor-approved debug/symbol build or a runtime trace from an authorized test build. That would let us observe the initialization boundary without guessing at code that is absent from the file image.

No authorization checks have been altered, and no patched APK has been produced.
