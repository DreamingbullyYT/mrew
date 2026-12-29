# MREW — Mod Reverse Engineering Workspace

This repository is the workspace for investigating the Roblox client/mod behavior supplied for this project.

## Initial input

The uploaded file was a ZIP containing an Android Roblox client package, not a standalone mod archive.

- Original archive: `com.roblox.client-4C8Qw8zdFasxckG7dyDPog==.zip`
- Archive size: 292,824,372 bytes
- SHA-256: `5a246e38f2ee5e89a97091d22263fdcd956d78600aec0303600eef2523fbf298`
- Main APK: 210,222,206 bytes
- ARM64 native library: `lib/arm64/libroblox.so` (111,912,920 bytes)
- Other included material: Android native libraries, `base.odex`, and `base.vdex`

## Important

The binary archive has **not** been committed. The ZIP is about 293 MB and the main APK and `libroblox.so` each exceed GitHub's 100 MB regular Git file limit. This repository currently stores the intake notes only; no claim is made that the binary has been uploaded.

## Reverse-engineering workflow

1. Preserve and identify the exact target build and package metadata.
2. Inspect the APK manifest, DEX contents, native libraries, and symbols/strings.
3. Identify the mod's actual payload or behavior separately from the stock Roblox client.
4. Document findings with reproducible commands, file offsets, hashes, and evidence.
5. Keep analysis artifacts separate from any redistributed proprietary client binaries.

## Scope

Analyze only software and game behavior the project owner is authorized to inspect. Do not treat this stock client package as proof that the target mod is included.
