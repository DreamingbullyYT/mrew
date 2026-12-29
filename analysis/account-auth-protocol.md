# Kawaii account credential and authorization protocol

**Status:** Java/DEX account protocol mapped at the field/endpoint level; native lease validation logic and the production server implementation remain unavailable.  
**Date:** 2026-12-29  
**Target:** Kawaii Android client 2.750.2046, versionCode 25104.  
**APK SHA-256:** 1169ba4901df00a56bd32f6efd016fa5a8d301393596569da756f05cd4e73ad1.

This report records static observations only. It intentionally omits obfuscated protocol constants, signatures, seals, credential values, and any device-specific data.

## 1. Important terminology correction

The app-wide prompt is not asking for an arbitrary public key URL or a generic short “key”. The Java code expects an account credential with this format:

    kawaii_[a-f0-9]{64}

The credential is checked locally for shape, then stored encrypted and used in the account authorization flow. The UI strings refer to an account ID/sign-in. The server then decides whether the account is valid and whether the required subscription/permission exists.

For this APK, “keyless” therefore needs a precise definition from the Kawaii team: does it mean no user-entered account credential, a test/dev account that receives a lease automatically, a different entitlement, or a supported build mode? The binary alone does not establish a legitimate no-credential mode.

## 2. Account credential validation and storage

The coordinator class is su.paramore.kawaiilua.ui.q2.

| Method | DEX code-item offset | Observation |
|---|---:|---|
| a(String) | 0x301440 | Normalizes/validates input against kawaii_[a-f0-9]{64}. |
| a(Context,String) | 0x301a4c | Accepts the validated account credential and begins account authorization/state handling. |
| b(Context,String,String) | 0x303158 | Stores the credential through AES/GCM/NoPadding and Android Keystore. |

Observed storage metadata:

- SharedPreferences file: kawaii.key.session
- Encrypted credential entry: credential.v1
- Separate saved account identifier entry: identifier
- Android Keystore alias: kawaii.account.credential.v1
- Cipher transformation: AES/GCM/NoPadding
- The cipher uses AAD derived from the app's account-credential context.
- Account/device identity is derived from Android Settings.Secure ANDROID_ID and SHA-256. The raw Android ID is not included in this report.

The stored value is not a plaintext credential preference. The app combines encrypted local persistence with server-side validation.

The credential-read method q2.q(Context) returns null when the encrypted preference entry is absent/empty. The subscription-status method q2.a(Context) checks that return value and throws an IOException before opening the network connection when no credential is available. The trial/status response is therefore behind the saved account credential in this build.

## 3. Distinct HTTP jobs

Three endpoint groups are visible in the DEX. They should not be conflated.

| Purpose | HTTP path | Method / evidence |
|---|---|---|
| Account subscription/status refresh | /api/account/subscription | GET-style request; q2.a(Context) at 0x301680 |
| Primary client authorization / lease | /api/client/auth | POST; q2.b(Context,String) at 0x302d00 when the mode selector is false |
| Farmer authorization / lease | /api/farmer/auth | POST; same request builder when the mode selector is true |
| Client usage reporting | /api/client/usage | POST; separate usage payload in q2 |
| Client execution lease/action | /api/client/execution | Paired protocol path exposed by f2 |
| Farmer execution lease/action | /api/farmer/execution | Paired protocol path exposed by f2 |

The base URL assembled by the coordinator is https://lua.paramore.su. The URL and request construction apply validation before use.

The subscription lookup is a separate status refresh and not the same request as the primary authorization POST. The usage endpoint is telemetry/usage reporting and is not the account-auth endpoint.

## 4. Primary authorization request

The primary POST builds a request using a protocol helper in su.paramore.kawaiilua.ui.f2.

The decoded JSON field names include:

- protocol
- hwid
- nonce
- instanceId
- usage

A lower-level request/challenge object also uses nonce, digest, and instanceId.

Observed header names across the related authorization request builders include:

- Authorization (Bearer scheme)
- X-Kawaii-Session
- X-Kawaii-Auth-Key
- X-Kawaii-Seal
- Content-Type
- Accept
- User-Agent
- X-Kawaii-License-Overview

The app uses JSON request/response bodies. The Authorization, session, auth-key, and seal header values are dynamic or obfuscated protocol material and are intentionally not reproduced here. Static constants that resemble signatures/seals are not included in this repository.

The mode selector chooses between the client and Farmer endpoint family. The POST path obtains its boolean from KawaiiLuaRuntimeBridge.j(), which returns the bridge's static flag N. The f2 helpers map false to the client endpoint and true to the Farmer endpoint. The same flag is also set during the Kawaii unload path, so its full semantic meaning is not established by this static pass; do not infer that toggling it grants access or creates a keyless mode.

## 5. Server response and native lease acceptance

The response-processing method is q2.a(Context,String,String,String,JSONObject,long), at DEX code-item offset 0x301b5c.

Decoded response field names include:

- ok
- permit
- error
- lease
- serverTime
- leaseExpiresAt
- subscriptionUntil
- refreshAt
- session

The Java side also identifies a SHA-256 digest and a 64-hex digest format. It parses and decodes the response lease material, performs format/digest/time-related checks, and then calls the KawaiiLuaRuntimeBridge native-authorize wrapper.

The main coordinator recognises status/error identifiers including:

- invalid_account
- subscription_required

The separate Farmer variant has additional identifiers:

- farmer_subscription_required
- farmer_account_required
- hwid_mismatch
- session_revoked
- client_update_required

The existence of a JSON field or error string does not prove that every response path uses every field. The exact server-side schema and cryptographic verification algorithm are not fully established from this DEX-only pass.

## 6. Separate Farmer protocol is not a keyless switch

Class f2 exposes a client and a Farmer endpoint family and different lease protocol identifiers:

- Client auth path: /api/client/auth
- Farmer auth path: /api/farmer/auth
- Client execution path: /api/client/execution
- Farmer execution path: /api/farmer/execution

The Farmer branch has explicit paid Farmer subscription/account error identifiers. Another coordinator method displays a “Farmer build required” message and a paid Farmer license status message.

This is strong evidence that the Farmer path is a separate account/product entitlement, not an already-present generic keyless mode. Do not select or force it as a way to remove the ordinary account credential requirement.

The client-vs-Farmer boolean is passed from the bridge flag N. That flag is also set by the unload lifecycle method. Until the vendor documents the flag semantics, the report records only the observed branch mapping and leaves its product-level meaning unresolved.

## 7. What this tells us about the keyless goal

Confirmed:

1. The entry field accepts a strict Kawaii account-credential format.
2. The credential is encrypted locally and bound to Android Keystore material.
3. The app has an account subscription/status endpoint.
4. The primary authorization path requests a server-issued lease using device/instance/nonce-related data.
5. The Java response handler checks the response and then passes lease-related material to native authorization.
6. Execution checks native authorization state as well as local account state.

Not confirmed:

- A supported local no-account/no-credential mode.
- A free entitlement that suppresses server-side checks.
- A local switch to bypass account/subscription authorization.
- The full lease cryptographic verification algorithm inside native code.
- The server's exact acceptance rules for test/developer accounts.

Therefore, the cleanest authorized route is a vendor test entitlement, a vendor-supplied keyless/dev build, or the documented development mode that issues a valid test lease. The static APK does not contain evidence of a simple configuration flag that removes the account requirement.

## 8. Next investigation steps

1. Ask Kawaii for a test credential/account or developer entitlement for the exact build hash recorded in the repository.
2. Ask whether the intended “keyless” behavior means no account credential at all or automatic test-lease issuance for approved builds.
3. Request an unstripped library/debug symbols or vendor trace for nativeBootstrap and nativeAuthorize.
4. Compare the documented test response/lease schema with the DEX's expected fields.
5. Only after the vendor confirms the intended integration point, make the smallest change in a separate test copy and validate that the execution callback and native authorization state agree.

No credential, signature, seal, account ID, device ID, or obfuscated cryptographic constant is stored in this report. No authorization checks have been modified.
