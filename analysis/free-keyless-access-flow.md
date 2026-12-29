# Free/keyless access path — Kawaii 2.1.2 static mapping

**Target:** Kawaii/V2.1.2, Roblox 2.750.2046, Android package com.roblox.client, versionCode 25104.  
**Scope:** the intended free/keyless-hours access path, distinct from the account ID and purchased keysystem key.  
**Evidence:** static DEX mapping plus Kawaii's official release history. No runtime test or APK modification has been performed.

## 1. Main conclusion

The target APK contains a complete client-side model for two separate server-provided access concepts:

- freeTrial: the free/global/personal allowance model associated with Kawaii's documented keyless-hours mode.
- licenseOverview: paid-time/keysystem state, including paid remaining time and keysystem duration/renewal information.

The Kawaii account ID is still required for the account sign-in and status refresh. That ID is not a paid keysystem key.

The client does not contain a simple local flag that turns all usage into unlimited free time. The account-status response and authorization lease are server-controlled, and the final authorization state is also checked in native code.

## 2. Server account-status path

The flow recovered from the DEX is:

1. v2.a(Context, int, long) at 0x316020 requests account status through q2.a(Context).
2. q2.a(Context) at 0x301680 reads the saved account ID using q2.q(Context).
3. If there is no saved account ID, the method returns an error before creating the HTTP request.
4. With an account ID present, the client requests /api/account/subscription.
5. The JSON is parsed into the u2 account-status model and stored in the v2 state manager.
6. The UI is then refreshed from this parsed server model.

The saved kawaii_... value is therefore the account identity needed to retrieve access information. It is not the purchase key redeemed for time.

## 3. Separate free and paid/keysystem models

### freeTrial

The top-level account response contains a freeTrial object. The decoded fields include:

- globalTrialEndsAt
- globalTrialRemainingSeconds
- personalSavedThisMonthSeconds
- personalSavedTotalSeconds
- globalSavedSeconds
- globalTrackingSince
- totalSavedSeconds
- status
- monthlyLimit
- usesRemaining
- windowSeconds
- monthResetsAt
- nextAvailableAt
- endsAt
- startedAt
- remainingSeconds
- active
- available
- creditedSeconds
- reward

The parser's personal-trial status values include:

- available
- active
- used_today
- monthly_limit
- global_trial
- unavailable
- ineligible

These are server-provided allowance/eligibility fields; they are not local preferences.

### licenseOverview

The same account response has a separate licenseOverview object. Its decoded field names include:

- serverTime
- paidRemainingSeconds
- paidPauseReason
- reward
- paidSource
- keysystem
- hours
- renewalSeconds

The model also recognises an enum-like marker containing global_trial and subscription_pause.

This split is the key terminology clue: Kawaii models free-trial hours separately from paid/keysystem time.

## 4. Trial UI state and keysystem transition UI

The t2$b0 trial UI model builds a state object with these decoded keys:

- title
- source
- subtitle
- remaining
- showKeysystem
- keysystemNote
- keysystemStatus
- keysystemProblem
- refreshLabel
- refreshEnabled
- showDetails
- loading
- error
- keysystemUrl
- keysystemHours

The decoded keysystemUrl is:

https://lua.paramore.su/account/keysystem

The License & free time page has separate controls:

- Refresh: requests a new account-status refresh.
- Open keysystem: opens the keysystem route.

The UI model includes explicit keysystem visibility/status fields, but a full formal proof of every display predicate has not yet been made. The important finding is that the screen is rendering a server state model; it does not mint a free entitlement locally.

## 5. Execution authorization after status refresh

The separate client execution/auth path uses:

- KawaiiLuaRuntimeBridge.nativeBeginAuthorization(context, accountId) to begin the native challenge/setup step.
- /api/client/auth for the client authorization POST.
- Request metadata including protocol, hwid, nonce, instanceId, and usage.
- A JSON response with ok, permit, error, lease, serverTime, leaseExpiresAt, subscriptionUntil, refreshAt, and session.
- Response format/digest/time checks before the Java coordinator calls the native authorize wrapper.
- nativeAuthorizationValid() plus local account state in the final Java state check.

The Java DEX recognises subscription_required and invalid_account errors. The service—not a client preference—decides whether the signed-in account currently has a usable free/keyless or paid/keysystem entitlement.

The native lease implementation is still not statically readable because the JNI code addresses are in memory-only executable ELF space.

## 6. What we can and cannot conclude

Confirmed:
- The APK contains a first-class freeTrial schema and a separate paid/keysystem schema.
- The official Kawaii changelog documents free/keyless usage and later free-hour accounting changes.
- The app requires account ID sign-in to retrieve the server-provided status.
- The trial UI has a separate keysystem visibility/status model and an external keysystem URL.
- Runtime execution still depends on a server-issued lease and native authorization state.

Not confirmed:
- The exact 2.1.2 global free-hour quota and reset schedule.
- The exact backend priority order between global free time, personal trial rewards, keysystem time and paid time.
- The exact server logic that decides when to set showKeysystem.
- Whether the vendor has a dedicated testing account/entitlement or no-purchase-key build for this exact target.

## 7. Correct implementation direction

For the supported keyless mode, preserve account ID sign-in and validate the freeTrial -> lease -> native authorization path. Do not remove the account ID or invent a lease.

If Kawaii's intended “keyless” target is unlimited use without the server's free-hour limits, that is a different entitlement policy. It requires an explicit vendor-provided test entitlement or a vendor-supported development build; it is not represented by a local DEX boolean in this APK.

No authorization checks were modified.
