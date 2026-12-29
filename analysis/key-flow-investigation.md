# Kawaii key / authorization flow — static DEX and ELF investigation

**Status:** Java/DEX authorization path mapped; JNI symbols located in the native library; native machine-code bodies and remote protocol details remain unresolved.  
**Date:** 2026-12-29  
**Target:** user-supplied Kawaii Android APK, package com.roblox.client, app label Kawaii <3, Roblox client 2.750.2046, versionCode 25104.  
**APK SHA-256:** 1169ba4901df00a56bd32f6efd016fa5a8d301393596569da756f05cd4e73ad1.

This is a focused, static investigation of the key/license requirement. No APK modifications have been made, and the APK has not been run under instrumentation.

## 1. Main finding

The app's account sign-in and access-lease flow is a Java/Kotlin + native authorization flow. The kawaii_... value is the account ID, not the separate purchase key:

1. A key-entry dialog passes the entered value into an obfuscated coordinator.
2. The coordinator makes a remote HTTP authorization request.
3. The coordinator passes challenge/response material through JNI methods in KawaiiLuaRuntimeBridge.
4. Runtime checks native authorization state as well as local persisted state.
5. The local authorization-related storage path uses Android Keystore and AES-GCM.

The visible dialog is therefore only one part of the gate.

## 2. User-visible entry points

### Key-entry dialog

The dialog implementation is su.paramore.kawaiilua.ui.p2$a0.

- Method: a(String, Activity, TextView, boolean, LinearLayout, ScrollView, TextView)
- DEX code-item offset: 0x3000d0
- It calls q2.i(Context), q2.a(Context, String) with the dialog value, and q2.e(Context).

The dialog controller p2 also has a(Activity, String, Runnable) at DEX offset 0x3004f4. It checks q2.c(Context) and q2.e(Context) before deciding whether to show or continue the dialog.

### License page

The UI class t2 contains the exact strings “License & free time”, “Open keysystem”, and “Free trials”. The constructor with these strings is at DEX offset 0x30ddc4.

Class t3 contains “License & free time” and “licenseRemaining”. Its method a(Context) at DEX offset 0x30f628 reads SharedPreferences and formats license/key-related status data.

### Similar-looking features that are not the same gate

- Class t4 contains a generic “Save key” dialog. No direct connection to Kawaii app-wide authorization was established.
- The k4 script catalog parser contains keySystem/noKeySystem metadata associated with rscripts.net. This appears to describe per-script loader requirements, not the app-wide Kawaii license gate.
- KawaiiNativeUi.d(String, String) contains the action strings “keysystem” and “refreshLicense”. It dispatches native UI actions, but those strings alone do not describe the complete authorization algorithm.

## 3. Coordinator and authorization handshake

The central coordinator is the obfuscated class su.paramore.kawaiilua.ui.q2.

| Coordinator method | DEX offset | Observed responsibility |
|---|---:|---|
| a(Context, String) | 0x301a4c | Normalizes the entered value and dispatches authorization work/state updates. |
| b(Context, String) | 0x302d00 | Obtains native authorization setup material, builds a JSON request, performs HTTP communication, and routes the response. |
| a(Context, String, String, String, JSONObject, long) | 0x301b5c | Parses response fields, Base64-decodes data, reads time values, performs digest/format checks, then calls the native authorize wrapper. |
| d(Context) | 0x30378c | Queries native authorization validity through the bridge. |
| e(Context) | 0x303964 | Combines native-validity and local-persistence checks. |
| f(Context) | 0x303af0 | Checks for a stored authorization-related entry in SharedPreferences. |
| q(Context) | 0x3040c8 | Reads/decrypts persisted data with AES-GCM and Android Keystore material. |
| h(Context) | 0x303be4 | Reads a Settings.Secure value and hashes it. The exact setting name is obfuscated. |
| e() | 0x3037ec | Builds/validates the authorization service URL from obfuscated string constants. |

The URL builder checks URL components. The actual endpoint and JSON field names remain obfuscated; no host or path is asserted here.

## 4. Java wrappers to JNI

The bridge wrapper methods are now mapped to their declared native calls:

| Java wrapper in KawaiiLuaRuntimeBridge | DEX offset | Native call |
|---|---:|---|
| a(Context, String) | 0x2b55bc | nativeBeginAuthorization(Context, String) |
| a(byte[], byte[]) | 0x2b5510 | nativeAuthorize(byte[], byte[]) |
| d() | 0x2b5dec | nativeAuthorizationValid() |
| e() | 0x2b5ea4 | nativeRevokeAuthorization() |
| f() | 0x2b5fe4 | nativeSuspendExpiredAuthorization() |

The coordinator calls these wrapper methods along the key-entry, server-response, and authorization-state paths.

## 5. Native ELF symbol findings

The APK contains the relevant JNI functions in:

- Library: lib/arm64-v8a/libzstd-jni-1.5.7-6.so
- SONAME: libzstd-jni-1.5.7-6.so
- Architecture: AArch64 / ELF64
- Size: 63,323,176 bytes
- SHA-256: a5c5299c271c0a7bffa2d5b77496b2b4c3ea1936e7179d6abb11f1f9927d3cac
- Dynamic symbol count recovered from GNU hash: 754

The ELF dynamic symbol table contains global function symbols for all five authorization JNI methods and JNI_OnLoad. Their ELF virtual addresses and symbol sizes are recorded in analysis/native-authorization-symbols.tsv.

### Important limitation: function bodies are not file-backed

All six symbol addresses fall inside a PT_LOAD memory region with:

- Virtual range: 0x0–0x24e26e0
- File size: 0x388
- Memory size: 0x24e26e0
- Flags: read + execute

The addresses are within the segment's memory range but beyond its file-backed portion. Therefore, the symbol table proves that the JNI entry points exist and gives their runtime ELF addresses and reported sizes, but the function bytes are not directly present at those addresses in the on-disk ELF image.

This is why ordinary static disassembly at those symbol addresses does not work. The native payload appears to rely on runtime-populated memory; the precise unpacking/loading mechanism has not been established. We do not claim to know the native validation algorithm.

The Java bootstrap path and full PT_LOAD/DT_INIT mapping are documented separately in [analysis/native-bootstrap-loader.md](native-bootstrap-loader.md). The initializer branch chain reaches 0x76726e8, whose first instruction block contains unusual constant-building and bitwise/shift operations; its role remains unknown.

## 6. Paid-plan “skip keysystem” path — correction

The APK contains a user-facing upgrade offer, but the traced Java implementation does not establish a local paid-entitlement bypass.

- NativeWorkspace.I() at DEX offset 0x2be18c builds a JSON object containing the “upgrade” action and the text “Upgrade to a paid plan for as low as {0} to skip the keysystem!”.
- NativeWorkspace.J() at DEX offset 0x2be210 calls r2.b(Context). If that call fails, it displays: “Open lua.paramore.su/buy in a browser to upgrade.”
- r2.b(Context) at DEX offset 0x307458 decodes a string and delegates to r2.a(Context, String, boolean).
- r2.a(Context, String, boolean) at DEX offset 0x307214 parses a URI, constructs an Android Intent, and calls startActivity.

This is evidence of an external upgrade/purchase launch path. It is not evidence that the APK locally checks a paid-plan entitlement, disables native authorization, or contains a supported keyless switch. The actual purchase entitlement may be handled externally or server-side; that has not been verified.

The purchase-protection messages in KawaiiLuaRuntimeBridge are a separate feature and are not treated as proof of the Kawaii paid license path.

See analysis/paid-plan-path.md for the focused evidence note.

## 7. Account ID versus paid keysystem

The kawaii_... string is the Kawaii account ID/sign-in credential, not the paid keysystem key. Kawaii's official release notes document a distinct free/keyless-hours mode alongside keysystem and paid time. See [analysis/official-access-model.md](official-access-model.md) for the official documentation cross-check and corrected project objective.

## 8. Free-trial path

The Free trials page is a display of server-provided account/subscription allowance. Its Refresh control triggers the account status refresh, and its Open keysystem control opens the keysystem route. Personal trial time is described in the app as time-saving only while Kawaii is in use. The subscription request first requires a non-empty saved account credential and errors before network access if it is absent. See analysis/free-trials-path.md. No pre-login or independent no-account activation path was identified.

## 9. Account credential and HTTP protocol

The credential format, storage, subscription endpoint, client/Farmer route selection, request fields, response lease fields, and usage-reporting separation are documented in [analysis/account-auth-protocol.md](account-auth-protocol.md). The report omits obfuscated signature/seal values and all credential/device-specific material.

## 10. Local state and device binding

Static DEX references show:

- SharedPreferences are used to check for stored authorization-related state.
- A separate path reads and decrypts persisted data.
- The decrypt path uses Cipher, GCMParameterSpec, AAD, and doFinal.
- Key material is obtained/generated through Android KeyStore and KeyGenParameterSpec APIs.
- A Settings.Secure value is read and hashed; the exact setting name is obfuscated.

This indicates protected local state and a device-derived input. It does not prove that the local preference alone grants access.

## 11. What this rules out

A cosmetic change to hide the dialog is not enough.

A Java-only change that makes one coordinator check return true is not a demonstrated solution: the execution path checks native authorization and local state, and the native runtime can retain authorization state independently.

The only candidate vendor-facing no-key route currently visible is the advertised paid upgrade flow, but this APK only shows its upgrade CTA and external purchase launch. Until the vendor confirms how the entitlement is granted and how it relates to native authorization, we cannot call that a verified keyless mode.

No APK patch has been made.

## 12. Next investigation steps

1. Ask the Kawaii team for the intended no-key build/configuration or a test entitlement for the authorized investigation.
2. Obtain a runtime trace or vendor-provided symbol/debug build so the memory-only native functions can be examined safely and accurately.
3. Map the exact remote endpoint and response schema from approved traffic logs or vendor documentation. The present DEX constants are obfuscated.
4. Determine whether the paid-plan entitlement is represented in the authorization service response or in a separate account/purchase service.
5. Only then identify the smallest supported change and test it on a separate APK copy.

## 13. Reproduction

Run the focused DEX navigation tool:

    python tools/scan_kawaii_keyflow.py /path/to/kawaii-base.apk

Run the native symbol inventory against the original ZIP, APK, or extracted ELF:

    python tools/inspect_kawaii_native_symbols.py /path/to/original-kawaii.zip

Inspect the Java bootstrap sequence and native ELF load layout:

    python tools/inspect_kawaii_bootstrap.py /path/to/original-kawaii.zip
    python tools/inspect_kawaii_native_layout.py /path/to/original-kawaii.zip

All tools use only the Python standard library and do not install or execute the APK.

## 14. Evidence limitations

- Static DEX and ELF analysis only; no runtime instrumentation was performed.
- The exact authorization service URL and JSON field names remain obfuscated.
- The native symbol names, ELF addresses, and symbol sizes are confirmed; native function bodies remain unresolved because the relevant addresses are not file-backed in this ELF.
- The Java loader sequence is confirmed, but the DT_INIT code's purpose and the runtime materialization routine are not yet established.
- The paid-plan text identifies an upgrade offer, not a verified entitlement check or local bypass.
- Method offsets and symbol addresses apply only to this exact APK/library build.


## Access-model correction and exact schema

The Kawaii account ID is the sign-in identity, not the paid keysystem key. The 2.1.2 APK has separate server models for licenseOverview and freeTrial. The former contains paidRemainingSeconds, paidSource, keysystem, hours and renewalSeconds; the latter contains global/personal free-time counters and eligibility/status windows. The trial UI state separately describes whether to show the keysystem and its URL.

The official release history and the exact decoded field inventory are in analysis/official-access-model.md. This confirms that the intended free/keyless hours path is a distinct product mode and that changing the account ID gate would target the wrong credential.
