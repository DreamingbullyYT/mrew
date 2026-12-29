# APK extraction snapshot

**Target:** Kawaii 2.1.2 / Roblox 2.750.2046 / versionCode 25104  
**Source ZIP SHA-256:** `5a246e38f2ee5e89a97091d22263fdcd956d78600aec0303600eef2523fbf298`  
**Embedded APK SHA-256:** `1169ba4901df00a56bd32f6efd016fa5a8d301393596569da756f05cd4e73ad1`

The uploaded archive was extracted and verified. The embedded APK contains 2,442 file entries, including four DEX files and ARM64 native libraries. The decompressed APK tree has been packaged as a downloadable archive for this investigation.

- APK entries: 2,442
- Total original extracted bytes: 307,956,423
- Files individually gzip-compressed by the extraction policy: 3
- Individually stored extracted bytes: 223,204,949
- Complete extracted-tree archive: `kawaii-2.1.2-decompressed.tar.gz` (178,064,318 bytes)
- Archive SHA-256: `9c22a1522e009cb49b9d20df99445aab7428f508ee3fde52887d142ea175e74d`

The archive is provided separately rather than committed as a Git object: GitHub's regular Git file limit is 100 MB, and the complete extracted snapshot is larger. The repository now contains the reproducible extractor; run:

```bash
python tools/extract_kawaii_apk.py /path/to/com.roblox.client-4C8Qw8zdFasxckG7dyDPog==.zip
```

The script safely extracts the embedded APK and gzip-compresses individual files of at least 8 MiB only when compression saves at least 3%. It writes `EXTRACTION-MANIFEST.json` with original paths, sizes, and SHA-256 checksums. It uses only Python's standard library and does not execute the APK.
