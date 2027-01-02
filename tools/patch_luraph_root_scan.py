#!/usr/bin/env python3
"""Patch the pinned Luraph v14.8 deobfuscator with safe diagnostics only.

All edits apply to the disposable Actions checkout, never to the protected Lua
input. The patch keeps the primary root first, adds nested frame IDs as
fallbacks, and reports why alternates/VM numeric loops remain unresolved.
"""
from __future__ import annotations

import argparse
from pathlib import Path

OLD_ROOTS = "    return ranked\n\n\ndef _trace_root_hint"
NEW_ROOTS = """    # Keep nested instrumented frames as diagnostic alternate roots too.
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

ROOT_ANCHOR = """            candidates, current_root = _dump_root_candidates(ppath)
            if (base_score >= 24 or probe_only) and len(candidates) > 1:
"""
ROOT_REPLACEMENT = """            candidates, current_root = _dump_root_candidates(ppath)
            if os.environ.get("DEVIRT_DEBUG"):
                try:
                    dump_size = Path(ppath).stat().st_size
                except OSError:
                    dump_size = -1
                print("[*] alternate-root state: candidates=%r current=%r dump_bytes=%d"
                      % (candidates, current_root, dump_size), file=sys.stderr)
            if (base_score >= 24 or probe_only) and len(candidates) > 1:
"""

SKIP_ANCHOR = """                    if pid == current_root or tried >= scan_limit:
                        continue
                    tried += 1
                    if not _set_dump_root(ppath, pid):
                        continue
"""
SKIP_REPLACEMENT = """                    if pid == current_root:
                        if os.environ.get("DEVIRT_DEBUG"):
                            print("[*]   alternate root #%d is current; skipped" % pid, file=sys.stderr)
                        continue
                    if tried >= scan_limit:
                        break
                    tried += 1
                    if not _set_dump_root(ppath, pid):
                        if os.environ.get("DEVIRT_DEBUG"):
                            print("[*]   alternate root #%d could not be selected from dump %s"
                                  % (pid, ppath), file=sys.stderr)
                        continue
"""
 
LAZY_ROOT_ANCHOR = """                if best[0] < base_score:
                    print("[*] selected alternate payload root #%s (score %d -> %d)"
                          % (chosen_root, base_score, best[0]), file=sys.stderr)

            new = reqs - requested
"""
LAZY_ROOT_REPLACEMENT = """                if best[0] < base_score:
                    print("[*] selected alternate payload root #%s (score %d -> %d)"
                          % (chosen_root, base_score, best[0]), file=sys.stderr)

            if os.environ.get("DEVIRT_LAZY_ROOT_PROBE"):
                # Lazy-table mtf closures are distinct from the VM runtime
                # helper that produced the symbolic loop bounds. Probe them
                # independently and save their lift separately; never let a
                # decoder/helper root replace the selected script root.
                _, selected_root = _dump_root_candidates(ppath)
                try:
                    dump_data = _json_loads_loose(Path(ppath).read_text(
                        encoding="utf-8", errors="replace"))
                    lazy_roots = []
                    pid_map = dump_data.get("pid_of_table", {})
                    proto_map = dump_data.get("protos", {})
                    for table in dump_data.get("tables", {}).values():
                        mtf = table.get("mtf") or {}
                        pf = mtf.get("pf") or {}
                        tid = pf.get("t")
                        pid = pid_map.get(str(tid)) if tid is not None else None
                        try:
                            pid = int(pid) if pid is not None else None
                        except (TypeError, ValueError):
                            pid = None
                        if pid is not None and str(pid) in proto_map and pid not in lazy_roots:
                            lazy_roots.append(pid)
                    for pid in lazy_roots[:2]:
                        if pid == selected_root:
                            continue
                        if not _set_dump_root(ppath, pid):
                            print("[*] lazy decoder root #%d unavailable" % pid, file=sys.stderr)
                            continue
                        at0 = time.time()
                        try:
                            ltext, lstats, lreqs, lbufs = devirt.run_big_stack(
                                devirt.lift_program, job.source_path, ppath, chunk_paths, None)
                            lraw = ltext or ""
                            lclean = _strip_v14_probe_suite(lraw)
                            if lclean.strip():
                                ltext = lclean
                            out_path = Path(dpath).with_name("lazy-root-proto-%d.luau" % pid)
                            if ltext:
                                out_path.write_text(ltext, encoding="utf-8")
                            print("[*] lazy decoder root #%d: %d bytes, %d function(s), %d unlifted block(s), %d new request(s), saved=%s (%.1fs)"
                                  % (pid, len(ltext or ""), lstats.get("functions", 0),
                                     lstats.get("errors", 0), len(lreqs - requested),
                                     str(out_path) if ltext else "no-source", time.time() - at0),
                                  file=sys.stderr)
                        except Exception as ex:
                            print("[*] lazy decoder root #%d rejected: %s" % (pid, ex), file=sys.stderr)
                except Exception as ex:
                    print("[*] lazy decoder root probe unavailable: %s" % ex, file=sys.stderr)
                finally:
                    if selected_root is not None:
                        _set_dump_root(ppath, selected_root)

            new = reqs - requested
"""

SYM_OLD = '                raise Unsupported("numeric for with symbolic bounds")'
SYM_NEW = '''                def short_bound(value):
                    text = repr(value)
                    return text if len(text) <= 180 else text[:177] + "..."

                def collect_temp_refs(value, found, depth=0):
                    if depth > 16:
                        return
                    if isinstance(value, TempVal):
                        found[(value.t, value.i)] = value
                    elif isinstance(value, Expr):
                        for child in value.__dict__.values():
                            collect_temp_refs(child, found, depth + 1)
                    elif isinstance(value, (list, tuple)):
                        for child in value:
                            collect_temp_refs(child, found, depth + 1)

                def describe_call(statement):
                    fn = statement.fn
                    opaque = getattr(fn, "fn", None)
                    if opaque is not None and hasattr(opaque, "lfid"):
                        fn_desc = "global=%s opaque_lfid=%s pf_tid=%s has_node=%s" % (
                            getattr(fn, "name", type(fn).__name__),
                            getattr(opaque, "lfid", None),
                            getattr(opaque, "pf_tid", None),
                            getattr(opaque, "node", None) is not None,
                        )
                    else:
                        fn_desc = repr(fn)
                    args_obj = getattr(statement, "args", None)
                    arg_items = getattr(args_obj, "items", ())
                    arg_tail = getattr(args_obj, "tail", None)
                    args_text = ", ".join(repr(item) for item in arg_items)
                    if arg_tail is not None:
                        tail_t = getattr(arg_tail, "t", None)
                        tail_start = getattr(arg_tail, "start", None)
                        tail_desc = "%s(t=%r,start=%r)" % (type(arg_tail).__name__, tail_t, tail_start)
                        args_text += (", " if args_text else "") + "tail=" + tail_desc
                        if tail_t is not None:
                            for prior in reversed(self.L.out):
                                if getattr(prior, "t", None) == tail_t and hasattr(prior, "fn"):
                                    args_text += "; tail-producer=" + describe_call_shallow(prior)
                                    break
                    return "%s(%s)" % (fn_desc, args_text)

                def describe_call_shallow(statement):
                    fn = statement.fn
                    opaque = getattr(fn, "fn", None)
                    if opaque is not None and hasattr(opaque, "lfid"):
                        return "global=%s opaque_lfid=%s pf_tid=%s has_node=%s" % (
                            getattr(fn, "name", type(fn).__name__),
                            getattr(opaque, "lfid", None),
                            getattr(opaque, "pf_tid", None),
                            getattr(opaque, "node", None) is not None,
                        )
                    return repr(fn)

                details = []
                temp_refs = {}
                collect_temp_refs(b, temp_refs)
                for key, ref in temp_refs.items():
                    producer = None
                    for statement in reversed(self.L.out):
                        if getattr(statement, "t", None) == ref.t and hasattr(statement, "fn"):
                            producer = statement
                            break
                    if producer is None:
                        details.append("producer[%s]=not-present-in-current-output" % (ref.t,))
                    else:
                        details.append("producer[%s]=%s" % (ref.t, describe_call(producer)))
                suffix = ("; " + "; ".join(details)) if details else ""
                raise Unsupported("numeric for with symbolic bounds: from=%s; to=%s; step=%s%s"
                                  % (short_bound(a), short_bound(b), short_bound(c), suffix))'''


def replace_once(source: str, old: str, new: str, label: str) -> str:
    if new in source:
        return source
    if source.count(old) != 1:
        raise SystemExit(f"Expected one exact {label} patch anchor; refusing an ambiguous patch.")
    return source.replace(old, new, 1)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", required=True, type=Path)
    parser.add_argument("--luasym", required=True, type=Path)
    parser.add_argument("--envlog", required=True, type=Path)
    args = parser.parse_args()

    driver = args.driver.read_text(encoding="utf-8")
    driver = replace_once(driver, OLD_ROOTS, NEW_ROOTS, "nested-root ranking")
    driver = replace_once(driver, ROOT_ANCHOR, ROOT_REPLACEMENT, "root diagnostics")
    driver = replace_once(driver, SKIP_ANCHOR, SKIP_REPLACEMENT, "root skip diagnostics")
    driver = replace_once(driver, LAZY_ROOT_ANCHOR, LAZY_ROOT_REPLACEMENT, "lazy decoder root probe")

    # Upstream _set_dump_root() passes the two-character string "\\n" as
    # Path.write_text(newline=...), which is not an allowed newline value.
    # It catches that ValueError and silently reports that no alternate root
    # can be selected. Omit the optional newline argument (default=None).
    lines = driver.splitlines()
    write_hits = [i for i, line in enumerate(lines)
                  if "Path(ppath).write_text(json.dumps(data" in line]
    if len(write_hits) != 1:
        raise SystemExit("Expected one _set_dump_root write_text call; refusing ambiguous fix.")
    wi = write_hits[0]
    if "newline=" in lines[wi]:
        lines[wi] = '        Path(ppath).write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")'
    elif "encoding=\"utf-8\")" not in lines[wi]:
        raise SystemExit("Unexpected _set_dump_root write_text form; refusing patch.")
    driver = "\n".join(lines) + "\n"

    compile(driver, str(args.driver), "exec")
    args.driver.write_text(driver, encoding="utf-8", newline="\n")

    luasym = args.luasym.read_text(encoding="utf-8")
    luasym = replace_once(luasym, SYM_OLD, SYM_NEW, "symbolic numeric-for diagnostics")
    compile(luasym, str(args.luasym), "exec")
    args.luasym.write_text(luasym, encoding="utf-8", newline="\n")

    # Capture the complete source argument for short intercepted loadstring calls.
    # The stock harness logs only the first 200 characters; that hid the observed
    # 2,438-byte secondary chunk.
    envlog = args.envlog.read_text(encoding="utf-8")
    old_loadstring = 'comment("loadstring() of " .. #src .. " bytes: " .. quote(R.sub(src, 1, 200)))'
    new_loadstring = 'comment("loadstring() of " .. #src .. " bytes: " .. quote(#src <= 16384 and src or R.sub(src, 1, 200)))'
    lines = envlog.splitlines()
    hits = [i for i, line in enumerate(lines) if old_loadstring in line or new_loadstring in line]
    if len(hits) != 1:
        raise SystemExit("Expected one short-loadstring logging call; refusing ambiguous patch.")
    li = hits[0]
    if old_loadstring in lines[li]:
        lines[li] = lines[li].replace(old_loadstring, new_loadstring, 1)
    envlog = "\n".join(lines) + "\n"

    # For this exact short wrapper only, log the function identity passed to
    # the compiled factory. Do not call/capture that function or inspect its
    # upvalues; only read its debug source/name metadata.
    hook_old = '\tR.setfenv(f, ENV)\n\tcomment("loadstring() of "'
    hook_new = '''\tR.setfenv(f, ENV)
    if R.type(src) == "string" and #src == 2438 then
        local original = f
        f = function(...)
            local parts = {}
            local argc = R.select("#", ...)
            for i = 1, argc do
                local value = R.select(i, ...)
                local kind = R.type(value)
                if kind == "function" then
                    local ok, source, line, name = R.pcall(debug.info, value, "sln")
                    parts[i] = R.fmt("arg%d=function fid=%s source=%s line=%s name=%s",
                        i, R.tostring(FUNCS[value]), R.tostring(source),
                        R.tostring(line), R.tostring(name))
                elseif isP(value) then
                    local info = INFO[value]
                    parts[i] = R.fmt("arg%d=proxy kind=%s name=%s hint=%s",
                        i, R.tostring(info.kind), R.tostring(info.name), R.tostring(info.hint))
                else
                    parts[i] = R.fmt("arg%d=%s", i, kind)
                end
            end
            comment("loadstring#2438 factory called argc=" .. argc .. ": " .. R.concat(parts, ", "))
            return original(...)
        end
    end
\tcomment("loadstring() of "'''
    envlog = replace_once(envlog, hook_old, hook_new, "short-loadstring factory argument probe")

    # Record source metadata for the unnamed VM/runtime closures clustered
    # around the SharedFn IDs seen in the captured __venv2 table. Metadata only:
    # never call these closures and never inspect their upvalues.
    # Record source metadata for the unnamed VM/runtime closures clustered
    # around the SharedFn IDs seen in the captured __venv2 table. Metadata only:
    # never call these closures and never inspect their upvalues.
    lines = envlog.splitlines()
    matches = []
    for i in range(len(lines) - 3):
        if (lines[i].strip() == "if CFG.lf_debug then"
                and lines[i + 1].strip() == 'local na, va = debug.info(v, "a")'
                and lines[i + 2].strip() == 'R.print("LFDBG", fids[v], debug.info(v, "l"), na, va, debug.info(v, "n"))'
                and lines[i + 3].strip() == "end"):
            matches.append(i)
    if len(matches) != 1:
        raise SystemExit("Expected one LFDBG serializer block; found %d" % len(matches))
    i = matches[0]
    indent = lines[i][:len(lines[i]) - len(lines[i].lstrip())]
    lines[i:i + 4] = [
        indent + "if CFG.lf_debug or (fids[v] >= 150 and fids[v] <= 160) then",
        indent + "\tlocal na, va = debug.info(v, \"a\")",
        indent + "\tlocal source, line, name = debug.info(v, \"sln\")",
        indent + "\tR.print(\"LFDBG\", fids[v], source, line, name, na, va)",
        indent + "end",
    ]
    envlog = "\n".join(lines) + "\n"
    args.envlog.write_text(envlog, encoding="utf-8", newline="\n")

    print("Patched nested-root, symbolic-loop, and short-loadstring diagnostics.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
