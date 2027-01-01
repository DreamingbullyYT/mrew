# Decoded LPH payload — first extraction

Date: 2027-01-01  
Target: `samples/lua/rscripts-telemetry/deduplicated.lua`  
Execution: **not executed**

## 1. Decoder recovered from the source

The protected source includes its own decoder at approximately source character offset 50,000. It:

1. Takes the long-bracket block beginning with `LPH%`.
2. Removes the four-character `LPH%` marker.
3. Replaces every lowercase `z` with five `!` characters.
4. Splits the resulting text into groups of five characters.
5. Converts each character to a base-85 digit using `ord(character) - 33`.
6. Combines each group into a 32-bit unsigned integer and writes it through an indexed buffer writer.

The source also maps index `0x1A` (decimal 26) to `buffer.writeu32` (around source character offset 40,027). Roblox documents integer buffer read/write operations as little-endian, so the extracted words are serialized little-endian. See the [buffer API documentation](https://create.roblox.com/docs/reference/engine/libraries/buffer).

## 2. Extraction result

- Source payload marker: `LPH%`
- Lowercase `z` substitutions: 30
- Base-85 groups: 16,759
- Decoded buffer length: **67,036 bytes**
- Decoded buffer SHA-256: `776f69e8ab799d380ad93ab37d1f84dca9205437e929814edff8ae5707b44ca3`

The extraction is reproducible with `tools/decode_luraph_v14_8_payload.py`. Example:

```bash
python3 tools/decode_luraph_v14_8_payload.py samples/lua/rscripts-telemetry/deduplicated.lua \
  -o lph-payload.bin --strings-output lph-strings.tsv
```

This stage only decodes the embedded byte buffer. It does **not** devirtualize or reconstruct the Lua program.

## 3. Printable string candidates

A best-effort scan for records shaped like `0x11 | one-byte length | printable ASCII` found **168 candidate entries**. Examples include:

- Roblox/API names: `HttpService`, `RequestAsync`, `GetAsync`, `PostAsync`, `GetService`, `RunService`, `StarterPlayer`, `Workspace`, `Instance`.
- Runtime/environment names: `loadstring`, `getfenv`, `setfenv`, `identifyexecutor`, `debug`, `coroutine`, `buffer`, `bit32`.
- Other Roblox members: `AncestryChanged`, `DescendantAdded`, `WaitForChild`, `GetChildren`, `Path2D`, `SetControlPoints`.

These names exist in the decoded data. Their presence does **not** prove that the payload invokes every corresponding API; some may be VM/runtime support strings or constants used for environment checks.

A search of the decoded buffer did not identify a readable HTTP URL or hostname. That is not proof that no endpoint is assembled dynamically or stored in a further encoded form.


## 3a. Whole-buffer printable-byte sweep

A second scan, independent of the tagged-string heuristic, searched the entire 67,036-byte decoded buffer for printable ASCII runs of at least four bytes. It found 362 runs (4,642 printable bytes in total). The only run matching the endpoint-related search terms was `HttpService`; no literal URL scheme, `www.`, `.com`, `.net`, `webhook`, `telemetry`, `rscripts`, or `api.` string was found.

This narrows the plain-text search result, but it does not rule out bytewise-encrypted values, split strings, compressed data, dynamically assembled endpoints, or data decoded by later VM stages.

## 4. What this tells us — and what it does not

The `LPH%` block is not merely decorative text: it is a base-85 representation of a binary buffer consumed by the obfuscated VM. We have removed one encoding layer and recovered a useful string inventory.

We have **not** recovered the original telemetry source, identified a destination server, or established which of the listed APIs are actually called. Do not equate string presence with execution.

## 5. Next analysis

1. Map the binary container structure and identify its constant/string tables versus VM instructions.
2. Run a compatible v14.8 devirtualizer only in offline/fake-environment mode, after reviewing its exposed globals and execution boundary.
3. Compare its recovered trace with the static string inventory.
4. Inspect the separate AutoFarm script independently before attributing bomb-related lag to either component.
