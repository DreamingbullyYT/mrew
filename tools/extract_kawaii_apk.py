#!/usr/bin/env python3
"""Extract the APK from Kawaii's outer ZIP and unpack its contents safely.

Large APK entries are gzip-compressed individually when that saves at least
3%, keeping the extracted tree manageable. EXTRACTION-MANIFEST.json records
the original APK path, SHA-256 values, and any .gz storage substitutions.

Uses only the Python standard library. It does not install or execute APK code.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import zipfile

CHUNK = 1024 * 1024
GZIP_THRESHOLD = 8 * 1024 * 1024
MIN_SAVING = 0.03


def sha256(data: bytes) -> str:
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def safe_target(root: Path, archive_name: str) -> Path:
    name = PurePosixPath(archive_name)
    if name.is_absolute() or any(part in ("..", "") for part in name.parts):
        raise ValueError(f"Unsafe archive path: {archive_name!r}")
    target = root.joinpath(*name.parts)
    if root.resolve() not in target.resolve().parents and target.resolve() != root.resolve():
        raise ValueError(f"Archive path escapes output directory: {archive_name!r}")
    return target


def choose_apk(outer: zipfile.ZipFile, requested: str | None) -> str:
    if requested:
        if requested not in outer.namelist():
            raise ValueError(f"APK member not found in outer ZIP: {requested}")
        return requested
    candidates = [n for n in outer.namelist() if n.lower().endswith(".apk")]
    if len(candidates) != 1:
        raise ValueError(
            f"Expected exactly one embedded APK, found {len(candidates)}. "
            "Pass --apk-member to select one."
        )
    return candidates[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", help="Input APK or outer ZIP containing one APK")
    parser.add_argument("-o", "--output", default="kawaii-2.1.2-decompressed")
    parser.add_argument("--apk-member", help="Exact APK member path inside an outer ZIP")
    parser.add_argument("--no-gzip", action="store_true", help="Keep every extracted file uncompressed")
    args = parser.parse_args()

    source = Path(args.archive)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    # Accept either a standalone APK or the nested APK ZIP used by the intake.
    if zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as outer:
            names = outer.namelist()
            if source.suffix.lower() == ".apk":
                apk_bytes = source.read_bytes()
                apk_member = source.name
            else:
                apk_member = choose_apk(outer, args.apk_member)
                apk_bytes = outer.read(apk_member)
    else:
        raise SystemExit("Input is not a readable ZIP/APK archive.")

    apk_sha = sha256(apk_bytes)
    manifest_files = []
    with zipfile.ZipFile(__import__("io").BytesIO(apk_bytes)) as apk:
        for info in apk.infolist():
            target = safe_target(output, info.filename)
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue

            raw = apk.read(info.filename)
            stored = raw
            stored_path = target
            gzipped = False
            if not args.no_gzip and len(raw) >= GZIP_THRESHOLD:
                candidate = gzip.compress(raw, compresslevel=6, mtime=0)
                if len(candidate) <= int(len(raw) * (1 - MIN_SAVING)):
                    stored = candidate
                    stored_path = target.with_name(target.name + ".gz")
                    gzipped = True

            stored_path.parent.mkdir(parents=True, exist_ok=True)
            stored_path.write_bytes(stored)
            manifest_files.append({
                "apk_path": info.filename,
                "stored_path": stored_path.relative_to(output).as_posix(),
                "original_size": len(raw),
                "stored_size": len(stored),
                "gzip": gzipped,
                "sha256": sha256(raw),
            })

    manifest = {
        "source_archive": source.name,
        "embedded_apk": apk_member,
        "apk_sha256": apk_sha,
        "compression_policy": {
            "threshold_bytes": GZIP_THRESHOLD,
            "minimum_saving_percent": int(MIN_SAVING * 100),
            "gzip_level": 6,
        },
        "file_count": len(manifest_files),
        "original_total_bytes": sum(x["original_size"] for x in manifest_files),
        "stored_total_bytes": sum(x["stored_size"] for x in manifest_files),
        "gzip_file_count": sum(x["gzip"] for x in manifest_files),
        "files": manifest_files,
    }
    (output / "EXTRACTION-MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in manifest.items() if k != "files"}, indent=2))


if __name__ == "__main__":
    main()
