# Required vendor/debug inputs for the next native step

**Purpose:** continue the authorized Kawaii key/license investigation without guessing at code that is absent from the on-disk ELF image.

## Exact target identity

Please match this target when supplying symbols or a debug build:

- Android package: com.roblox.client
- App label: Kawaii <3
- Roblox client version: 2.750.2046
- versionCode: 25104
- APK SHA-256: 1169ba4901df00a56bd32f6efd016fa5a8d301393596569da756f05cd4e73ad1
- Native library: lib/arm64-v8a/libzstd-jni-1.5.7-6.so
- Native library SHA-256: a5c5299c271c0a7bffa2d5b77496b2b4c3ea1936e7179d6abb11f1f9927d3cac

A different Kawaii/Roblox build may have different offsets and must be treated as a separate target.

## Minimal useful inputs

Any one of the following would move the investigation forward:

1. **Matching unstripped native library or split debug symbols.** The current JNI symbols are exported in ELF dynamic metadata but their addresses are not file-backed. A matching unstripped .so, separate DWARF/debug file, link map, or symbol package would allow us to identify the native bootstrap and authorization functions accurately.
2. **Vendor-provided debug build.** Ideally it should log the return/error state of nativeBootstrap, nativeBeginAuthorization, nativeAuthorize, and nativeAuthorizationValid without logging entered keys, tokens, or private account data.
3. **Documented internal test entitlement/configuration.** A vendor-supported test flag or test account that skips the external key process is the cleanest way to validate the intended keyless behavior.
4. **Authorization service test contract.** A non-production endpoint/schema or mock response definition would help distinguish key submission, device binding, expiry, and entitlement decisions without guessing the obfuscated wire format.

## Useful runtime trace fields

For a vendor-owned debug build, the following are sufficient:

- device ABI and Android version;
- app and native-library version/hash;
- library load success/failure;
- nativeBootstrap return code and error category;
- whether JNI_OnLoad completed;
- whether nativeAuthorizationValid returned true/false;
- high-level authorization state transitions (not raw key material);
- whether the upgrade entitlement is evaluated by the client or server.

Avoid collecting production keys, cookies, account tokens, personal identifiers, or raw purchase credentials.

## Why this is needed

In the current file, 47 Kawaii UI JNI exports plus JNI_OnLoad point into a memory-only executable PT_LOAD range. The file-backed DT_INIT initializer branches into opaque code, but the static image alone does not establish how the memory-only code is populated. A same-build symbol/debug artifact or a trace from the vendor's own diagnostic build is the correct evidence source for that boundary.

## Current reproducible tools

- DEX bootstrap sequence: python tools/inspect_kawaii_bootstrap.py /path/to/original-kawaii.zip
- ELF layout and export map: python tools/inspect_kawaii_native_layout.py /path/to/original-kawaii.zip
- Focused authorization JNI symbols: python tools/inspect_kawaii_native_symbols.py /path/to/original-kawaii.zip

No authorization checks have been modified.
