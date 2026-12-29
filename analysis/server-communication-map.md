# Kawaii server communication and dependency map

**Target:** Kawaii Android client 2.1.2 / Roblox 2.750.2046 / versionCode 25104.  
**Evidence:** static DEX and ELF reports already committed in this repository.  
**Status:** endpoint families and Java-side roles mapped; native authorization semantics and live traffic behavior remain unresolved.  
**Scope:** identify what communicates with Kawaii services and what each communication appears to support. This report does not propose forging leases, manufacturing account credits, or disabling authorization.

## 1. Executive summary

The APK does not appear to have one isolated "keysystem request" that can safely be removed while leaving the rest untouched.

The Java-side protocol exposes several distinct request families:

- account/subscription status;
- client authorization and lease issuance;
- execution-related requests;
- usage reporting;
- a separate Farmer product route.

The account-status and client-authorization calls are part of the observed access path. Usage reporting is a separate request family, but its optionality and exact data retention are not established. The APK also opens a web page for the keysystem; that browser route is not itself proof of a separate client API.

**Practical consequence:** blocking every Kawaii request is not a safe keyless implementation. The current evidence predicts that account status will stop refreshing and the native authorization gate will not receive its expected server-issued lease. Whether any runtime subsystem can operate offline has not been demonstrated.

## 2. Observed Kawaii service routes

The base URL assembled by the Java coordinator is `https://lua.paramore.su`.

| Path | Observed method | Role indicated by the client | Dependency classification |
|---|---|---|---|
| `/api/account/subscription` | GET-style | Refreshes account status, including separate `freeTrial` and `licenseOverview` models | Account/access-state dependency |
| `/api/client/auth` | POST | Starts the client authorization exchange and obtains lease/session/time fields | Authorization gate |
| `/api/client/execution` | Request helper exposed by `f2` | Separate client execution-related protocol | Exact call sites, method, response schema, and runtime effect remain unknown; see [execution-endpoint-analysis.md](execution-endpoint-analysis.md) |
| `/api/client/usage` | POST | Sends a separate usage payload | Reporting/telemetry candidate; whether optional is unknown |
| `/api/farmer/auth` | POST | Separate Farmer authorization/product route | Not a generic keyless route |
| `/api/farmer/execution` | Request helper exposed by `f2` | Separate Farmer execution-related protocol | Exact request/response semantics remain unknown |

The APK also contains the decoded web destination `https://lua.paramore.su/account/keysystem`, shown through an **Open keysystem** UI action. This is a browser destination, not evidence that the APK has a standalone `/api/keysystem` endpoint.

## 3. What is known about the account and authorization exchange

### Account status

The status coordinator reads the saved encrypted Kawaii account credential before opening the subscription request. When that credential is absent, the observed Java method returns an error before creating the HTTP request.

The response model contains two distinct concepts:

- `freeTrial`: global/personal free-time counters and eligibility/status fields;
- `licenseOverview`: paid-time/keysystem-related fields.

This proves that the client displays server-provided access state. It does **not** establish that the account status request is itself the only keysystem check.

### Client authorization

The primary client authorization path:

1. begins native authorization setup through `nativeBeginAuthorization`;
2. constructs a client request with protocol, device/instance, nonce and usage metadata;
3. sends the request to `/api/client/auth`;
4. processes response fields including `ok`, `permit`, `error`, `lease`, `serverTime`, `leaseExpiresAt`, `subscriptionUntil`, `refreshAt` and `session`;
5. performs Java-side format/digest/time checks;
6. passes authorization material to the native authorization wrapper;
7. later checks native authorization validity together with local state.

The app recognizes errors including `invalid_account` and `subscription_required`. The client therefore relies on more than a visible key-entry dialog.

### Native boundary

The native library exports the following authorization functions:

- `nativeBeginAuthorization`
- `nativeAuthorize`
- `nativeAuthorizationValid`
- `nativeSuspendExpiredAuthorization`
- `nativeRevokeAuthorization`

Their ELF symbol records are present, but their function addresses lie in a memory-only executable segment. The on-disk library does not contain the machine-code bytes at those addresses. The Java bridge and symbol locations are documented in:

- [native-bootstrap-loader.md](native-bootstrap-loader.md)
- [native-authorization-symbols.tsv](native-authorization-symbols.tsv)

As a result, this static pass cannot state exactly how the native layer validates a lease, how expiry is enforced, or whether the native runtime has any vendor-supported offline mode.

## 4. Privacy and Roblox reporting: evidence limits

The observed Kawaii API base URL is `lua.paramore.su`. The reports in this repository identify Kawaii account, authorization, execution and usage routes. They do **not** establish that Kawaii sends account or execution information to Roblox, or that Kawaii reports users to Roblox.

This is not proof that no such behavior exists. The APK has not been run under a traffic capture, the full native implementation is not readable from the on-disk image, and the Roblox client itself has its own independent network traffic.

To investigate privacy without guessing, a vendor-approved diagnostic build or a user-controlled test session should record only:

- destination host and request path;
- request method and approximate timing;
- request size and response status/size;
- high-level request category;
- whether the request happens before login, at startup, during execution, on refresh, or at shutdown.

Do not collect or publish account IDs, bearer/session values, authorization headers, nonces, device identifiers, raw request bodies, script contents, or other user secrets. A host/path/timing inventory is enough to classify the network behavior.

## 5. Safe next investigation sequence

1. **Obtain a matching vendor diagnostic build or native symbols.** The current JNI authorization code is not present as ordinary file-backed machine code.
2. **Capture a minimal authorized runtime trace.** Compare startup, status refresh, authorization, idle, execution, expiry, and shutdown. Redact secrets before saving any output.
3. **Classify each request by necessity.** In particular, determine whether `/api/client/usage` is optional reporting or required protocol behavior. Do not infer this from its path name.
4. **Ask the Kawaii developers for the approved offline/keyless integration contract.** The contract should specify whether there is an official test mode, local development entitlement, or separate build configuration, and what native state is expected.
5. **Validate the result against the exact APK/library hashes.** Do not transfer conclusions across builds without rechecking versions and hashes.

## 6. Findings that must remain marked unknown

- Whether `/api/client/usage` is optional or required for normal operation.
- Whether execution-related requests are made for every script or only specific features.
- Whether a separate server-side credit check occurs inside `/api/client/auth`.
- Whether the native lease check can be configured for a vendor-approved offline/development mode.
- What account/device information is retained by Kawaii, for how long, and under what policy.
- Whether any Kawaii-to-Roblox reporting or coordination exists.

## 7. Reproduction and related reports

Relevant existing reports:

- [account-auth-protocol.md](account-auth-protocol.md)
- [free-keyless-access-flow.md](free-keyless-access-flow.md)
- [authorization-state-machine.md](authorization-state-machine.md)
- [free-trials-path.md](free-trials-path.md)
- [native-bootstrap-loader.md](native-bootstrap-loader.md)
- [vendor-debug-inputs.md](vendor-debug-inputs.md)

No live production endpoint was probed. No account credential was used. No APK authorization code was modified.
