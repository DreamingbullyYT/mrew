# RScripts telemetry payload — investigation

Status: static analysis in progress. This sample has **not** been executed.

## Provenance

The sample was supplied in this conversation as the script downloaded from the RScripts telemetry loader. Its header identifies **Luraph Obfuscator v14.8**.

## Files

- `original-script.txt` — original supplied text, preserved with both repeated obfuscated blocks.
- `deduplicated.lua` — one copy of the repeated obfuscated block, prepared for easier analysis.

## Initial observations

- The original file is 276,046 bytes and consists of two byte-for-byte identical copies of the same 138,023-byte file.
- The deduplicated copy is 138,023 bytes and preserves one complete copy.
- The visible wrapper invokes an `init` function, when present, with the identifier `6ada759f5c9f16701497a751`.
- Initial static string inspection did not expose a reliable plaintext network endpoint inside the obfuscated payload. This is not proof that it makes no network requests.

See [initial-static-scan.md](initial-static-scan.md) for the first structural inventory and toolchain check.

## Investigation goals

1. Recover strings and control flow without running the unknown payload in Roblox.
2. Identify telemetry collection, outbound requests, identifiers, and any remote code loading.
3. Separate telemetry behavior from the separate AutoFarm script.
4. Only then assess whether the telemetry code contributes to lag or other unwanted behavior.

## Safety / handling

Treat the payload as untrusted. Do not execute it just to inspect it. Keep findings evidence-based: distinguish recovered behavior from hypotheses, and retain offsets or excerpts for important findings.

## Tooling review

- [Offline devirtualizer environment review](devirtualizer-environment.md)

## AutoFarm lag finding

- [AutoFarm root-cause analysis](autofarm-lag-root-cause.md)
- [Decoded AutoFarm source](../../samples/lua/autofarm/SuperBombSurvivalAutoFarm.decoded.lua)
- [Decoded string table](../../samples/lua/autofarm/autofarm-strings.tsv)
- [AutoFarm decode report](../../samples/lua/autofarm/decode-report.json)

## Current extraction progress

- [Initial static scan](initial-static-scan.md)
- [Decoded LPH buffer and string inventory findings](decoded-payload.md)
- Reproducible decoder: `tools/decode_luraph_v14_8_payload.py`

The embedded `LPH%` block has been decoded into a 67,036-byte buffer. This is one layer removed; the original Lua behavior has not yet been recovered. The dedicated v14.8 trace/devirtualization stage is the next step.
