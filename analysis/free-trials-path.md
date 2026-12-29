# Kawaii Free trials panel — static DEX investigation

**Status:** the app's Free trials/free-hours model and UI interactions are traced to the account-subscription refresh path. This is part of Kawaii's supported free/keyless access model, but requires the documented account ID sign-in; it is not anonymous/no-account access.  
**Target:** Kawaii Android client 2.750.2046, versionCode 25104.  
**Source:** classes4.dex from the supplied APK. Static analysis only.

## 1. What the panel displays

The License & free time page (class t2) constructs a Free trials section with rows:

- Personal trial
- Global trial left
- This month
- Personal this month
- Personal total
- Global total

It also displays the exact explanatory text:

> Savings are already included. Personal trials save time only while you use Kawaii.

This is important: the personal-trial feature is described by the app itself as time-saving, not as a replacement account credential or independent executor unlock.

The trial/status model t2$b0 calculates UI messages including:

- “Renew now to reset your time to {0} hours.”
- “Complete it for {0} free hours.”
- “You can renew in {0}, when 1 hour is left.”
- “You can renew when 1 hour is left.”

These are time/reward status messages. Their presence does not establish a no-credential entitlement.

## 2. Server-provided model

The account/status model is u2. Its JSON constructor parses a top-level account status response including:

- schemaVersion
- licenseOverview
- freeTrial

The nested model includes fields for:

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

The personal-trial status values accepted by the parser include:

- available
- active
- used_today
- monthly_limit
- global_trial
- unavailable
- ineligible

The parser validates required objects/fields and throws on invalid or inconsistent allowance, trial window, paid clock, license, or account structures.

The trial state therefore comes from the same parsed server account/subscription model used by the rest of the license page. It is not a local toggle stored in a preference. Kawaii's official release notes call its limited free-hours mode “free keyless usage”; see analysis/official-access-model.md. The account ID is still required to obtain this server-provided state.

### Credential prerequisite confirmed

The prerequisite is explicit in the Java call flow:

1. q2.q(Context) reads the encrypted credential entry from SharedPreferences.
2. If that entry is empty, q2.q(Context) returns null before attempting AES-GCM decryption.
3. q2.a(Context), the subscription-status request used by v2, calls q2.q(Context) first.
4. If the returned credential is null, q2.a(Context) constructs and throws an IOException before opening the HTTP connection.
5. Only when a credential exists does the method build the subscription URL and start the request.

Therefore a fresh install with no saved account credential does not reach the server-backed trial model through this path. This rules out the Free trials panel as a pre-login keyless route in this APK build.

## 3. Refresh path and button behavior

The state manager v2 loads and refreshes u2:

- v2.a(Context) begins/ensures a refresh and builds the displayed status text.
- v2.a(Context,int,long) calls q2.a(Context), parses the returned JSON with u2.a(JSONObject,long), and updates the in-memory state.
- q2.a(Context) is the separately traced /api/account/subscription request.
- v2.a(Context,boolean) schedules a refresh on an executor and posts the result back to the UI handler.

The t2 page has two visible controls:

- Refresh: its click listener routes to r2.e(Context), which schedules/requests a subscription status refresh.
- Open keysystem: its click listener routes to r2.c(Context), which attempts to open the keysystem destination and displays the resulting status message.

No separate local “activate personal trial to skip account credential” action was identified in these button handlers. More importantly, the subscription request itself is guarded by the stored account credential, so the trial data cannot be fetched on the no-credential path.

## 4. What this means for the keyless goal

Confirmed:

1. Free-trial counters and status are part of the server-provided account/subscription model.
2. Personal and global trial times are reported separately.
3. Personal trials are described by the UI as saving time only while Kawaii is in use.
4. The page can refresh account status or open the keysystem; its visible controls do not establish an independent no-account login.
5. The parser includes reward and creditedSeconds fields, so the server model can represent trial/reward allowance, but the inspected page does not itself implement a separate credential-free activation path.

Not confirmed:

- Whether a trial/reward can be granted to a newly created account with no paid subscription.
- Whether a trial can be earned without first entering a Kawaii account credential.
- Whether global trial access suppresses native authorization or merely provides time within an already-authorized account.
- Whether a test/developer entitlement can remove the account credential requirement.

The free-trial panel is the client-visible representation of Kawaii's supported free-hours/keyless mode, but it is limited and server-controlled. The normal account ID sign-in flow remains in place. The exact free-hour quota for 2.1.2 is not established by the older release note.

## 5. Next step

The next decisive test is a vendor-provided test account or test entitlement that has the global/personal trial states populated, plus confirmation whether the credential is required before those states can be granted. A vendor-supported no-account test lease/build would directly address the project goal.

No checks have been altered and no credential or lease material has been generated or modified.


## 6. Reproduction

Run the focused schema and UI-label inspector:

    python tools/inspect_kawaii_trials.py /path/to/original-kawaii.zip

The tool uses only the Python standard library. It decodes only the trial/account schema names and trial UI strings. It does not report account credentials, device values, signatures/seals, or run the APK.


## 7. Exact separation between free time and paid/keysystem time

The 2.1.2 DEX parser defines a top-level account response with separate licenseOverview and freeTrial objects.

- licenseOverview includes serverTime, paidRemainingSeconds, paidPauseReason, paidSource, keysystem, hours and renewalSeconds.
- freeTrial contains global/personal allowance counters and the personal trial status/window values.
- The trial UI state has separate fields showKeysystem, keysystemNote, keysystemStatus, keysystemProblem and keysystemUrl.
- The decoded keysystemUrl is https://lua.paramore.su/account/keysystem.

This supports the product distinction: the free/keyless allowance is represented separately from paid/keysystem time. The visible page offers refresh and the keysystem route; it does not offer a local entitlement override.

The inspector reproduces these field names with:

    python tools/inspect_kawaii_trials.py /path/to/original-kawaii.zip
