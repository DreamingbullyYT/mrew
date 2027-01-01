#!/usr/bin/env python3
"""Patch the pinned Luraph v14.8 driver to report nested runtime frames as alternate roots.

This changes only the disposable Actions checkout of the third-party deobfuscator.
The repository's protected Lua input is not modified or executed.
"""
from __future__ import annotations

import argparse
from pathlib import Path

OLD = "    return ranked\n\n\ndef _trace_root_hint"
NEW = """    # Keep nested instrumented frames as diagnostic alternate roots too.
    # The immediate child remains first; deeper frames are tested only when
    # the primary lift is classified as Luraph/bootstrap scaffolding.
    nested_hits = {}
    for line in body.splitlines():
        m = re.match(r"^\\s*--@\\d+\\s*(.*)$", line)
        if not m:
            continue
        parts = m.group(1).split(",")
        for part in parts[2:]:
            q = re.match(r"^(\\d+):([^,\\s]*)", part.strip())
            if q:
                pid = int(q.group(1))
                nested_hits[pid] = nested_hits.get(pid, 0) + 1
    nested = sorted(nested_hits, key=lambda pid: (-nested_hits[pid], -last_seen.get(pid, 0)))
    ranked.extend(pid for pid in nested if pid not in ranked)
    return ranked


def _trace_root_hint"""

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", required=True, type=Path)
    args = parser.parse_args()
    source = args.driver.read_text(encoding="utf-8")
    if source.count(NEW):
        print("Nested-root diagnostic patch is already present.")
        return 0
    if source.count(OLD) != 1:
        raise SystemExit("Expected one exact Luraph root-ranking anchor; refusing an ambiguous patch.")
    patched = source.replace(OLD, NEW, 1)
    compile(patched, str(args.driver), "exec")
    args.driver.write_text(patched, encoding="utf-8", newline="\n")
    print("Patched pinned driver; immediate child remains primary and nested frames are fallback candidates.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
