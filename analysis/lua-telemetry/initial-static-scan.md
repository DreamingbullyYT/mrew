# Initial static scan — RScripts telemetry payload

Date: 2027-01-01  
Target: `samples/lua/rscripts-telemetry/deduplicated.lua`  
Execution: **not executed**

## 1. File integrity and duplication

The supplied `script.txt` is exactly **276,046 bytes**. Splitting it into two equal halves gives two byte-for-byte identical 138,023-byte copies.

- SHA-256 of the full supplied file: `62cb20ad5494b485772208c0910c85ce2e595d36ae2cba3edfed890aafe45230`
- SHA-256 of each 138,023-byte half: `ddc2ce54eba2c3cdd33ed999a54540069074cbaffdf0f90736743650825813a4`
- The committed `deduplicated.lua` preserves one complete copy; the original is retained unchanged in `original-script.txt`.

This was not a partial removal of code inside the payload: the original file itself was duplicated end-to-end.

## 2. Obfuscation and structure

The source identifies itself as **Luraph Obfuscator v14.8**.

The deduplicated file has six text lines. Its main obfuscated body is one 137,833-character line and contains:

- One long-bracket data block, `[=[...]=]`, beginning with `LPH`; content length: 83,679 characters.
- 1,500 ordinary quoted string literals (simple lexical count).
- 166 `function` tokens, 46 `while`, 30 `repeat`, and 49 `for` tokens.
- 90 occurrences of Luau's `continue`, 822 uppercase hexadecimal prefixes (`0X`), and compound-assignment operators.

This is not ordinary minified Lua. The visible syntax includes Luau-specific constructs and a large encoded data section, so simple renaming/formatting will not recover the original program.

## 3. Plain-text API scan

The main body contains `getfenv`, `setfenv`, and `pcall`. A plain-text scan did **not** find these identifiers:

- `HttpGet`, `HttpPost`, `RequestAsync`, `GetAsync`, `PostAsync`
- `HttpService`, `WebSocket`, `request`, `loadstring`
- `game`, `workspace`, `task`, `FireServer`, `InvokeServer`

This is only a surface scan. The large `LPH` block and indirect/environment-based lookups can conceal names until runtime. Therefore, this result does **not** establish that the payload makes no network requests or collects no data.

The visible final wrapper calls `init`, if it is a function, with the identifier `6ada759f5c9f16701497a751`.

## 4. Relationship to the AutoFarm script

This file is the RScripts telemetry payload loaded by the first URL in the original loader. It is **not** the separate `SuperBombSurvivalAutoFarm.lua` file loaded by the second URL.

We must analyze these independently. Nothing in this scan proves that the telemetry payload causes the bomb-related lag.

## 5. Local toolchain check

No `lua`, `luau`, `luajit`, or `luac` executable is available in the current analysis container. The system has the Lua 5.4 shared library, but its stock Lua parser rejects this Luau-style source. No payload execution was attempted.

A Luraph v14.8-capable tool needs a compatible Luau runtime and an emulated Roblox environment. Public tools advertise v14.8 support, but independent reports show that v14.8 recovery can still fail on some samples; results must be treated as partial until validated.

## 6. Next steps

1. Obtain a compatible Luau runtime and inspect the v14.8 devirtualizer's execution boundary before running it.
2. Recover the encoded `LPH` block and decoded strings.
3. Identify network calls, telemetry fields, remote endpoints, and any periodic/event-driven work.
4. Only after that, determine whether the telemetry code could plausibly contribute to lag.

Important findings must include source offsets or recovered excerpts. Distinguish observed behavior from inference.
