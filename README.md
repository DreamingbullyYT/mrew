# MREW — Mod Reverse Engineering Workspace

Workspace for static and dynamic investigation of the Kawaii-modified Roblox Android client supplied in the conversation.

## Current target

The ZIP **does contain the target APK** at `com.roblox.client-4C8Qw8zdFasxckG7dyDPog==/base.apk`.

- Package: `com.roblox.client`
- App label: `Kawaii <3`
- Roblox client version: `2.750.2046` (versionCode `25104`)
- APK size: 210,222,206 bytes
- APK SHA-256: `1169ba4901df00a56bd32f6efd016fa5a8d301393596569da756f05cd4e73ad1`
- ZIP size: 292,824,372 bytes
- ZIP SHA-256: `5a246e38f2ee5e89a97091d22263fdcd956d78600aec0303600eef2523fbf298`

The APK includes Kawaii-specific DEX classes, a bundled public Luau API reference (420 functions / 269 aliases), Kawaii UI assets, and strings identifying runtime, workspace, AutoExec, and MCP components.

## First findings

See [analysis/initial-findings.md](analysis/initial-findings.md) for the evidence inventory, hashes, API surface, UI asset provenance, native-library notes, limitations, and next analysis steps.

## Reproduce the intake scan

```bash
python tools/inspect_kawaii_zip.py /path/to/com.roblox.client-4C8Qw8zdFasxckG7dyDPog==.zip
```

The script uses only the Python standard library. It does not install or execute the APK.

## Binary handling

The original ZIP and APK have **not** been committed. The ZIP is about 293 MB and the APK is about 210 MB; the main native library alone is about 112 MB. These exceed GitHub's 100 MB regular Git file limit. The repository stores reproducible notes and analysis tooling, not a redistributed copy of the proprietary client binaries.

## Next

1. Decompile the DEX files and map the Kawaii bootstrap/runtime bridge.
2. Locate native JNI implementation points and trace the Luau API registrations.
3. Compare the ARM64 library against the matching official Roblox build.
4. Trace script storage, AutoExec, MCP, and overlay lifecycle.

Only analyze software and behavior the project owner is authorized to inspect. Do not treat static strings as proof of runtime behavior.
