# Free/keyless-mode validation plan — Kawaii 2.1.2

**Goal:** validate Kawaii's intended free/keyless time path without redeeming a paid keysystem key. This plan does not require patching the APK.

## Preconditions

- Use the exact Kawaii 2.1.2 APK / Roblox 2.750.2046 build.
- Have a Kawaii account ID from the official account page.
- Do not enter or share account IDs, purchase keys, bearer tokens, session values, device IDs or screenshots containing them in public logs.
- Do not redeem a paid key just to perform the free-mode test.

## UI test

1. Sign in with the Kawaii account ID as required by the official Kawaii documentation.
2. Open **License & free time**.
3. Tap **Refresh**.
4. Record only the non-sensitive visible values:
   - whether Global trial left is shown;
   - whether Personal trial is shown as available/active/unavailable;
   - whether the paid time / keysystem section is shown;
   - whether a keysystem message appears.
5. Return to the game and start Kawaii while no purchased keysystem key is redeemed.
6. Observe whether Kawaii receives free/keyless time and whether the authorization lease becomes valid.
7. When the free allowance is unavailable/exhausted, record the exact visible message and whether the app offers **Open keysystem**.

## Expected interpretation

- If free/keyless time is available, the app should use the vendor-provided free entitlement without a purchased keysystem key.
- The account ID is still required; it is not the paid key.
- If the account is signed in but free hours are unavailable, the service may show the keysystem route. This is not a client-side defect by itself.
- Historical release 1.9.4 documented 8 hours on 2 days/month, but that quota must not be assumed for 2.1.2. The current quota is not published in the changelog reviewed for this report.

## What to report back

Share only:
- “Global trial left: visible / zero / unavailable”;
- “Personal trial: available / active / used today / unavailable”;
- whether a keysystem prompt appeared before execution;
- the exact non-sensitive error text, if any;
- whether the game remained usable.

Do not share account IDs, purchase keys, session/auth headers, device IDs, or raw HTTP bodies.

## Static evidence links

- analysis/official-access-model.md
- analysis/free-trials-path.md
- analysis/account-auth-protocol.md
- analysis/authorization-state-machine.md

No APK changes are part of this test plan.
