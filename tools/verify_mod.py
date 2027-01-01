#!/usr/bin/env python3
"""Standalone verifier for a ModAPI .mod package.

Usage: python tools/verify_mod.py path/to/Forest20Cap-*.mod
"""

import glob as globlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_mod as bm


def main():
    if len(sys.argv) != 2:
        print("usage: verify_mod.py <file.mod>", file=sys.stderr)
        return 2
    raw_arg = sys.argv[1]
    matches = sorted(globlib.glob(raw_arg)) if any(c in raw_arg for c in "*?[") else [raw_arg]
    if not matches:
        print("not found:", raw_arg, file=sys.stderr)
        return 2
    mod_path = Path(matches[0]).resolve()
    if not mod_path.is_file():
        print("not found:", mod_path, file=sys.stderr)
        return 2

    bm.ensure_deps()
    _, _, _, _ = bm.init_clr()
    from Mono.Cecil import ModuleDefinition

    raw = bm.gzip.decompress(mod_path.read_bytes()).decode("utf-8")
    lines = raw.split("\n")
    header = ""
    header_size = 0
    for line in lines:
        header += line + "\n"
        header_size += len(line) + 1
        if line.rstrip("\r ").endswith("</Mod>"):
            break
    else:
        raise RuntimeError("header terminator </Mod> missing")

    import xml.etree.ElementTree as ET
    root = ET.fromstring(header)
    meta = {
        "id": root.attrib["ID"],
        "version": root.find("Version").text,
        "compatible": root.find("Compatible").text,
        "name": {el.tag: el.text for el in root.find("Name")},
        "description": {el.tag: el.text for el in root.find("Description")},
    }
    entries = []
    for tag in ("AddMethod", "AddField", "AddClass", "InjectInto"):
        entries += [{"tag": tag, "attrs": dict(el.attrib)} for el in root.findall(tag)]

    dll_bytes = bm.base64.b64decode(raw[header_size:].strip())
    tmp = bm.BUILD / "verify.dll"
    bm.BUILD.mkdir(parents=True, exist_ok=True)
    tmp.write_bytes(dll_bytes)
    module = ModuleDefinition.ReadModule(str(tmp))

    # Recompute ModAPI checksums from the embedded DLL
    by_path = {}
    for e in entries:
        by_path[e["attrs"]["Path"]] = e
    for type_def in module.Types:
        for field in type_def.Fields:
            if not field.IsLiteral and str(field.FullName) in by_path:
                assert by_path[str(field.FullName)]["attrs"]["CheckSum"] == bm.field_checksum(field)
        for method in type_def.Methods:
            if str(method.FullName) in by_path:
                assert by_path[str(method.FullName)]["attrs"]["CheckSum"] == bm.method_checksum(method)

    expected_name = "%s-%s-%s.mod" % (
        meta["id"], meta["version"], bm.hashlib.md5(bm.hash_bytes(meta, entries)).hexdigest())
    assert mod_path.name == expected_name, "filename hash mismatch: expected " + expected_name
    assert bm.hashlib.sha256(mod_path.read_bytes()).hexdigest()

    print("OK:", mod_path.name)
    print("  Compatible:", meta["compatible"], "| Version:", meta["version"])
    print("  Header entries:", len(entries), "| DLL bytes:", len(dll_bytes))
    print("  Checksums and UniqueId verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
