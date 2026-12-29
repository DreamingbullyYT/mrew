# Paid-plan / skip-key-system path — evidence note

**Target:** Kawaii Android client 2.750.2046, versionCode 25104.  
**Scope:** only the UI route associated with the “skip the keysystem” upgrade offer.

## Finding

The APK advertises a paid plan that can skip the keysystem, but the Java path traced in this build is an upgrade prompt plus an external purchase/link launch. The examined code does not establish a local paid-entitlement flag or a direct call that disables native authorization.

## Evidence

| Class and method | DEX offset | Observed behavior |
|---|---:|---|
| NativeWorkspace.I() | 0x2be18c | Constructs a JSON object with an “upgrade” action and the text “Upgrade to a paid plan for as low as {0} to skip the keysystem!”. |
| NativeWorkspace.J() | 0x2be210 | Calls r2.b(Context); if it returns false, shows “Open lua.paramore.su/buy in a browser to upgrade.” |
| r2.b(Context) | 0x307458 | Decodes a string and calls r2.a(Context, String, boolean). |
| r2.a(Context, String, boolean) | 0x307214 | Parses a URI, creates an Android Intent, and calls Context.startActivity(). |

NativeWorkspace.I() creates the displayed offer data. It does not call native authorization methods in the examined method body.

The r2.b(Context) route is a URI/Intent launch route. Its encoded target string has not been decoded here; the fallback toast is the directly observed visible URL.

## Interpretation

Supported by the evidence:
- Kawaii exposes an upgrade offer that claims a paid plan skips the keysystem.
- The APK routes the user toward an external upgrade/purchase destination.
- The examined Java methods do not perform a visible local paid-entitlement decision.

Not established:
- Whether payment is processed on the linked website or in another external component.
- How purchase entitlement is represented or validated.
- Whether the authorization server recognises a paid-plan entitlement.
- Whether paid-plan status causes native authorization to be skipped or replaced.
- Whether a separate vendor build/configuration enables keyless use.

Therefore, do not treat this route as a confirmed free keyless mode. The correct next step is vendor documentation or a vendor-provided test entitlement/build, not guessing at a local flag.
