# Offline devirtualizer environment review

Date: 2027-01-01

## Candidate tool

- Repository: `larpcorrupt/luraph-v15-v14.x-deobfuscator`
- Pinned source commit: `a577e5f8f4cd031978f8ec935b9785b5495374ac`
- Engine entry point: `Deobfuscator/deobf/cli.py`
- Luraph engine: `Deobfuscator/deobf/obfuscators/luraph_v14_8/`
- Luau runtime source pin: `luau-lang/luau` tag `0.739`

The project contains a dedicated v14.8 engine. Its pipeline instruments VM closure entry points, executes the protected chunk in a standalone Luau VM with a simulated Roblox environment, records environment interactions, and lifts captured VM prototypes. It is not a plain text formatter.

## Environment observations

Reviewed source files:

- `Deobfuscator/deobf/harness.py`
- `Deobfuscator/deobf/envlog.luau`
- `Deobfuscator/deobf/obfuscators/luraph_v14_8/driver.py`
- `Deobfuscator/deobf/obfuscators/luraph_v14_8/vmmap.py`
- `Deobfuscator/deobf/bin/build_luau.py`

The offline runtime assigns the analyzed source a dedicated fake global environment (`ENV` / `E`). Source review found these relevant behaviors:

- `game`, `workspace`, services, and instances are represented by logging proxies.
- HTTP methods such as `HttpGet`, `GetAsync`, `PostAsync`, and `RequestAsync` are represented by fake calls that record URLs and return placeholders.
- Executor request functions (`request`, `http_request`, `http.request`) record their URL and return placeholder response values.
- Executor filesystem functions such as `writefile`, `appendfile`, `makefolder`, and `delfile` emit trace records; `readfile` returns a placeholder.
- `require` returns a placeholder module representation.
- The script-visible `os` table is limited to `clock`, `time`, `date`, and `difftime`.
- The harness runs the main source in a coroutine with its fake environment. It has a script time budget, a process timeout, and a no-output stall watchdog.
- `--studio` selects a different path using an actual Roblox Studio bridge and is **not** used by this workflow.

The workflow uses checkout actions with `persist-credentials: false`, gives the job only `contents: read`, and does not explicitly pass repository secrets to the devirtualizer. The devirtualizer process inherits the GitHub-hosted runner environment, with `HOME` and `TMPDIR` redirected to temporary paths; this is not a minimal environment, and runner-provided variables cannot be ruled out. Results are stored only as a one-day Actions artifact and the reconstructed output is not committed back to the repository.

## Limitations and residual risk

This is a reviewed fake runtime, **not a formally proven operating-system sandbox**. The Luau binary and devirtualizer are third-party code, and interpreter vulnerabilities or an unforeseen path through the runtime cannot be ruled out. The workflow reduces exposure but should not be described as a guarantee of absolute isolation.

The fake Roblox API also differs from an actual Roblox client. Environment-dependent branches may fail, take a different path, or remain unrecovered. A returned trace is observed behavior under this fake environment; it is not proof of everything the script does in Roblox.

## Workflow

The branch workflow also fetches the separate AutoFarm script from a pinned public commit, verifies its Git blob hash, and runs a static string decoder. That step does not execute the AutoFarm script.

The branch workflow is:

`.github/workflows/lua-telemetry-deobfuscate.yml`

It pins both dependencies, builds the Luau interpreter and AST utility, parses the source, then runs the v14.8 engine in fake offline mode. It is configured to collect debug/work files and an artifact even when the devirtualization step fails.

No execution in Roblox, Studio, or a live executor is part of this investigation.
