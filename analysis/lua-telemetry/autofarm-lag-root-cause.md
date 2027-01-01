# AutoFarm lag root-cause analysis

Date: 2027-01-01  
Source: `AimikaNarak/database/SuperBombSurvivalAutoFarm.lua` at commit `a791c489502fcb31f244fef8afcbda94ea151798`  
Git blob SHA-1: `2cf324dfb19b6428fc7435b1976bc9d3bad6cf48`  
Source was statically decoded; **the AutoFarm script was not executed**.

## Finding

The strongest code-level explanation for lag when many bombs are present is the AutoFarm's own bomb-processing and dodge-planning work. The decoded source contains **two bomb-count-dependent hot paths**:

1. A `RunService.Stepped` callback enumerates every child of `workspace.Bombs` on every physics step while the `Slow + push away bombs` feature is enabled. That feature is enabled by default in the script's initial state.
2. The main `RunService.Heartbeat` planner runs at up to 10 times per second, builds a threat list by scanning bombs and hazards, then runs a multi-candidate dodge-position search. Each candidate is scored against the entire threat list and may also trigger a line-of-sight raycast and a spatial overlap query.

Both workloads grow with the number of active bombs. The second can multiply the number of per-bomb calculations by hundreds of candidate positions per planning tick.

This is a strong, direct code-level match for “lag when there are many bombs”. The exact percentage of frame time it consumes on a particular phone cannot be measured from static source alone; that requires an in-game profiler or controlled A/B test. The algorithmic cause is, however, visible and reproducible from the code structure.

## Automated decode verification

The corrected decoder and workflow were independently validated in [GitHub Actions run 5](https://github.com/DreamingbullyYT/mrew/actions/runs/53145183540):

- 4,829 encoded string references decoded.
- 807 unique decoded values recovered.
- Decoded source size: **187,395 bytes** (from 264,140 bytes).
- Decoded source SHA-256: `05de7ed9a8a67f74bc2482e0d6e575e4762a9a2179605458b459c9f82927678b`.
- The TSV contains 4,829 decoded references.
- `luau-ast` parsed the decoded file and the AST JSON was validated.

The committed decoded source matches the output hash from the workflow artifact. No AutoFarm code was executed during this verification.

## Evidence

Offsets below refer to the committed decoded one-line source file `samples/lua/autofarm/SuperBombSurvivalAutoFarm.decoded.lua`.

### A. Per-physics-step bomb scan

- State initialization at offset **142,394** includes:
  - `dodgeOn = true`
  - `collectOn = true`
  - `flyOn = true`
  - `bringOn = true`
  - **`bombCtlOn = true`**
- The UI labels this switch **“Slow + push away bombs”** and describes it as slowing bombs whose physics the client owns and pushing them out of range (around offset **162,424**).
- The callback begins at offset **182,821**:
  `RunService.Stepped:Connect(...)`
- Inside the callback, under `O.bombCtlOn` and the character's `PlayingHumanoid` tag, it runs:
  `for ... in ipairs(workspace.Bombs:GetChildren()) do ... end`

For each child, the classifier `X` (offset **148,452**) checks its name, `GetAttribute("DisarmBonus")`, and `FindFirstChild("BombName")`. For recognised bombs the callback checks whether it is a BasePart or Model, finds the relevant part, checks `Anchored`, calls `isnetworkowner`, reads `AssemblyLinearVelocity` and `Position`, computes distance and a bomb-specific radius, and may write `AssemblyLinearVelocity` or `CFrame` / `PivotTo`.

That is a full child-list traversal plus per-candidate Instance/executor work at physics-step frequency. With N children and F physics steps per second, the outer scan alone is proportional to N × F; recognised bombs add more work.

### B. Main dodge planner: repeated work for every threat

- Main planner callback begins at offset **177,132**.
- It contains the explicit throttle:
  `if now - O.lastPlan < 0.1 then return end`
  followed by `O.lastPlan = now`. That caps planning to about 10 runs/second when the player is alive and in a round.
- It calls `l(playerPosition, now)` to build the hazard/threat list (function begins at offset **150,068**).
- `l` calls `workspace.Bombs:GetChildren()` again, classifies candidate bombs with `X`, reads position and velocity, extrapolates movement, and can add multiple threat points for one bomb. It also scans CollectionService tags `Burning` and `Electric`, plus recent explosions.
- The player starts with `flyOn = true`, so when the threat list is non-empty, the Heartbeat planner selects the 3D safe-position routine `s` (offset **153,712**). A further gating issue is visible around offset **179,200**: the planner calls `s` (or the ground routine `x`) *before* it checks `O.dodgeOn`. The `Auto dodge` setting therefore gates the later movement decision, but does not prevent the expensive route search from running. Turning Auto dodge off alone may not remove that CPU cost.
- `s` searches **12 directions** (`D = 12`), up to **6 horizontal distances** (`L = {0, 10, 20, 32, 48, 70}`), and **5 vertical offsets** (`S = {0, 14, 28, 42, -14}`). Because the zero-distance candidate is only checked in the first direction, this is up to **305 candidate positions** per pass.
- For each eligible candidate, `F(candidate, threats)` searches the entire threat list for the nearest danger. If the score improves, the planner also performs `q` (raycast line-of-sight) and `k` (`workspace:GetPartBoundsInRadius(candidate, 2.5, ...)`).
- If the first search cannot find a sufficiently safe location, the code can call `s` a second time with an alternate vertical constraint.

The rough work per planning tick therefore grows with both the number of bombs/threat points and the number of candidate positions. If there are B threat points, scoring alone can approach 305 × B distance checks per search, before raycasts and overlap queries.

### C. Other repeated scans

- The `workspace.Bombs` children are also scanned by the main Heartbeat threat-builder and a background item-icon/cache task that wakes once per second.
- The Explosion `ChildAdded` callback tracks blast history. When two same-name blasts occur within 1.5 seconds and have a particular spatial separation, it inserts 10 synthetic threat points to model a carpet/line explosion. This is event-driven rather than per-frame but increases the threat-list length used by the dodge planner.
- The obstacle-planning helper `s` uses raycasts and `GetPartBoundsInRadius`; these are spatial queries, not cheap string/table operations.

## Likely cause ranking

1. **Highest confidence: the default-on per-frame `Stepped` scan and bomb slow/push calculations.** This is the clearest always-running cost that scales directly with all children of `workspace.Bombs`.
2. **Also potentially significant: 10 Hz dodge planning over a threat list derived from all bombs, with up to 305 candidate positions per pass and raycast/overlap checks.** This path is especially likely to spike when many bombs and explosions are simultaneously active.
3. **Secondary: item/hazard scans and repeated explosion-threat bookkeeping.**

## What is not implicated by the available evidence

The RScripts telemetry payload is a separate Luraph v14.8 file. The latest offline fake-environment run (#16) captured 45 statements in **0.23 seconds**. It includes temporary Path2D probes and six `DescendantAdded` connections (on `game`, `workspace`, temporary folders, `HttpService`, and `RunService`) that were disconnected immediately. It also captured the entire secondary 2,438-byte `loadstring` argument: an ASCII-art comment followed by an environment wrapper that returns a function forwarding to `MsHemI`. No `RequestAsync`, `GetAsync`, or `PostAsync` invocation was observed. The devirtualizer selected alternate root 27 (heuristic score 178 to 2) but still produced only a 15,230-byte partial fragment: 2 lifted functions, 1 unresolved VM block, 0 unstructured jumps, and 0 new constant requests. Its CLI still ends with an internal `Bad file descriptor` while printing the result; the trace and workflow nevertheless complete. The protected payload therefore remains only partially understood. This does **not** prove telemetry is harmless. It does mean the AutoFarm source currently provides much stronger, direct evidence for the bomb-count-related lag.

## Recommended performance fix

The cleanest first A/B test is to turn **“Slow + push away bombs” OFF** while leaving the other settings unchanged. The source persists this setting as `bombCtlOn`; the default for a fresh configuration is true (a previously saved `SBSHub.json` setting can override it). For a second test, turn **“Fly freely” OFF** to select the smaller ground planner instead of the 3D search. Do not rely on turning **“Auto dodge” OFF** as a CPU test: the current code calculates the route before checking that toggle.

For a code fix, avoid enumerating `workspace.Bombs:GetChildren()` and running ownership/Instance queries on every physics step. Maintain a candidate-bomb set from `Bombs.ChildAdded` / `ChildRemoved` (plus a one-time initial scan), cache the relevant BasePart/PrimaryPart and classification, then process that set on a throttled cadence or in a time-sliced batch. Revalidate cached references when an item changes or is removed.

Separately, throttle the dodge planner more aggressively under high threat counts and reduce the candidate search when there are many simultaneous bombs. Keep a spatial index or bucketed threat representation so each candidate does not rescan every threat point. Cache static tagged hazards instead of calling `GetTagged` repeatedly.

A safe initial A/B sequence is:
1. Compare a busy round with `bombCtlOn=false` and `bombCtlOn=true`, with the same dodge/fly settings.
2. If the biggest difference remains, keep `bombCtlOn=false` and compare `flyOn=false` versus `flyOn=true` to isolate the 305-candidate 3D planner.
3. Use MicroProfiler/Script Performance to compare the `Stepped` and `Heartbeat` callback costs. Do not rely on the number of bombs alone as a CPU measurement.

No live game execution or device profiling was performed during this investigation.
