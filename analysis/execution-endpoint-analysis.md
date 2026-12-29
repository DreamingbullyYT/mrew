# Kawaii client execution endpoint — what the current evidence shows

**Target:** Kawaii Android client 2.1.2 / Roblox 2.750.2046 / versionCode 25104.  
**Status:** endpoint family and request metadata helper mapped; exact call sites, response schema, and runtime effect are not yet fully recovered.  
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

## 3. What the execution endpoint appears to do

The static evidence supports the following limited conclusion:

- The client has a distinct execution-related request path in addition to its initial authorization/lease path.
- The endpoint is paired with the authorization route for the same product mode.
- The helper layer builds and inspects protocol metadata around that request.
- The app's execution callback separately checks the combined local/native authorization state before proceeding.

That suggests the execution endpoint participates in an execution-time client/server protocol, potentially validating or refreshing execution permission/state. **It does not yet prove** whether it returns a per-run permit, a short-lived execution lease, configuration, accounting information, or some combination.

The currently indexed evidence does not show the full call site, exact HTTP method, request body, response fields, or whether the endpoint is contacted once per script, once per session, or periodically. Those are the next facts to recover.

## 4. How it differs from the other requests

| Route | Best-supported role | What it is not proven to do |
|---|---|---|
| `/api/account/subscription` | Account status and free/paid/keysystem state refresh | Not the execution request itself |
| `/api/client/auth` | Initial client authorization exchange and server-issued lease | Not proven to carry script source |
| `/api/client/execution` | Separate execution-related protocol | Not proven to execute scripts remotely |
| `/api/client/usage` | Separate usage-reporting request | Not proven optional; not the primary auth endpoint |

The Kawaii Lua runtime and Roblox client are local components. The endpoint name alone is not evidence that Lua source is uploaded or that scripts are run on Kawaii's servers.

## 5. What we need to establish next

A reliable answer requires the complete DEX call chain around `f2` and the HTTP response handler. The next static pass should recover:

1. All call sites of the client execution URL builder.
2. The exact HTTP method and request-body construction at each call site.
3. The response parser and every field it reads.
4. Whether the call occurs on startup, script submission, execution start, execution completion, periodic refresh, or unload.
5. Whether the request is skipped when native authorization is invalid, and what happens on timeout or server error.
6. Whether `/api/client/usage` is called separately from execution and at what lifecycle points.

For runtime confirmation, use a Kawaii-approved diagnostic build or a controlled test session with secrets redacted. Capture only host/path, method, timing, sizes, status codes, and high-level lifecycle phase. Do not retain account IDs, authorization headers, tokens, nonces, device identifiers, or script contents.

## 6. Current conclusion

We can say that `/api/client/execution` is a distinct execution-protocol endpoint with client/Farmer variants and structured request metadata. We cannot yet say exactly what the server returns or whether it is mandatory for each execution.

Therefore, the earlier shorthand “execution lease/action” should be treated as a hypothesis, not a confirmed description. More exact call-site and response-handler recovery is needed before classifying it as essential runtime traffic, optional reporting, or an authorization check.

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

**Status:** the scanner update is committed, but this expanded trace has not yet been run against the APK in the current working session. The Kawaii archive/APK is not present in the current conversation files, Library, or mounted workspace. Therefore, the exact caller chain, HTTP method, request body, response parser, and lifecycle timing remain unverified.

This tool is a static navigation aid. A method reference or matching string identifies a candidate path; it does not by itself prove that the method runs on every script execution.

## 7. Current conclusion and next input

The execution endpoint is confirmed as a separate protocol family, but its runtime role is still unresolved. The next evidence needed is the **same Kawaii 2.1.2 ZIP/APK used for the earlier analysis**, or at minimum its `classes*.dex` files. Once supplied, the expanded scanner can recover the Java-side call graph and narrow the remaining questions. Native behavior may still require the vendor's debug/symbol build because the relevant JNI code is not file-backed in the supplied ELF.

No endpoint behavior has been assumed from its name, and no authorization or execution checks have been modified.
