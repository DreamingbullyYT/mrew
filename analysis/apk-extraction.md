# Kawaii 2.1.2 APK extraction

**Target:** Kawaii 2.1.2 / Roblox 2.750.2046 / versionCode 25104  
**Source ZIP SHA-256:** `5a246e38f2ee5e89a97091d22263fdcd956d78600aec0303600eef2523fbf298`  
**Embedded APK SHA-256:** `1169ba4901df00a56bd32f6efd016fa5a8d301393596569da756f05cd4e73ad1`

The supplied ZIP was extracted, and the embedded `base.apk` was extracted into a 2,442-entry APK tree. The one extracted file larger than 100 MiB was:

- `lib/arm64-v8a/libroblox.so`: 111,912,920 bytes (106.7 MiB)

It was compressed individually with XZ level 3 and verified with `xz -t`:

- Stored as `lib/arm64-v8a/libroblox.so.xz`
- Compressed size: 36,838,288 bytes (35.1 MiB)
- Original SHA-256: `5249f241dcc63dc2ea573355ec3a1526a694a84206d2ab2a39ef489d5e44bf28`
- Compressed-file SHA-256: `b273de2fe293be7587adc7bb0970101b4312987b92d64fac60cfced023ed2c18`

The extracted tree contains 2,443 files including its extraction README, occupies 232,882,330 bytes, and has no individual file larger than 100 MiB.

## Reconstructing the delivered archive

The complete TAR archive is 225 MiB and was split into three parts, each below 100 MB. After downloading all three parts into the same directory, concatenate them in numeric order:

```sh
cat kawaii-2.1.2-apk-tree.tar.part-000 \
    kawaii-2.1.2-apk-tree.tar.part-001 \
    kawaii-2.1.2-apk-tree.tar.part-002 > kawaii-2.1.2-apk-tree.tar
tar -xf kawaii-2.1.2-apk-tree.tar
```

To restore the compressed native library:

```sh
xz -dk kawaii-2.1.2-apk-tree/lib/arm64-v8a/libroblox.so.xz
```

The archive and parts were checked by reassembling the parts byte-for-byte and listing the TAR successfully. The binary archive parts are delivered as conversation files; they are not Git objects in this repository. GitHub's regular Git file limit is 100 MB. The repository retains the extraction tooling and this reproducible record.

For future extraction from the original ZIP, run:

```bash
python tools/extract_kawaii_apk.py /path/to/com.roblox.client-4C8Qw8zdFasxckG7dyDPog==.zip
```

The extractor uses Python's standard library and does not execute the APK.
