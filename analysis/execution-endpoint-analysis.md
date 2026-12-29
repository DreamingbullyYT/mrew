# Kawaii client execution endpoint — what the current evidence shows

**Target:** Kawaii Android client 2.1.2 / Roblox 2.750.2046 / versionCode 25104.  
**Status:** original archive rechecked; Java-side execution call chain recovered through the HTTP response handoff. Exact HTTP verb, decrypted field names, server semantics, and native-side behavior remain unresolved.  
**Important distinction:** this report describes the APK's *client/server execution protocol*. It does not claim that the endpoint itself executes Lua scripts on the server.

## 1. Confirmed endpoint family

The DEX helper class `su.paramore.kawaiilua.ui.f2` exposes two parallel endpoint families selected by a boolean mode input:

| Mode | Authorization endpoint | Execution endpoint |
|---|---|---|
| Client | `/api/client/auth` | `/api/client/execution` |
| Farmer | `/api/farmer/auth` | `/api/farmer/execution` |

The mode value is supplied by `KawaiiLuaRuntimeBridge.j()`, which returns a static bridge flag. The same flag is set in an unload lifecycle path, so the current evidence does not justify interpreting it as a user-selectable “keyless” switch. The Farmer branch has separate Farmer account/subscription errors and should not be mixed into the ordinary client path.

## 2. Request metadata that the helper constructs

The helper methods recorded in the DEX evidence table show that the request builder can add these JSON fields:

- `protocol`
- `hwid`
- `nonce`
- `instanceId`
- `usage`

A related helper constructs nonce/digest/instance metadata. The evidence establishes that these fields are part of the protocol-building code; it does not establish that every field is sent on every execution request, nor does it reveal their exact values or semantics.

Interpretation, with confidence labels:

| Field | What can safely be said |
|---|---|
| `protocol` | Protocol/version discriminator; helper also inspects protocol in a response. Exact accepted values unknown. |
| `hwid` | A device-related identifier is included in request metadata. Exact derivation and stability are not established here. |
| `nonce` | Per-request challenge/freshness value is used by the protocol helper. Exact generation and server validation are not established here. |
| `instanceId` | Client instance identifier is included and inspected in a response helper. Exact lifecycle is unknown. |
| `usage` | Usage-related metadata is included. Exact schema and whether it is telemetry, quota accounting, or protocol state are unknown. |

Do not treat field names as a complete protocol specification.

## 3. Recovered Java-side execution call chain

The uploaded archive was rechecked against the earlier artifact: ZIP SHA-256 `5a246e38f2ee5e89a97091d22263fdcd956d78600aec0303600eef2523fbf298`; embedded APK SHA-256 `1169ba4901df00a56bd32f6efd016fa5a8d301393596569da756f05cd4e73ad1`. The APK contains `classes.dex` through `classes4.dex`. The following findings come from a fresh static pass over those DEX files.

### Entry point

`KawaiiLuaRuntimeBridge.onExecute(String, String)` (classes4.dex, code item offset `0x2b7d3c`) is the Java callback entered for an execution request. It:

1. obtains the application context;
2. checks `q2.d(context)` and `q2.f(context)`;
3. checks the combined `q2.e(context)` gate;
4. validates/normalizes the two input strings through bridge helpers;
5. schedules the execution work on a `ThreadPoolExecutor`.

The exact user-visible meaning of both input strings is not decoded in this pass.

### Execution request coordinator

`q2.a(Context, String, String, boolean)` (classes4.dex, code item offset `0x302160`) is the key execution coordinator. Its invoke sequence includes:

- local/native preflight (`q2.d`, `q2.i`, `q2.q`);
- `KawaiiLuaRuntimeBridge.nativeBeginExecution(String, String)`;
- request metadata construction through `f2.a(boolean, String, String, String)`;
- endpoint selection through `f2.b(boolean)`;
- URL/HTTP connection setup and writing a serialized JSON request body;
- reading the HTTP response;
- parsing a boolean result and a string field, Base64-decoding response material;
- passing the decoded response material to `KawaiiLuaRuntimeBridge.nativeQueue(String, String, byte[], byte[])`.

The method also disconnects the HTTP connection and clears temporary byte arrays on success and error paths. This proves that the execution endpoint is part of a request/response handoff to the local native runtime. It does **not** prove that the server executes the Lua source. The actual HTTP verb is still not recovered because the method/constant strings are obfuscated in the DEX.

### Authorization gates are separate from the execution exchange

The call graph shows `q2.e(Context)` calls both `q2.d(Context)` and `q2.f(Context)`. `q2.d` checks elapsed/native bridge state; `q2.f` checks for a stored value in the app's private preferences. The earlier account-auth analysis identifies the saved account credential and native authorization lease as separate gates. This reinforces that the execution request is not simply the initial account login request.

The execution coordinator's response parser reads an `optBoolean` and a `getString`, then Base64-decodes the string before handing bytes to native code. The actual JSON property names are themselves obfuscated and were not decoded in this pass. We therefore cannot label them as `permit`, `lease`, `script`, or any other semantic field without further evidence.

**Current interpretation:** this endpoint is a per-execution or execution-work-item protocol bridge: Java starts a native execution operation, performs a server request, then queues response material back into the native runtime. Whether it is a permission check, payload/config delivery, integrity exchange, accounting operation, or combination remains unknown.

## 4. How it differs from the other requests

| Route | Best-supported role | What it is not proven to do |
|---|---|---|
| `/api/account/subscription` | Account status and free/paid/keysystem state refresh | Not the execution request itself |
| `/api/client/auth` | Initial client authorization exchange and server-issued lease | Not proven to carry script source |
| `/api/client/execution` | Separate execution-related protocol | Not proven to execute scripts remotely |
| `/api/client/usage` | Separate usage-reporting request | Not proven optional; not the primary auth endpoint |

The Kawaii Lua runtime and Roblox client are local components. The endpoint name alone is not evidence that Lua source is uploaded or that scripts are run on Kawaii's servers.

## 5. Remaining questions

The Java-side call chain is now known, but these points remain unresolved:

1. The exact HTTP verb and decrypted request/response JSON property names.
2. The semantics of the response boolean and Base64 string.
3. Whether the server response contains a permit, execution payload, configuration, integrity result, usage state, or multiple items.
4. Whether this coordinator runs once per submitted script, once per queued execution, or in another cadence.
5. What native `nativeBeginExecution` and `nativeQueue` validate or consume internally.
6. Whether `/api/client/usage` is called separately from this execution exchange and at what lifecycle points.
7. Timeout/retry behavior and the exact behavior when local/native preflight fails.

For runtime confirmation, use a Kawaii-approved diagnostic build or a controlled test session with secrets redacted. Capture only host/path, method, timing, sizes, status codes, and high-level lifecycle phase. Do not retain account IDs, authorization headers, tokens, nonces, device identifiers, or script contents.

## 6. DEX call-site tracing tool

The DEX navigation tool at `tools/scan_kawaii_keyflow.py` has been expanded for this investigation. In addition to the account and native-authorization coordinators, it now includes:

- every method declared by the `f2` endpoint/protocol helper;
- Kawaii-package methods that directly reference an `f2` method;
- methods containing execution/protocol markers such as the client/Farmer execution routes, `protocol`, `nonce`, `hwid`, `instanceId`, and `usage`;
- DEX code-item offsets and invoke targets for each matching method.

Run it against the original package archive, the embedded APK, or an individual DEX file:

```bash
python tools/scan_kawaii_keyflow.py /path/to/original-kawaii.zip
```

**Status:** the uploaded archive is now available and has been scanned. The Java-side execution coordinator and its native handoff are recovered as described above. The existing scanner remains a navigation aid; the detailed method/call sequence was confirmed with a direct DEX code-item pass. The original archive is not committed to GitHub.

This tool is a static navigation aid. A method reference or matching string identifies a candidate path; it does not by itself prove that the method runs on every script execution.

## 7. Current conclusion and next evidence

The endpoint is not just a generic account-status refresh. The Java client starts a native execution operation, constructs an execution-protocol request, exchanges data with the selected client/Farmer endpoint, then queues decoded response bytes back into the native runtime. This is the strongest evidence so far that the endpoint participates directly in the execution pipeline.

However, it is still not proven that the endpoint executes scripts remotely, nor what exact authorization or payload semantics its response carries. The DEX string constants used for HTTP methods and JSON keys are obfuscated. The native implementation is in the stripped ARM64 library, so understanding `nativeBeginExecution` and `nativeQueue` may require the vendor's debug/symbol build or further native analysis.

No authorization or execution checks have been modified. The next safe step is to finish mapping the obfuscated string decoder and document the decoded protocol fields, then compare that with a vendor-approved diagnostic trace with secrets redacted.


## 8. Decoded runtime messages

A fresh string-table pass also confirmed that the bridge's reversible string transform uses XOR key `0xB530`. Decoding the relevant DEX string entries reveals these user-facing runtime states:

- "You're out of free and paid time. Complete the keysystem or buy a key at lua.paramore.su to run scripts."
- "Your Kawaii access is active again. Run the script again."
- "Authorization expired during VM construction. Rejoin after sign-in."
- "Execution authorization failed."
- "Kawaii authorization expired. Sign in before running scripts."
- "Kawaii authorization is unavailable. Check your connection and try again."
- "Kawaii's in-game Luau runtime is not attached. Open the patched Roblox client."

These strings establish that the client distinguishes exhausted access, expired authorization, failed execution authorization, and a missing runtime attachment. They do **not** by themselves identify the exact branch or native condition that produces each message. They are client-side diagnostics, not decoded HTTP JSON keys.

Decoded message inventory: [decoded-runtime-messages.md](decoded-runtime-messages.md).

## 9. Extracted APK snapshot

The uploaded APK was unpacked into 2,442 entries and verified against the previously recorded APK hash. The extraction policy and reproducible script are documented in [apk-extraction.md](apk-extraction.md), and the tool is [extract_kawaii_apk.py](../tools/extract_kawaii_apk.py). The complete extracted tree is distributed separately because its archive exceeds GitHub's regular 100 MB file limit.
