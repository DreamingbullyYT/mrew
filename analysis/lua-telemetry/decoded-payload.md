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

## 5. Offline v14.8 trace result

The pinned offline devirtualizer was run again on 2027-01-01 in the fake Roblox environment:

- Workflow: [run 5](https://github.com/DreamingbullyYT/mrew/actions/runs/53145183540)
- Embedded buffer extraction: successful; the 67,036-byte payload hash matched the static extraction above.
- Path2D probe: **10 model answers** were generated.
- Behaviour trace: **45 statements in approximately 0.31 seconds**.
- Lazy constants: **0 calls, 0 decoded**; buffer patches: **0**.
- Partial lift: 36 functions reported, with 11 unlifted blocks.
- CLI exit: **1**, ending with `OSError: [Errno 9] Bad file descriptor` after the trace had finished.

The captured trace shows setup-time compatibility probes: it creates a temporary `ScreenGui` / `Frame` / `Path2D`, queries curve methods, creates temporary folders, tests `DescendantAdded` signals on several objects, and disconnects those test connections. The captured callbacks are empty. It also intercepts a 2,438-byte `loadstring` payload, but this run did not recover its full source.

This trace does not show a bomb-count-dependent or persistent telemetry loop. It is not a full execution trace of the protected payload, so it cannot establish that no such code exists deeper in the VM.

The result is consistent with publicly documented limitations in recovering some Luraph v14.8 samples: a fake Path2D implementation may not reproduce the client-side values used by a later decode stage, leaving the VM payload locked. See the [v14.8 technical notes](https://github.com/iSacredRivals/things/blob/main/LURAPH_V14.md). This is a plausible explanation for the zero decoded constants here, not a proven diagnosis of this exact sample.

## 6. Next analysis

1. Preserve and inspect the devirtualizer's hidden working files, including its prototype and chunk outputs.
2. Determine whether the intercepted 2,438-byte loadstring stage can be analysed statically without running it in Roblox.
3. Keep the network API names in the string inventory as leads only; do not infer actual requests from symbol presence.
4. Keep AutoFarm's bomb-related performance analysis separate from the still-incomplete telemetry devirtualization.

## 7. Preserved intermediate prototype/table data (run 6)

The sixth workflow run completed successfully and, with hidden files included, preserved the devirtualizer's intermediate JSON at `.deduplicated.luraph_v14_8_work/deduplicated.protos.json`.

Static inventory of that file:

- 49 prototype records.
- 946 table records.
- 4,180 string-valued JSON leaves (this count includes repeated environment metadata such as `userdata` and is not a count of unique payload strings).
- Root callee: prototype ID `2`; the devirtualizer's only root candidate is also `2`.
- No override records were emitted.
- Table 500 is a shared runtime/library table referenced by 27 other table entries; it contains Luraph/runtime bootstrap references including `loadstring`, `identifyexecutor`, `getfenv`, `setfenv`, `debug`, and `buffer`, alongside Roblox API/class names.
- Table 115 is referenced by table 113 (prototype 1) and contains names such as `HttpService`, `RequestAsync`, `GetAsync`, `PostAsync`, `identifyexecutor`, `workspace`, `RunService`, `Path2D`, `Instance`, and GUI/math types. Table 115 also points to table 282 (prototype 2) at array slot 84. This places those names in the outer captured table associated with prototype 1; it is not, by itself, a call site or proof of a network request.
- Table 603, referenced by table 452, also contains `identifyexecutor`. The actual root prototype is ID `2`, whose table is `282`; table 282 is a small dispatch/closure table that references tables 284–291 and is not itself a readable source body.

Interpretation: this proves the protected VM/bootstrap has references to these capabilities and Roblox APIs, but does not prove that the payload invokes every one of them, performs a network request, or sends telemetry. The table values include unresolved table/prototype references and encoded numeric arrays; the JSON is intermediate devirtualizer state, not recovered Lua source.

The log confirms why the run is still not a full devirtualization: the first pass walked one function and left 3 unlifted blocks; the later pass reported 36 functions and 11 unlifted blocks, with zero lazy-constant requests and zero buffer patches. It then refused to emit static source because the selected root was still Luraph VM/bootstrap scaffolding. The final CLI failure is an `OSError: [Errno 9] Bad file descriptor`.

The fake-environment trace separately records a `task.delay(375, ...)` call. The harness's `task.delay` shim creates a coroutine and defers it until after the main chunk; at flush time it executes the callback only if `coroutine.status(thread) == "suspended"`. In this trace that condition failed and the harness emitted `cancelled before it ran`. No `task.cancel(...)` statement appears in the trace, so the exact reason the thread was no longer suspended is unknown (it may have been closed or resumed by the protected code). This is one captured deferred callback, not evidence of a 375-second loop. The callback itself was not recovered.

Run 6 artifact: [downloadable GitHub Actions artifact](https://github.com/DreamingbullyYT/mrew/actions/runs/53145982833). The artifact expires after one day; the extracted intermediate JSON is described here so the findings remain in the repository.

The trace also records two empty `task.spawn` callback bodies. Together with the one deferred callback, these are the scheduler calls observed on this path; the trace does not show a repeating `task.wait` or Heartbeat loop in the telemetry sample. Since only 45 statements were captured and zero lazy constants were decoded, this is a limit of the observed path, not proof that no other path contains a loop.

The pinned harness source explains the deferred marker precisely: `task.delay(375, fn)` calls `captureFunction(fn, ..., due)`, which creates a suspended coroutine and places it in `DEFERRED`. At the end of the run, `runDeferred()` executes each stored callback only when `coroutine.status(thread) == "suspended"`; otherwise it emits `-- [envlog] cancelled before it ran`. The trace has no `task.cancel(...)` statement, so the marker does **not** prove that the script called the Roblox `task.cancel` API. It only establishes that the saved thread was no longer suspended when the harness flushed deferred callbacks; the trace does not identify which operation changed its state.

## 8. Prototype graph and alternate-root investigation

A closer graph walk of the run 6 JSON clarifies the relationship between the two early prototypes:

- Prototype 1 (capture sequence 1) owns table 113. Its captured field `w` points to table 115.
- Prototype 2 (capture sequence 2, the selected `root_callee`) owns table 282. Table 115 points to table 282 at array slot 84, so the outer table contains a reference to the selected root prototype.
- Prototype 2's captured field `w` points to table 285. Table 285 has 203 key/value entries; 33 of those values point to other captured prototype tables. This is consistent with a dispatch/child-prototype map and explains why the root walk fans out into many nested functions.
- Following serialized `{ "t": table_id }` edges outward from table 282 did not find table 115. This is only a statement about the captured table-reference graph: opaque `userdata` upvalues may carry relationships that the JSON graph cannot expose.
- Table 500 has 172 array entries, contains a shared set of runtime/library names (including HTTP-related Roblox API names), and is referenced by 27 other table entries. Its contents are therefore also compatible with environment/runtime support data; string presence alone cannot distinguish an API capability from a call actually made by the payload.
- Table 290 is directly referenced from table 282 and contains 1,475 entries. Its decoded names include `HttpService`, `GetService`, `IsStudio`, `IsClient`, `IsServer`, the Path2D curve APIs, and coroutine-library names `running`, `status`, and `close`. This clusters environment and coroutine introspection names close to the selected root's captured VM state, which is consistent with the temporary probes seen in the trace. It still is not a recovered call graph and does not prove that `coroutine.close` or any HTTP method was called.

The runtime markers identify prototype 2 as the immediate child of prototype 1 (`1:1,2:2`), so prototype 2 is not an arbitrary selection. However, the trace also contains deeper nested frames, including prototype 27. The next workflow run now adds those deeper frame IDs to the alternate-root list only when the primary lift is rejected as scaffolding. This will test whether a nested VM function can be lifted independently; even a clean nested function would be a fragment, not proof that it is the entire payload.

The run 6 fake-environment trace gives one more concrete limit: it recorded `game:GetService("HttpService")`, then a `DescendantAdded` connection on that service which was immediately disconnected; it later did the same kind of probe on `RunService`. The 45-statement trace contains no executed `RequestAsync`, `GetAsync`, or `PostAsync` call. This means no HTTP request was observed on the path the harness reached, not that every possible payload branch is free of network activity.

A second static cross-check of the decoded LPH string inventory (`lph-strings.tsv`, 168 entries) found `RunService`, `HttpService`, `GetChildren`, `RequestAsync`, `GetAsync`, `PostAsync`, and coroutine names such as `close`, `running`, and `status`, but no literal `Heartbeat`, `Stepped`, `RenderStepped`, `PostSimulation`, `PreSimulation`, `task.wait`, `Bomb`, or `Bombs`. This makes a bomb-count-dependent high-frequency loop in the visible string inventory less likely than the AutoFarm hot paths. It is not proof of absence: the payload is incompletely lifted and could assemble names dynamically or hide them in unresolved constants.

No HTTP behavior has been confirmed from the telemetry payload so far. The earlier conclusion remains: the separate AutoFarm script contains the strongest confirmed explanation for bomb-count-dependent lag; the telemetry payload is still only partially reconstructed.

## 9. Alternate-root lift and short loadstring capture (run 13)

Run 12 exposed why the nested alternate root had not actually been attempted: the pinned driver's `_set_dump_root()` called `Path.write_text(..., newline="\\\\n")`. That is the two-character string backslash+n, not a valid newline mode. The helper swallowed the resulting exception and returned `False`, so the log misleadingly reported that root 27 could not be selected. The Actions-only patch removes this optional `newline` argument; upstream files and the protected input remain unchanged.

With the writer fixed, run 13 found candidates `[2, 27]`, selected root 27, and improved the heuristic score from 178 to 2. The resulting static output is 15,230 bytes and is explicitly marked partial: 2 functions, 1 unresolved VM block, 0 unstructured jumps, and no new constant requests. It is not a readable reconstruction of the telemetry logic: the output still contains Luraph dispatch state (`I_1`, `o_1`, `r_1`), opaque `upv*` values, runtime stubs, and table-index references. Its final unresolved state is a numeric loop with `from=6`, `step=1`, and an upper bound equivalent to `TempVal + 6 - 1` (materialized call result `155_264_3`); the lifter cannot resolve that call result. The selected candidate is seen as a nested frame in the fake trace around `DescendantAdded` connections. The trace's callback bodies are empty, so this selection should be treated as an alternate fragment/probe path—not proof that this is the complete payload.

The fake harness also observed a secondary `loadstring` argument of 2,438 bytes, but stock logging preserved only its first 200 characters. The static string inventory contains a 2,311-character ASCII-art banner; that does not establish that the full 2,438-byte source consists only of a banner. Run 16 now patches the disposable harness to log complete `loadstring` source arguments up to 16 KB, retaining only a 200-character preview for larger chunks. This is capture-only instrumentation; it does not add execution or network access.

No `RequestAsync`, `GetAsync`, or `PostAsync` invocation has been observed in the trace. The telemetry payload remains incompletely recovered. The separate AutoFarm source remains the high-confidence explanation for lag that increases with bomb count.

## 10. Run 16: complete short `loadstring` argument captured

The disposable trace harness was patched to log the complete source argument for intercepted `loadstring` calls up to 16 KiB (larger chunks retain the 200-character preview). Run 16 completed successfully and captured the previously truncated 2,438-byte chunk in full.

- Exact source length: 2,438 bytes, 35 lines.
- SHA-256: `fa22c4d9aefad170807c1dccd3de7ea8ac66ea6888b026f961db38fa1a939e32`.
- The first ~2.3 KiB are an ASCII-art banner inside a Lua long comment.
- The executable remainder is the wrapper:
  `return setfenv(function(...) return MsHemI(...) end, setmetatable({ ["MsHemI"] = ... }, { __index = getfenv((...)) }))`
- In effect, the chunk returns a function that forwards calls to an injected `MsHemI` function, while installing a small environment mapping `MsHemI` to the chunk's vararg and inheriting missing globals from the supplied environment. The actual `MsHemI` function body is not contained in these 2,438 bytes.

This captured helper contains no literal URL, `HttpService` method, `RequestAsync`, `GetAsync`, `PostAsync`, `Heartbeat`, `Stepped`, or bomb reference. It is loader/environment glue, not the recovered telemetry implementation. The harness trace separately emits the plain text `removed at so its gonna be shit osrry!`; that line is outside the 2,438-byte argument, and its origin has not been established.

The interpretation is strengthened by the main LPH static string table: it contains the exact warning `Your Lua environment does not support load or loadstring, therefore you are unable to use Luraph's 'LPH_NO_UPVALUES' macro.` and the matching generic source template `--[[%s]] return setfenv(function(...) return %s(...) end, setmetatable({ ["%s"] = ... }, { __index = getfenv((...)) }))`. The 2,438-byte chunk has this exact executable template with `MsHemI` substituted for the generated function name. This is strong evidence that the short `loadstring` is Luraph's `LPH_NO_UPVALUES` compatibility wrapper: it places the supplied function in a custom environment and returns a forwarding closure, rather than containing an independent telemetry implementation. The actual function passed in as `MsHemI` is still the unknown part; run 21 adds a trace-only argument-identity probe to learn its Luau source/name metadata without invoking it separately.

Run 16 otherwise matches run 13: the alternate root 27 is selected (score 178 to 2), but the static output is still a partial 15,230-byte fragment with 2 lifted functions, 1 unresolved VM block, 0 unstructured jumps, and 0 new constant requests. The unresolved numeric loop still depends on the opaque result `TempVal("155_264_3", 1)`. The short helper capture therefore closes one evidence gap, but it does not recover the main protected code or prove the behavior of `MsHemI`.

The full run 16 trace file grows from 566 bytes to 2,890 bytes because the previous preview is now complete. It still records 45 statements in 0.23 seconds and the same fake-environment probes; no new recurring scheduler callback or HTTP request appears. The trailing trace line `removed at so its gonna be shit osrry!` appears outside the intercepted chunk and is retained as an unexplained output string, not interpreted as executable source.

## 11. Run 21: trace-only wrapper invocation probe

Run 21 (Actions run `53332057500`) added a narrowly scoped wrapper around the compiled function returned by the exact 2,438-byte `loadstring` source. The wrapper only records the number/type of arguments and `debug.info` source/line/name metadata for function arguments, then forwards the same arguments/returns to the original compiled chunk. It does not invoke `MsHemI` separately, inspect upvalues, or capture the function body.

The trace-only output confirms:
- The complete 2,438-byte LPH_NO_UPVALUES wrapper source was compiled and logged.
- There is **no** `loadstring#2438 factory called` record. The compiled wrapper's invocation was therefore not observed on this 45-statement path; no `MsHemI` argument identity was recovered.
- The fake environment reports `syn` as the only non-standard global in trace-only mode (the full VM run also has a set of single-letter obfuscated names). In the pinned harness, an unknown-global lookup is logged and replaced with a proxy. This is compatible with an executor-capability/environment check; it does not prove a `syn.request` call or any network activity.
- The trace remains the same set of temporary Path2D and DescendantAdded compatibility probes, with the six DescendantAdded listeners immediately disconnected.
- Trace-only mode still ends in `OSError: [Errno 9] Bad file descriptor` when the CLI prints the output path after writing the trace. The trace file itself is saved and valid despite exit code 1.

This strengthens the interpretation that the 2,438-byte chunk is a generated compatibility wrapper and that the observed path does not reach the protected function it is intended to wrap. It does not establish whether other branches invoke it.

## 12. Run 21 prototype graph: root 27 is an event-probe child

The run 21 `deduplicated.protos.json` confirms the table relationships with the current run's IDs (these IDs differ from earlier artifact runs):

- Proto 2 owns `self` table 232 and `w` table 235. Entry `w[3708]` points to table 1.
- Table 1 is the `self` table for proto 27; proto 27 is therefore a captured nested child of proto 2.
- Proto 27's `w` table is table 4. Entry `w[281]` points to table 82.
- Table 82 is the `self` table for proto 39. Proto 39 is therefore nested under proto 27, matching the empty callback bodies recorded for the `DescendantAdded` probes.

Proto 27's captured values and child-prototype map are consistent with the temporary event-availability probe path rather than a complete telemetry implementation. The trace records six `DescendantAdded` listeners (on game, workspace, temporary folders, HttpService, and RunService); each callback body is empty and each connection is immediately disconnected. This explains why root 27 can be lifted with a low scaffolding score while still yielding only a small fragment: it is a nested probe callback/function, not a clean top-level program root.

## 13. Run 22: common producer for unresolved VM bounds

The enhanced `luasym` diagnostic in run 22 found the producer of all three unresolved numeric-for upper bounds in root proto 2. Each `TempVal` is the result of a call through the same generated stub name, `luraph_runtime1` (an internal `SharedFn` wrapping a dump-only `OpaqueFn`). This is no longer three unrelated missing values: they share one unavailable Luraph runtime helper.

Root 27 still wins the alternate-root scan (score 178 to 3), with 2 lifted functions, 1 unresolved block, 0 unstructured jumps, and 0 new constant requests. Its remaining error is also a `TempVal` produced by `luraph_runtime1`. The output still has a partial dispatcher and no recovered telemetry HTTP call sites.

The pinned devirtualizer's `SharedFn` implementation documents this case as a VM closure obtained from the Luraph VM object. Script code cannot directly reach that object, so the lifter deliberately emits a named stub rather than recursively expanding the Luraph runtime. The generated stub returns `nil`, which is why the numeric loop bounds cannot be evaluated safely. The next probe adds the internal LPH function ID, proto tag, and variable-argument tail producer to determine whether the dump contains any stronger reference to the helper. No loop bounds are guessed.

## 14. Run 26: isolated lazy decoder lift (proto 37)

The workflow's separate lazy-root probe found the lazy-array `mtf` closure in 12 tables. Each record points to `lfid=1` with `pf.t=82`; `pid_of_table[82]=37`. The probe temporarily selects proto 37, lifts it to a separate file, then restores the selected main root. It does not replace the main output.

Result from run 26 (Actions run `53334903336`):
- Auxiliary file: `lazy-root-proto-37.luau`, **2,612 bytes**.
- 1 function lifted, 0 unresolved blocks, 0 new constant requests.
- The lift shows the lazy decoder's general table/loop machinery, but it still calls `luraph_runtime2(9, 9, caller_frame)`. That is another generated `SharedFn` stub, so the function is not self-contained and cannot be used to decode the remaining protected constants on its own.
- The main root remains proto 27, score 178 to 3, with 2 lifted functions, 1 unresolved block and 0 new constant requests. Its unresolved upper bounds are still produced by `luraph_runtime1`; in this run the underlying unnamed closure ID is **157** (it was 156 in run 23, because the harness assigned one additional function ID).

This confirms that proto 37 is the lazy-table `__index` decoder, not the unresolved runtime helper from the main root. These functions must not be conflated: the current run's mtf decoder is `lfid=1` with a proto tag, while the helper that blocks the loop bounds is `lfid=157` with no proto tag or captured AST body. The separate proto37 lift is useful structural evidence, but it does not recover the encrypted function loader or the telemetry application code.

## 15. Run 27: source-metadata probe for opaque helper closures

The next diagnostic changes only the disposable trace harness's prototype serializer. For anonymous closure IDs 150–160 it records `debug.info(fn, "sln")` (source, line, name) and argument-count metadata. It does not call those functions, inspect their upvalues, or change their return values. This targets the current `lfid=157` helper and its adjacent runtime closure IDs, so we can determine whether they originate from the captured script, the Luraph VM constructor, or the harness itself.

The probe is metadata-only. A source location pointing at a loader/runtime function would explain why the devirtualizer has no AST body for `lfid=157`; it would not itself establish that the function performs a network request or telemetry upload.

## 16. Run 29: source metadata for the opaque runtime helper

Run 29 (Actions run `53336699702`) successfully applied the metadata-only `LFDBG` probe. The serializer now reports source/line/name and fixed-argument/vararg metadata for anonymous function IDs 150–160. The output shows:

- `lfid157` — source `Script`, line 4, no debug name, 0 fixed parameters, `isvararg=true`.
- `lfid158` — source `Script`, line 4, no debug name, 2 fixed parameters, `isvararg=false`.
- `lfid150–156`, `lfid159` — same source and line, anonymous, 0 fixed parameters, not variadic.
- The serializer reports these IDs more than once because the function inventory is revisited while traversing shared environment tables.

This confirms that the hidden helper behind `luraph_runtime1` is a function originating from the protected `Script` chunk, not a function defined in the fake harness. It is an anonymous, variadic closure created in the protected chunk at source line 4. That narrows provenance, but it does not recover the function body or prove what its arguments mean. The devirtualizer still has no proto tag or AST for this closure (`pf_tid=None`, `has_node=False`) and still leaves one symbolic VM block. Metadata-only inspection did not invoke the helper or inspect its upvalues.

The run otherwise matches previous attempts: proto 27 selected (score 178 to 3), 2 lifted functions, 1 unresolved block; proto 37's isolated lazy decoder still lifts to 2,612 bytes but calls the separate `luraph_runtime2` stub. The trace remains 45 statements, 0.22 seconds, and has no observed HTTP request call.

The next diagnostic is independent static lifting of selected captured protos (bootstrap/root and nested callback/decoder candidates) from the preserved JSON dump. This can reveal more of the bootstrap path than relying solely on the automatically selected root; each result will be written separately and will not replace the main output.
