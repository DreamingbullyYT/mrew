# Kawaii key / authorization flow — static DEX investigation

**Status:** Java/DEX call path mapped; native authorization implementation and remote protocol details still unresolved.  
**Date:** 2026-12-29  
**Target:** user-supplied Kawaii Android APK, package \`com.roblox.client\`, app label \`Kawaii <3\`, Roblox client \`2.750.2046\`, versionCode \`25104\`.  
**APK SHA-256:** \`1169ba4901df00a56bd32f6efd016fa5a8d301393596569da756f05cd4e73ad1\`.

This document is intentionally limited to the key/license requirement. It records static evidence from the DEX files; it is not a full decompilation and does not claim runtime confirmation.

## 1. Main finding

The key system is implemented as a coordinated Java/Kotlin + native authorization flow. It has at least four distinct pieces:

1. A key-entry dialog that passes user input into an obfuscated coordinator.
2. A remote HTTP authorization exchange whose URL and JSON field names are obfuscated in the DEX.
3. Native authorization entry points exposed by \`KawaiiLuaRuntimeBridge\`.
4. Local persistence of authorization-related state, including encrypted data protected by Android Keystore.

The runtime is not gated by only a visible dialog. The DEX caller map shows the script-execution callback checking authorization state before proceeding.

## 2. User-visible entry points

### Key-entry dialog

The dialog implementation is \`su.paramore.kawaiilua.ui.p2$a0\`.

- Method: \`a(String, Activity, TextView, boolean, LinearLayout, ScrollView, TextView)\`
- DEX code offset: \`0x3000d0\`
- The method obtains the application context and calls the authorization coordinator:
  - \`q2.i(Context)\`
  - \`q2.a(Context, String)\` with the dialog's supplied string
  - \`q2.e(Context)\` to refresh/check state after the operation

This is the strongest direct evidence that the entered value is routed into the authorization subsystem.

The dialog controller \`p2\` has:

- Method: \`a(Activity, String, Runnable)\`
- DEX code offset: \`0x3004f4\`
- It checks coordinator state through \`q2.c(Context)\` and \`q2.e(Context)\` as part of deciding whether to show/continue the dialog.

### License page

The UI class \`t2\` contains the exact strings:

- \`License & free time\`
- \`Open keysystem\`

The constructor containing those strings is at DEX code offset \`0x30ddc4\`.

Class \`t3\` also contains \`License & free time\` and \`licenseRemaining\` strings. This is consistent with a license/status page rather than the generic script-key metadata parser.

### Similar-looking features that are not the same gate

- Class \`t4\` contains a generic \`Save key\` dialog. Its presence alone does not connect it to Kawaii authorization, so it is not treated as the key-entry dialog.
- The \`k4\` script catalog parser contains \`keySystem\` / \`noKeySystem\` metadata associated with \`rscripts.net\`. That appears to describe per-script loader/key requirements, not the app-wide Kawaii license gate.
- \`KawaiiNativeUi.d(String, String)\` contains action strings \`keysystem\` and \`refreshLicense\`, indicating native UI actions for opening/refreshing license state. The complete event route has not yet been mapped.

## 3. Coordinator and authorization handshake

The central coordinator is the obfuscated class:

\`su.paramore.kawaiilua.ui.q2\`

Its package-local name is obfuscated, but its callers and method references make its role clear.

| Coordinator method | DEX offset | Observed responsibility |
|---|---:|---|
| \`a(Context, String)\` | \`0x301a4c\` | Normalizes the entered string, then dispatches authorization work and state updates. |
| \`b(Context, String)\` | \`0x302d00\` | Builds a JSON request, performs an HTTP POST, reads the response, and dispatches response handling. It also calls the bridge overload that corresponds to native authorization setup. |
| \`a(Context, String, String, String, JSONObject, long)\` | \`0x301b5c\` | Parses response fields, Base64-decodes data, reads time values, performs digest/format checks, and calls the native authorize bridge. |
| \`d(Context)\` | \`0x30378c\` | Checks native authorization validity through the bridge. |
| \`e(Context)\` | \`0x303964\` | Combines native-validity and local-persistence checks when evaluating authorization state. |
| \`f(Context)\` | \`0x303af0\` | Checks whether the relevant value exists in SharedPreferences. |
| \`q(Context)\` | \`0x3040c8\` | Reads and decrypts persisted data using AES-GCM and Android Keystore. |
| \`h(Context)\` | \`0x303be4\` | Reads a value through \`Settings.Secure\`, hashes it with a message digest, and returns the derived value. |
| \`e()\` | \`0x3037ec\` | Constructs and validates the authorization service URL from obfuscated string constants. |

The URL builder checks the parsed URL's host, scheme, user-info, path, query, and fragment. The actual endpoint strings are encrypted/obfuscated, so this report does not name a host or path.

The POST method writes a JSON body, reads the HTTP response, parses JSON, and invokes the response handler. The response handler uses obfuscated JSON keys and a Base64-decoded value. The exact wire schema and cryptographic meaning of each field are not yet established.

## 4. Native authorization boundary

The DEX declares these JNI methods on \`KawaiiLuaRuntimeBridge\`:

| Native method | Signature | Meaning established by the declaration/name |
|---|---|---|
| \`nativeBeginAuthorization\` | \`(Context, String) -> String[]\` | Native authorization setup/challenge step. |
| \`nativeAuthorize\` | \`(byte[], byte[]) -> boolean\` | Native authorization acceptance/validation step. |
| \`nativeAuthorizationValid\` | \`() -> boolean\` | Native authorization-state query. |
| \`nativeRevokeAuthorization\` | \`() -> void\` | Revokes native authorization state. |
| \`nativeSuspendExpiredAuthorization\` | \`() -> boolean\` | Handles expired authorization state. |

The DEX caller map links the coordinator's input/response/validity methods to bridge wrappers for these native entry points. The runtime execution callback \`KawaiiLuaRuntimeBridge.onExecute(String, String)\` references the coordinator's native-validity, local-state, and combined-state checks.

**Important:** these are declarations and call references. The APK's native library is stripped; the actual machine-code implementation has not yet been mapped to function bodies. We therefore do not claim to know the native validation algorithm.

## 5. Local state and device binding

The app does not simply keep a plaintext key in preferences.

Static references show:

- SharedPreferences are used to check for a stored authorization-related entry.
- A separate read path obtains an encrypted stored value.
- The decrypt path uses \`Cipher\`, \`GCMParameterSpec\`, AAD, and \`doFinal\`.
- A key is obtained/generated through Android's \`KeyStore\` and \`KeyGenParameterSpec\` APIs.
- A \`Settings.Secure\` value is read and hashed. The exact setting name remains obfuscated, so it is not labelled as a specific Android identifier here.

This indicates local state is both persisted and protected, with at least one device-derived input. It does not prove that the local preference alone grants access.

## 6. Additional supported-feature clue

\`NativeWorkspace.I()\` contains the user-facing string:

> Upgrade to a paid plan for as low as {0} to skip the keysystem!

This is evidence that the app advertises a paid-plan route that skips the key system. It is not yet proof of how the entitlement is checked or whether it disables the same native authorization state. We should inspect this route before proposing any binary change; it may be the intended vendor-supported path.

## 7. What this rules out

A cosmetic change to hide the dialog is not enough.

A Java-only change that makes one coordinator check return true is also not a demonstrated solution: the execution path references native validity and local state, and the native runtime can retain an independent authorization state. A reliable no-key implementation must follow the actual Kawaii-supported entitlement/build route or be designed with the vendor's intended authorization contract.

No APK patch has been made in this investigation.

## 8. Next investigation steps

1. Map the wrapper method bodies in \`KawaiiLuaRuntimeBridge\` to confirm exactly how each Java wrapper invokes the JNI declarations.
2. Identify the native library containing the JNI implementation and map the native method entry points to ARM64 code. The library is stripped, so this will require ELF-aware analysis rather than plain string searches.
3. Decode the q2 URL and request/response field constants to identify the service contract. Do not assume a hostname or endpoint from unrelated \`rscripts.net\` script-catalog strings.
4. Trace the paid-plan “skip keysystem” feature back to its entitlement check and determine whether it is the official keyless route.
5. Only after the owner confirms the intended no-key behavior, identify the smallest supported change and test it on a separate copy of the APK.

## 9. Reproduction

Run the focused standard-library DEX scanner:

\`\`\`bash
python tools/scan_kawaii_keyflow.py /path/to/kawaii-base.apk
\`\`\`

The scanner lists key/license-related methods in Kawaii's UI package, call references, code offsets, and declared method names. It is a navigation aid, not a decompiler. It does not install or execute the APK.

## 10. Evidence limitations

- Static DEX analysis only; the APK has not been run under instrumentation in this investigation.
- The exact authorization service URL and JSON field names remain obfuscated.
- Native function bodies and the full JNI call graph remain unconfirmed.
- The paid-plan skip string identifies a feature claim, not a verified implementation path.
- Method offsets are DEX code-item offsets for this exact APK build and should not be reused against another version.
