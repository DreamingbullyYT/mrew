# Kawaii account sign-in and access state machine — static model

**Purpose:** show how the Kawaii account ID sign-in, free/keyless or paid-time entitlement response, encrypted local state, and native runtime gate are connected.  
**Target:** Kawaii Android client 2.750.2046 / versionCode 25104.  
**Evidence basis:** static inspection of the supplied APK's DEX files. This is not a runtime trace.

## Main sign-in and authorization path

    User opens Kawaii / execution requested
                    |
                    v
        Kawaii account ID dialog
          class p2 / p2$a0
                    |
                    v
       q2.a(String) input validation
       account ID: kawaii_ + 64 lowercase hex
              /           \
         invalid           valid
            |                |
            v                v
       reject input     q2.a(Context,String)
                            |
                            v
                Encrypt/store credential
                  AES-GCM + Android Keystore
                            |
                            v
                   q2.b(Context,String)
                  primary authorization flow
                            |
                            v
             nativeBeginAuthorization(context, ...)
                            |
                            v
          Build client/Farmer request metadata
            protocol, hwid, nonce, instanceId,
                       usage
                            |
                            v
                  POST auth endpoint
                 client or Farmer variant
                            |
                            v
                  Parse JSON response
          ok / permit / error / lease / serverTime /
          leaseExpiresAt / subscriptionUntil /
                     refreshAt / session
                            |
                            v
            Check digest, format and time data
                            |
                            v
                   nativeAuthorize(...)
                            |
                            v
                 native authorization state
                            |
                            v
           Combined Java state check q2.e(Context)
             nativeAuthorizationValid()
                    AND
              local credential state
                            |
                 +----------+----------+
                 |                     |
              valid                 invalid
                 |                     |
                 v                     v
          execution can pass     sign-in / rejection
          its auth gate          / expiry path

## Separate status and usage requests

- Account subscription/status refresh: q2.a(Context) calls /api/account/subscription. This is separate from the primary auth POST.
- Usage reporting: q2 contains a separate /api/client/usage request with usage-related data. This is not the credential-validation endpoint.
- Lease refresh/expiry tasks are scheduled separately and can trigger state refresh or native expiry handling.

## Account/client and Farmer route distinction

The f2 helper contains client and Farmer endpoint families:

- false selector: /api/client/auth and /api/client/execution
- true selector: /api/farmer/auth and /api/farmer/execution

The selector is supplied through KawaiiLuaRuntimeBridge.j(), which returns static field N. That field is also set during an unload lifecycle path, so this report does not assign a definitive product-level meaning to N. The Farmer branch has explicit paid Farmer subscription/account errors and is not treated as a keyless route.

## Gate conditions established by static code

The access response can represent free/keyless hours, regular keysystem time, and paid time. The combined authorization helper checks both:
1. Native authorization validity through the native bridge.
2. Presence/availability of local account credential state.

The execution callback references the combined/native/local checks. Therefore, the visible dialog alone is not the complete gate.

## What remains unknown

- Exact server-side acceptance policy for normal vs test/developer accounts.
- Full cryptographic semantics of the lease and seal validation.
- Native implementation details behind nativeBeginAuthorization and nativeAuthorize.
- Whether Kawaii has an approved no-credential development build or test entitlement.
- Whether the vendor intends keyless to mean an automatic test lease, a different account mode, or removing user input entirely.

This state machine must not be read as proof that any local preference or UI change can safely replace the server/native authorization contract.


## Terminology note

The saved kawaii_... credential is the account ID used to sign in; it is not the separately purchased keysystem key. Kawaii's official release notes document limited free/keyless hours alongside keysystem and paid time. The free-hours state is server-provided and requires account ID sign-in in this build. See analysis/official-access-model.md.
