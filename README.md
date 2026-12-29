# MREW — Kawaii key-system removal investigation

## Sole project objective

Investigate an authorized standalone/keyless version of the Kawaii 2.1.2 client that does not depend on the Kawaii key-system, account credits, or key-system authorization-server availability, while preserving the actual runtime and keeping the build stable.

**Important terminology:** the user confirms that Kawaii itself is free to use; the issue is the key-system/credit gate, not a paid subscription. The previously documented `freeTrial` mode is an observed server-provided access state, but it is not the project's target outcome.

This is **not** a project to recreate the executor, replace its UI, or reverse-engineer unrelated features. Keep the investigation focused on the key-system boundary and the smallest necessary integration changes. Do not assume that blocking all Kawaii traffic is safe: the current client also uses server-issued authorization leases, and the native validation path is not yet understood.

**Authorization:** The project owner reports having received explicit permission (a "green light") from the Kawaii team to pursue this modification, but was not given source code. We will treat this as an authorized reverse-engineering effort, while keeping the work narrowly scoped to the key requirement.

## Current target

The user-supplied ZIP contains the APK at `com.roblox.client-4C8Qw8zdFasxckG7dyDPog==/base.apk`.

- Package: `com.roblox.client`
- App label: `Kawaii <3`
- Roblox client version: `2.750.2046` (versionCode `25104`)
- APK size: 210,222,206 bytes
- APK SHA-256: `1169ba4901df00a56bd32f6efd016fa5a8d301393596569da756f05cd4e73ad1`
- ZIP size: 292,824,372 bytes
- ZIP SHA-256: `5a246e38f2ee5e89a97091d22263fdcd956d78600aec0303600eef2523fbf298`

## Current key-flow findings

**Terminology correction:** the project target is removal of the Kawaii key-system/credit dependency, not merely use of the vendor's limited freeTrial-hours mode. The `kawaii_...` value is the account ID used by the current build; its role in the credit gate is server-side and not fully established. The official freeTrial schema is documented as background evidence in [analysis/official-access-model.md](official-access-model.md).

**Status:** the Java/DEX account credential and endpoint/request/response field flow are mapped. The Free trials panel is also behind the saved account credential and is not a pre-login keyless route. Native lease validation and exact server-side acceptance rules remain unresolved. No APK modifications have been made.

- The sign-in dialog accepts the Kawaii account ID, formatted as kawaii_ followed by 64 lowercase hexadecimal characters; this is not the paid keysystem key.
- After account sign-in, the coordinator checks `/api/account/subscription`, then requests an authorization lease through the client auth endpoint. The server-side access model includes free/keyless hours as well as keysystem/paid time.
- The client and paid Farmer account protocols are separate; the Farmer route is not a keyless switch.
- The APK models freeTrial allowances separately from licenseOverview paid/keysystem time. Its Free trials UI has a keysystemUrl field, but no local entitlement override.
- The primary authorization POST carries protocol, device/instance, nonce and usage metadata; the server response supplies lease/time/session fields which are checked before native authorization.
- Runtime state checks both native authorization validity and local persisted state.
- The APK advertises a paid plan that can skip the keysystem, but the traced Java path only builds an upgrade prompt and opens an external purchase URL. No local entitlement bypass is established.
- KawaiiLuaRuntimeBridge.p() decodes and loads zstd-jni-1.5.7-6, then calls nativeBootstrap(context). The string decoder uses XOR 0xB530.
- The DT_INIT entry point branches to file-backed obfuscated code at 0x71a28cc, which branches again to 0x76726e8. This code's purpose is not identified.
- 47 Kawaii UI JNI exports plus JNI_OnLoad point into an executable memory-only PT_LOAD region; the on-disk library has no code bytes at those virtual addresses.
- A file-backed DT_INIT initializer branches into the library's large obfuscated code region. The exact materialization routine remains unresolved.

Detailed report: [analysis/key-flow-investigation.md](analysis/key-flow-investigation.md)  
Method/evidence index: [analysis/key-flow-evidence.tsv](analysis/key-flow-evidence.tsv)  
Paid-plan path: [analysis/paid-plan-path.md](analysis/paid-plan-path.md)  
Native authorization symbols: [analysis/native-authorization-symbols.tsv](analysis/native-authorization-symbols.tsv)  
Native bootstrap/layout: [analysis/native-bootstrap-loader.md](analysis/native-bootstrap-loader.md)  
Server communication map: [analysis/server-communication-map.md](analysis/server-communication-map.md)
Execution endpoint analysis: [analysis/execution-endpoint-analysis.md](analysis/execution-endpoint-analysis.md)
Account credential/protocol: [analysis/account-auth-protocol.md](analysis/account-auth-protocol.md)  
Official access model: [analysis/official-access-model.md](analysis/official-access-model.md)  
Free/keyless execution flow: [analysis/free-keyless-access-flow.md](analysis/free-keyless-access-flow.md)  
Free-mode test plan: [analysis/free-keyless-validation-plan.md](analysis/free-keyless-validation-plan.md)  
Authorization state machine: [analysis/authorization-state-machine.md](analysis/authorization-state-machine.md)  
Free trials path: [analysis/free-trials-path.md](analysis/free-trials-path.md)  
ELF segment table: [analysis/native-layout-segments.tsv](analysis/native-layout-segments.tsv)  
Vendor debug inputs: [analysis/vendor-debug-inputs.md](analysis/vendor-debug-inputs.md)

Reproduce the focused DEX scan:

```bash
python tools/scan_kawaii_keyflow.py /path/to/kawaii-base.apk
```

The DEX scanner is a navigation aid, not a decompiler. For the supported free/keyless path, preserve account ID sign-in and validate the server-issued freeTrial lease described in the linked access-flow report. Inspect the bootstrap sequence with `python tools/inspect_kawaii_bootstrap.py /path/to/original-kawaii.zip`; inspect ELF segments/imports with `python tools/inspect_kawaii_native_layout.py /path/to/original-kawaii.zip`; inspect focused authorization symbols with `python tools/inspect_kawaii_native_symbols.py /path/to/original-kawaii.zip`. These tools use only the Python standard library and do not install or execute the APK.

## Scope

1. Identify the key prompt and the user-visible states around it.
2. Establish, at a high level, whether key status depends on local state, a remote service, or both.
3. Record the relevant app components and evidence without broad, unrelated executor analysis.
4. Only make a keyless modification when the owner has authorized it or the project provides a supported configuration/build for that purpose.

The initial package inventory is in [analysis/initial-findings.md](analysis/initial-findings.md). It contains wider static-triage observations; those are background evidence, not the current project scope.

## Binary handling

The original ZIP/APK and full extracted snapshot are distributed separately rather than committed as regular Git files: the source ZIP is about 293 MB, the APK is about 210 MB, and the complete extracted snapshot is about 178 MB compressed, exceeding GitHub's 100 MB regular Git file limit. The reproducible extractor is [tools/extract_kawaii_apk.py](tools/extract_kawaii_apk.py); see [analysis/apk-extraction.md](analysis/apk-extraction.md) for hashes, extraction details, and the snapshot layout.

## Reproduce the intake scan

```bash
python tools/inspect_kawaii_zip.py /path/to/com.roblox.client-4C8Qw8zdFasxckG7dyDPog==.zip
```

The scanner uses Python's standard library and does not install or execute the APK.
