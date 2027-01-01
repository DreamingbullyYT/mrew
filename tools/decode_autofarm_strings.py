#!/usr/bin/env python3
"""Statically decode the string layers used by SuperBombSurvivalAutoFarm.lua.

Only the script's constant/string tables are decoded. The Lua source is never
executed by this tool. Output retains the original control-flow structure.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path


PREFIX = "local CV={"
TABLE_END = "}for i,v in ipairs({{1;4288}"
STRING_CALL = re.compile(
    r"YV\s*\[\s*VV\s*\(\s*sV\s*\(\s*(\d+)\s*\)\s*,\s*(\d+)\s*\)\s*\]"
)


def lua_quoted_string(source: str, pos: int) -> tuple[bytes, int]:
    if pos >= len(source) or source[pos] != '"':
        raise ValueError(f"expected a double-quoted Lua string at offset {pos}")
    out = bytearray()
    i = pos + 1
    escapes = {
        "a": 7, "b": 8, "f": 12, "n": 10, "r": 13, "t": 9,
        "v": 11, "\\": 92, '"': 34, "'": 39,
    }
    while i < len(source):
        ch = source[i]
        if ch == '"':
            return bytes(out), i + 1
        if ch != "\\":
            code = ord(ch)
            if code > 255:
                raise ValueError(f"non-byte character in Lua string at offset {i}")
            out.append(code)
            i += 1
            continue
        i += 1
        if i >= len(source):
            raise ValueError("trailing backslash in Lua string")
        esc = source[i]
        if esc in escapes:
            out.append(escapes[esc])
            i += 1
        elif esc == "z":
            i += 1
            while i < len(source) and source[i].isspace():
                i += 1
        elif esc == "x":
            digits = source[i + 1 : i + 3]
            if len(digits) != 2 or not re.fullmatch(r"[0-9A-Fa-f]{2}", digits):
                raise ValueError(f"invalid hexadecimal escape at offset {i}")
            out.append(int(digits, 16))
            i += 3
        elif esc == "u" and i + 1 < len(source) and source[i + 1] == "{":
            end = source.find("}", i + 2)
            if end < 0:
                raise ValueError(f"unterminated Unicode escape at offset {i}")
            codepoint = int(source[i + 2 : end], 16)
            out.extend(chr(codepoint).encode("utf-8"))
            i = end + 1
        elif esc.isdigit():
            digits = esc
            i += 1
            for _ in range(2):
                if i < len(source) and source[i].isdigit():
                    digits += source[i]
                    i += 1
                else:
                    break
            out.append(int(digits, 10) & 0xFF)
        elif esc == "\n":
            out.append(10)
            i += 1
        elif esc == "\r":
            i += 1
            if i < len(source) and source[i] == "\n":
                i += 1
            out.append(10)
        else:
            raise ValueError(f"unsupported Lua escape \\{esc} at offset {i}")
    raise ValueError(f"unterminated Lua string beginning at offset {pos}")


def parse_cv(source: str) -> list[bytes]:
    begin = source.find(PREFIX)
    if begin < 0:
        raise ValueError("could not find the CV string table")
    start = begin + len(PREFIX)
    end = source.find(TABLE_END, start)
    if end < 0:
        raise ValueError("could not find the end of the CV table")

    values: list[bytes] = []
    i = start
    while i < end:
        if source[i] == '"':
            value, i = lua_quoted_string(source, i)
            values.append(value)
        else:
            i += 1
    if not values:
        raise ValueError("the CV table did not contain any strings")
    return values


def parse_lua_char_map(source: str, marker: str, end_marker: str) -> dict[int, int]:
    start = source.find(marker)
    if start < 0:
        raise ValueError(f"could not find map declaration {marker!r}")
    start = source.find("{", start)
    end = source.find(end_marker, start)
    if start < 0 or end < 0:
        raise ValueError(f"could not find the end of map {marker!r}")
    body = source[start + 1 : end]

    mapping: dict[int, int] = {}
    pattern = re.compile(
        r'\[\s*"((?:\\.|[^"\\])*)"\s*\]\s*=\s*(\d+)'
        r'|(?<![\w"])((?:[A-Za-z_][A-Za-z_0-9]*))\s*=\s*(\d+)'
    )
    for match in pattern.finditer(body):
        if match.group(1) is not None:
            key = match.group(1)
            key_bytes, _ = lua_quoted_string('"' + key + '"', 0)
            if len(key_bytes) != 1:
                continue
            mapping[key_bytes[0]] = int(match.group(2))
        else:
            key = match.group(3).encode("ascii")
            if len(key) == 1:
                mapping[key[0]] = int(match.group(4))
    if not mapping:
        raise ValueError(f"could not parse character map {marker!r}")
    return mapping


def decode_custom_b64(data: bytes, mapping: dict[int, int]) -> bytes:
    out = bytearray()
    acc = 0
    bits = 0
    for ch in data:
        if ch == 61:  # '='
            break
        value = mapping.get(ch)
        if value is None:
            continue
        acc = (acc << 6) | value
        bits += 6
        if bits >= 8:
            bits -= 8
            out.append((acc >> bits) & 0xFF)
            acc &= (1 << bits) - 1 if bits else 0
    return bytes(out)


def decode_ascii85(data: bytes, mapping: dict[int, int]) -> bytes:
    out = bytearray()
    pos = 0
    while pos < len(data):
        chunk = data[pos : pos + 5]
        pos += len(chunk)
        width = len(chunk)
        if width <= 1:
            continue
        digits: list[int] = []
        valid = True
        for ch in chunk:
            value = mapping.get(ch)
            if value is None:
                valid = False
                break
            digits.append(value)
        if not valid:
            continue
        digits.extend([84] * (5 - width))
        value = 0
        for digit in digits:
            value = value * 85 + digit
        value &= 0xFFFFFFFF
        word = value.to_bytes(4, "big")
        out.extend(word[: width - 1])
    return bytes(out)


def restore_cv_order(values: list[bytes]) -> list[bytes]:
    # The source reverses CV[1..4288], then reverses CV[1..3989] and
    # CV[3990..4288]. Reproduce those swaps exactly (Lua arrays are 1-based).
    if len(values) != 4288:
        raise ValueError(f"expected 4288 CV entries, found {len(values)}")
    restored = list(reversed(values))
    restored[0:3989] = reversed(restored[0:3989])
    restored[3989:4288] = reversed(restored[3989:4288])
    return restored


def decode_cv(values: list[bytes], ascii85_map: dict[int, int],
              b64_map: dict[int, int]) -> list[bytes]:
    values = restore_cv_order(values)
    decoded: list[bytes] = []
    for value in values:
        if value.startswith(b"a"):
            decoded.append(decode_ascii85(value[1:], ascii85_map))
        elif value.startswith(b","):
            decoded.append(decode_custom_b64(value[1:], b64_map))
        else:
            decoded.append(value)
    return decoded


def get_sv(values: list[bytes], numeric_index: int) -> bytes:
    slot = numeric_index - 33211
    if slot < 1 or slot > len(values):
        raise ValueError(
            f"sV({numeric_index}) addresses CV[{slot}], outside 1..{len(values)}"
        )
    return values[slot - 1]


def second_stage_decoder(values: list[bytes], source: str):
    alphabet = get_sv(values, 36924)
    if len(alphabet) != 64:
        raise ValueError(f"second-stage base64 alphabet has {len(alphabet)} bytes, expected 64")
    alphabet_map = {ch: i for i, ch in enumerate(alphabet)}

    key_match = re.search(r"local VV,YV do.*?local t=\{(.*?)\}local M=32", source, re.S)
    if not key_match:
        raise ValueError("could not find the 32-byte rolling decode key")
    rolling_key = [int(x) for x in re.findall(r"\d+", key_match.group(1))]
    if len(rolling_key) != 32:
        raise ValueError(f"rolling key has {len(rolling_key)} bytes, expected 32")

    cache: dict[int, bytes] = {}

    def decode(encoded: bytes, key: int) -> bytes:
        if key in cache:
            return cache[key]
        encrypted = decode_custom_b64(encoded, alphabet_map)
        carry = (key * 7 + 145) % 256
        plain = bytearray()
        for i, byte in enumerate(encrypted):
            salt = rolling_key[(i + key) % 32]
            value = (byte - salt - carry) % 256
            plain.append(value)
            carry = value
        result = bytes(plain)
        cache[key] = result
        return result

    return decode


def lua_literal(value: bytes) -> str:
    pieces = ['"']
    for byte in value:
        if byte == 34:
            pieces.append(r'\"')
        elif byte == 92:
            pieces.append(r"\\")
        elif 32 <= byte <= 126:
            pieces.append(chr(byte))
        else:
            pieces.append(f"\\{byte:03d}")
    pieces.append('"')
    return "".join(pieces)


def display(value: bytes) -> str:
    try:
        text = value.decode("utf-8")
    except UnicodeDecodeError:
        return "".join(chr(b) if 32 <= b < 127 else f"\\x{b:02x}" for b in value)
    return text.replace("\\", "\\\\").replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")


def decode_source(source: str):
    original_cv = parse_cv(source)
    ascii85_map = parse_lua_char_map(source, "local Q={", "}local j=CV")
    b64_map = parse_lua_char_map(source, "local J={", "}for o=1,#j")
    cv = decode_cv(original_cv, ascii85_map, b64_map)
    decode_vv = second_stage_decoder(cv, source)

    decoded_by_pair: dict[tuple[int, int], bytes] = {}

    def replace(match: re.Match[str]) -> str:
        table_index = int(match.group(1))
        key = int(match.group(2))
        pair = (table_index, key)
        if pair not in decoded_by_pair:
            decoded_by_pair[pair] = decode_vv(get_sv(cv, table_index), key)
        return lua_literal(decoded_by_pair[pair])

    matched_calls = len(STRING_CALL.findall(source))
    output = STRING_CALL.sub(replace, source)
    if matched_calls == 0:
        raise ValueError("no encoded YV[VV(sV(...), key)] string calls were found")
    if len(decoded_by_pair) != matched_calls:
        raise ValueError(
            f"decoded {len(decoded_by_pair)} unique calls, but found {matched_calls} call sites"
        )
    if len(decoded_by_pair) < 4000:
        raise ValueError(
            f"only {len(decoded_by_pair)} references decoded; expected at least 4000"
        )
    if output == source:
        raise ValueError("decoder produced unchanged output; refusing false success")
    return cv, decoded_by_pair, output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--strings", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    source_bytes = args.input.read_bytes()
    source = source_bytes.decode("latin-1")
    cv, decoded, output = decode_source(source)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(output.encode("latin-1"))

    with args.strings.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(["cv_index", "rolling_key", "decoded_bytes", "decoded_string"])
        for (index, key), value in sorted(decoded.items()):
            writer.writerow([index, key, len(value), display(value)])

    api_terms = [
        "GetChildren", "GetDescendants", "GetService", "FindFirstChild",
        "FindFirstChildOfClass", "FindFirstChildWhichIsA", "GetPlayers",
        "GetPartBoundsInBox", "GetPartBoundsInRadius", "GetPartsInPart",
        "GetTouchingParts", "GetTagged", "GetAttribute", "GetAttributes",
        "RunService", "Heartbeat", "RenderStepped", "Stepped",
        "DescendantAdded", "DescendantRemoving", "ChildAdded", "ChildRemoved",
        "Touched", "TouchEnded", "Connect", "Disconnect",
        "FireServer", "InvokeServer", "FireClient", "InvokeClient",
        "task.spawn", "task.delay", "task.defer", "task.wait",
        "while", "repeat", "for ",
    ]
    counts = {
        term: len(re.findall(re.escape(term), output, flags=re.IGNORECASE))
        for term in api_terms
    }
    report = {
        "source_bytes": len(source_bytes),
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "cv_entries": len(cv),
        "decoded_string_references": len(decoded),
        "unique_decoded_values": len(set(decoded.values())),
        "minimum_reference_guard": 4000,
        "output_bytes": len(output.encode("latin-1")),
        "output_sha256": hashlib.sha256(output.encode("latin-1")).hexdigest(),
        "api_and_loop_token_counts": counts,
    }
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
