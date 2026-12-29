# Initial static analysis — Kawaii Android client

**Status:** intake complete; Java/DEX account credential and request/response field flow mapped, Java native-load sequence recovered, and Kawaii JNI symbols found in memory-only ELF space. Native lease validation and native materialization remain unresolved. See [analysis/key-flow-investigation.md](key-flow-investigation.md), [analysis/account-auth-protocol.md](account-auth-protocol.md), and [analysis/native-bootstrap-loader.md](native-bootstrap-loader.md).  
**Source:** user-supplied package ZIP. No APK was installed or executed.

## 1. Confirmed package identity

The uploaded ZIP contains the target APK at:

`com.roblox.client-4C8Qw8zdFasxckG7dyDPog==/base.apk`

| Item | Observed value |
|---|---|
| ZIP size | 292,824,372 bytes |
| ZIP SHA-256 | `5a246e38f2ee5e89a97091d22263fdcd956d78600aec0303600eef2523fbf298` |
| APK size | 210,222,206 bytes |
| APK SHA-256 | `1169ba4901df00a56bd32f6efd016fa5a8d301393596569da756f05cd4e73ad1` |
| Android package | `com.roblox.client` |
| App label | `Kawaii <3` |
| Roblox client version | `2.750.2046` |
| versionCode | `25104` |
| minSdk / targetSdk | 26 / 36 |
| DEX files | 4 |

This is a Kawaii-customized Roblox Android package, not merely an unmodified Roblox APK. The manifest label and Kawaii-specific DEX classes/assets provide direct evidence.

## 2. Kawaii code locations

The APK contains Kawaii-specific classes across its DEX files:

- `classes.dex`: `su.paramore.kawaiilua.ui.KawaiiLuaBootstrap`, `KawaiiLuaRuntimeBridge`, and `su.kaede.kawaiilua.integrity.AppId` references.
- `classes4.dex`: a large Kawaii UI/runtime-related class set, including `KawaiiNativeUi`, `NativeWorkspace`, and the `su.paramore.kawaiilua.ui` namespace.
- Strings identify a `Kawaii MCP server`, `Kawaii console`, AutoExec, script workspace, and script-index functionality.

The names establish the presence of bootstrap/bridge/UI components. They do not, by themselves, reveal the complete native implementation or its call flow.

## 3. Bundled public Luau API reference

The APK contains:

`assets/ai/kawaii-api-reference.json`

Its embedded metadata says:

- Title: **Kawaii public Luau function reference**
- Date: 2026-09-26
- Scope: Kawaii-defined public Luau functions and returned-object methods; inherited host built-ins excluded
- 420 functions, 269 aliases, 689 public paths

Function groups include:

| Category | Count |
|---|---:|
| Instances and scripts | 44 |
| Console and input | 43 |
| Functions and metatables | 36 |
| Files and dialogs | 34 |
| Signals | 27 |
| Environment and execution | 26 |
| Debug | 25 |
| Drawing and fonts | 21 |
| JSON | 20 |
| Actor and state objects | 18 |
| Voice chat | 18 |
| Bit operations | 16 |
| RakNet | 16 |
| Hook filter objects | 15 |
| Encoding and cryptography | 13 |
| ImGui windows | 13 |
| net | 13 |
| Optional Synapse library | 10 |
| HTTP and WebSocket | 7 |
| Regular expressions | 5 |

Examples of documented API names include `getgenv`, `loadstring`, `identifyexecutor`, `hookfunction`, `hookmetamethod`, `getgc`, `getinstances`, `getnilinstances`, `gethiddenproperty`, `getscriptbytecode`, `Drawing.new`, `request`, `WebSocket.connect`, `raknet.add_send_hook`, and `net.on_receive`.

The reference's source metadata points to project paths such as:

- `project/ide-ui/src/main/cpp/kawaiilua_runtime.cpp`
- `project/ide-ui/src/main/cpp/compat_native.inc`

Those are embedded source-location annotations, not source files included in this APK. The reference also contains per-function availability notes; the presence of a documented name is not proof every function is available in every runtime state.

## 4. Runtime and tooling clues

Static strings in `classes4.dex` reveal several useful components:

- **Script execution and compilation:** compile-check Luau without running it; bounded Luau queries; script jobs with cancellation; a game-specific script index.
- **Workspace/files:** Scripts, AutoExec, Workspace, private notes, file dialogs, and limits on AutoExec count/total size.
- **MCP integration:** a Kawaii MCP server and helpers for listing scripts, reading source, and performing bounded inspection. One status string explicitly describes the exposed app state as having no shell or game-memory access.
- **Lifecycle:** strings state that unloading Kawaii stops scripts and removes its hooks from Roblox, with a restart required before it is loaded again.
- **Compatibility:** a Compatibility Mode option changes executor identity information and may affect scripts/loaders/key systems, according to the app's own UI text.

These strings provide leads for tracing the code. They are not yet a full implementation-level explanation.

## 5. UI asset provenance

The APK includes `assets/content/kawaii-dui/`.

Its `ORIGINS.json` explicitly attributes 28 listed UI image assets to Delta-related sources, including:

- `https://gloop-cdn.pages.dev/assets/content/Delta/...`
- entries from `Delta-test-723.1.apk:assets/gloop/dlt.zip`

The same file attributes `logo.png` to an existing Kawaii bunny branding asset. This is evidence of reused UI artwork; it does not establish that Kawaii reused Delta's executor/runtime code.

## 6. Native library inventory

The package dump includes an ARM64 `libroblox.so` of 111,912,920 bytes. The copy outside the APK and the copy inside the APK have the same SHA-256:

`5249f241dcc63dc2ea573355ec3a1526a694a84206d2ab2a39ef489d5e44bf28`

ELF inspection reports:

- AArch64 / 64-bit shared object
- Android NDK r28c build metadata
- Build ID: `30aaed76a78f97865af9cf76c7ef0c5005cdf440`
- stripped binary

It contains extensive Roblox/Luau engine strings. A plain string search did not find literal `Kawaii` markers in this library. That does **not** prove the library is unmodified: code can be integrated without retaining product-name strings, and a stock build comparison has not yet been performed.

## 7. What is not established yet

- Exact APK signing-certificate identity.
- Which native routines implement each Kawaii API binding.
- Whether Kawaii patches `libroblox.so` relative to the official Roblox 2.750.2046 build.
- The complete JNI call graph from the Kotlin/Java bridge into the Luau runtime.
- The precise origin of each Kawaii runtime subsystem.
- Runtime behavior under an instrumented test. The APK has not been executed.

## 8. Next analysis sequence

1. Decompile the four DEX files and map `KawaiiLuaBootstrap`, `KawaiiLuaRuntimeBridge`, `KawaiiNativeUi`, and `NativeWorkspace`.
2. Recover JNI declarations and determine which library exports/implements them.
3. Group the API reference source annotations by native function and inspect corresponding symbols/strings in the ARM64 binary.
4. Compare this `libroblox.so` against an official Roblox 2.750.2046 ARM64 build before describing any native changes as Kawaii patches.
5. Trace script storage, AutoExec, MCP boundaries, and the UI lifecycle from code rather than string evidence.

## Reproducibility

Run the standard-library-only inventory script:

```bash
python tools/inspect_kawaii_zip.py /path/to/com.roblox.client-4C8Qw8zdFasxckG7dyDPog==.zip
```

The script inventories the APK, parses key manifest values, scans DEX strings, summarizes the bundled API reference, and reports the UI asset provenance recorded by the APK. It does not execute the APK.
