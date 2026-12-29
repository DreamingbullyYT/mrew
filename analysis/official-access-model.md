# Kawaii access model — official documentation cross-check

**Checked:** 2026-12-29  
**Target APK:** Kawaii Android build identified by the embedded User-Agent string Kawaii/V2.1.2, Roblox client 2.750.2046 / versionCode 25104.  
**Purpose:** distinguish the Kawaii account ID from the separate paid keysystem/purchase key, and identify the intended free/keyless access model.

## 1. Critical terminology correction

The supplied APK contains two different concepts which must not be conflated:

1. **Kawaii account ID** — the account credential used to sign into the launcher and Kawaii. In the APK, the accepted value has the format kawaii_ followed by 64 lowercase hexadecimal characters. It is stored as the encrypted credential.v1 value in the kawaii.key.session preferences file.
2. **Keysystem / purchase key** — the separate timed access entitlement that can be redeemed/extended on the account. The official website sells regular Kawaii time and separate Farmer time.

The first is account identity/sign-in. The second is a paid or free-time access system. “Keyless usage” in the official Kawaii release notes refers to the free usage mode without a separate paid keysystem key; it does not establish anonymous/no-account usage.

## 2. Official Kawaii release history

The official changelog at https://lua.paramore.su/changelog states:

| Release | Date | Officially documented access behavior |
|---|---|---|
| Kawaii 1.8.5 | 2026-11-27 | The developer said Kawaii was free with no keysystem at that time because a global trial was active. |
| Kawaii 1.9.4 | 2026-12-14 | “Free keyless usage” was adjusted to 8 hours on 2 days per month, from 3 hours on 6 days per month. This is a historical quota for 1.9.4, not a confirmed quota for 2.1.2. |
| Kawaii 2.0.0 | 2026-12-20 | Keysystem sessions were documented as 12 hours and renewable once 1 hour remained. Kawaii offered the keysystem at sign-in and when time ran out, with clearer distinction between free, keysystem and paid time. |
| Kawaii 2.1.0 | 2026-12-25 | The changelog says free hours now count an IPv6 home network as one visitor. |
| Kawaii 2.1.2 | 2026-12-27 | Latest release shown by the official changelog for Roblox 2.750.2046; this matches the Roblox build and embedded Kawaii User-Agent version found in the supplied APK. |

This history confirms that Kawaii has an intended free-hours/keyless mode as well as a separate keysystem and paid-time path. It does not disclose the current 2.1.2 free-hour quota or every eligibility rule.

## 3. Official sign-in documentation

The official first-script guide at:

https://docs.paramore.su/docs/guides/start/first-script

says users must:

- create a Kawaii account and download the account ID file;
- sign into the launcher with that account ID;
- open Kawaii and enter the same account ID when prompted.

The official account page at https://lua.paramore.su/account describes the account ID as the user's way into their access, devices and purchases.

Therefore, the account ID is part of the documented product identity/sign-in flow. It should not be treated as the paid keysystem key.

## 4. Official purchase page

The official purchase page at https://lua.paramore.su/buy lists regular Kawaii time options and a separate Kawaii Farmer product. It says regular keys extend regular accounts, while Farmer keys start or extend Farmer time.

This corroborates that the purchase key is a distinct product entitlement which is attached/redeemed through the account page. It is not the same field as the kawaii_ account ID stored by the app.

## 5. APK evidence cross-check

The supplied APK independently aligns with the official model:

- DEX validation accepts an account-ID-shaped string: kawaii_[a-f0-9]{64}.
- The value is persisted as an encrypted account credential.
- The License & free time screen includes Free trials and displays free/global/personal time counters.
- The account-status response includes licenseOverview and freeTrial models.
- The account-status/trial refresh requires a saved account ID credential; a fresh installation with no account ID does not fetch this server state.
- Kawaii's current access state distinguishes account sign-in from free/trial/paid/keysystem time. The DEX has server lease and native authorization checks; no client-only switch for unlimited free time was found.

## 6. Corrected project objective

For this build, the best evidence-based interpretation of “keyless” is:

**Use Kawaii's intended free/keyless time mode without requiring a separate purchased/third-party keysystem key, while retaining the documented account ID sign-in.**

Do not remove the account ID check or invent a fake lease. The supported free-time state is server-controlled and combined with native authorization. A vendor-provided test account/entitlement or no-purchase-key test build is the correct way to validate it.

If the intended goal instead is anonymous use without a Kawaii account ID, that is a different product change and is not the same as the officially documented keyless mode.

## 7. What remains unknown for Kawaii 2.1.2

- The exact free-hour quota and reset schedule currently used by the 2.1.2 service.
- Whether free hours are granted per account, per network visitor, or by a combined account/network policy. The 2.1.0 IPv6 note shows network identity is involved, but is not a full rule description.
- The exact point at which the UI offers free time versus the paid keysystem.
- Whether Kawaii can provide a vendor-approved test entitlement or debug build for this exact APK.

No production server was probed, no account credentials were used, and no APK authorization checks were changed.


## 8. Exact access-state schema recovered from the 2.1.2 APK

The DEX schema inspector in tools/inspect_kawaii_trials.py reproduces the following top-level account-status shape:

- schemaVersion
- licenseOverview
- freeTrial

The nested licenseOverview model includes separate paid-time / keysystem fields:

- serverTime
- paidRemainingSeconds
- paidPauseReason
- reward
- paidSource
- keysystem
- hours
- renewalSeconds

It also contains an enum-like marker that includes global_trial and subscription_pause.

The separate freeTrial object contains the time/usage fields:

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

The trial UI-state model separately contains:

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

The decoded keysystemUrl is https://lua.paramore.su/account/keysystem.

This is strong static evidence that the APK models free-trial allowance separately from paid/keysystem time. It does not disclose the current server-side quota or prove that each free state is available to every account/network.
