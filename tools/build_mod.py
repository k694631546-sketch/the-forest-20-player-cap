#!/usr/bin/env python3
"""Build a ModAPI v2 compliant .mod package for The Forest (Forest20Cap).

Pipeline:
  1. Compile C# sources with Roslyn against .NET 2.0 mscorlib + UnityEngine.dll
     + compile-time stubs -> Mono 2.0 PE DLL (v2.0.50727, no PE remap needed).
  2. Inspect the DLL with Mono.Cecil and emit the ModAPI XML header with exact
     CheckSum values (MD5 of MethodDefinition.FullName + IL instruction strings).
  3. GZip(UTF8(XML header + CRLF + Base64(DLL))) -> <UniqueId>.mod.
  4. Verify the produced package by re-parsing it like ModAPI does.

Usage:
  python tools/build_mod.py [--compatible 1.11b] [--out dist]
"""

import argparse
import base64
import gzip
import hashlib
import json
import os
import shutil
import struct
import sys
import urllib.request
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
LIBS = TOOLS / "libs"
ROSLYN = LIBS / "roslyn"
BUILD = ROOT / "build"
DIST = ROOT / "dist"

MODAPI_RAW = "https://raw.githubusercontent.com/FluffyFishGames/ModAPI/master/libs/"
NUGET = "https://api.nuget.org/v3-flatcontainer/"

DEPS = {
    "Mono.Cecil.dll": MODAPI_RAW + "Mono.Cecil.dll",
    "UnityEngine.dll": MODAPI_RAW + "UnityEngine.dll",
}
ROSLYN_DEPS = {
    "Microsoft.CodeAnalysis.dll": (
        NUGET + "microsoft.codeanalysis.common/4.8.0/microsoft.codeanalysis.common.4.8.0.nupkg",
        "lib/net6.0/Microsoft.CodeAnalysis.dll",
    ),
    "Microsoft.CodeAnalysis.CSharp.dll": (
        NUGET + "microsoft.codeanalysis.csharp/4.8.0/microsoft.codeanalysis.csharp.4.8.0.nupkg",
        "lib/net6.0/Microsoft.CodeAnalysis.CSharp.dll",
    ),
}


def log(msg):
    print("[build]", msg, flush=True)


def ensure_deps():
    LIBS.mkdir(parents=True, exist_ok=True)
    ROSLYN.mkdir(parents=True, exist_ok=True)
    for name, url in DEPS.items():
        target = LIBS / name
        if not target.is_file() or target.stat().st_size < 1024:
            log("downloading " + name)
            urllib.request.urlretrieve(url, target)
    for name, (url, inner) in ROSLYN_DEPS.items():
        target = ROSLYN / name
        if not target.is_file() or target.stat().st_size < 1024:
            log("downloading " + name)
            tmp = BUILD / (name + ".nupkg")
            BUILD.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(url, tmp)
            with zipfile.ZipFile(tmp) as zf:
                with zf.open(inner) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
            tmp.unlink(missing_ok=True)


def init_clr():
    from pythonnet import load
    load("coreclr")
    import clr
    import System
    from System import Array
    clr.AddReference(str(ROSLYN / "Microsoft.CodeAnalysis.dll"))
    clr.AddReference(str(ROSLYN / "Microsoft.CodeAnalysis.CSharp.dll"))
    clr.AddReference(str(LIBS / "Mono.Cecil.dll"))
    import Microsoft.CodeAnalysis as mca
    import Microsoft.CodeAnalysis.CSharp as csharp
    return System, Array, mca, csharp


def compile_assembly(System, Array, mca, csharp, assembly_name, sources, refs, out_path):
    MetadataReference = mca.MetadataReference
    SyntaxTree = mca.SyntaxTree
    OutputKind = mca.OutputKind
    OptimizationLevel = mca.OptimizationLevel
    Platform = mca.Platform
    trees = [
        csharp.CSharpSyntaxTree.ParseText(
            Path(p).read_text(encoding="utf-8"),
            csharp.CSharpParseOptions(csharp.LanguageVersion.CSharp5),
        )
        for p in sources
    ]
    references = [MetadataReference.CreateFromFile(str(r)) for r in refs]
    options = csharp.CSharpCompilationOptions(
        OutputKind.DynamicallyLinkedLibrary,
        optimization_level=OptimizationLevel.Release,
        platform=Platform.AnyCpu,
        deterministic=True,
    )
    compilation = csharp.CSharpCompilation.Create(
        assembly_name,
        Array[SyntaxTree](trees),
        Array[MetadataReference](references),
        options,
    )
    ms = System.IO.MemoryStream()
    result = compilation.Emit(ms)
    errors = [str(d) for d in result.Diagnostics if str(d.Severity) == "Error"]
    if not result.Success:
        raise RuntimeError("C# compilation failed:\n" + "\n".join(errors))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(bytes(ms.ToArray()))
    log("compiled %s (%d bytes, 0 errors)" % (out_path.name, out_path.stat().st_size))
    for d in result.Diagnostics:
        if str(d.Severity) == "Warning":
            log("warning: " + str(d))


def method_checksum(method):
    data = str(method.FullName) + "|"
    for ins in method.Body.Instructions:
        data += str(ins) + "|"
    return hashlib.md5(data.encode("utf-8")).hexdigest()


def field_checksum(field):
    return hashlib.md5((str(field.FullName) + "|").encode("utf-8")).hexdigest()


def class_checksum(type_def):
    data = str(type_def.FullName) + "|"
    for method in type_def.Methods:
        data += str(method.FullName) + "|"
    return hashlib.md5(data.encode("utf-8")).hexdigest()


def xml_escape(text):
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def xml_attrs(attrs):
    return " ".join('%s="%s"' % (k, xml_escape(str(v))) for k, v in attrs.items())


def build_header_xml(meta, entries):
    lines = ['<Mod ID="%s">' % xml_escape(meta["id"])]
    lines.append("  <Compatible>%s</Compatible>" % xml_escape(meta["compatible"]))
    lines.append("  <Version>%s</Version>" % xml_escape(meta["version"]))
    for tag, key in (("Name", "name"), ("Description", "description")):
        lines.append("  <%s>" % tag)
        for lang, value in meta[key].items():
            lines.append("    <%s>%s</%s>" % (lang, xml_escape(value), lang))
        lines.append("  </%s>" % tag)
    for entry in entries:
        lines.append("  <%s %s />" % (entry["tag"], xml_attrs(entry["attrs"])))
    lines.append("</Mod>")
    return "\r\n".join(lines)


def hash_bytes(meta, entries):
    b = bytearray()
    b += meta["id"].encode("utf-8")
    b += meta["version"].encode("utf-8")
    for lang, value in meta["name"].items():
        b += lang.encode("utf-8") + value.encode("utf-8")
    b += meta["compatible"].encode("utf-8")
    for lang, value in meta["description"].items():
        b += lang.encode("utf-8") + value.encode("utf-8")

    # Order matches ModAPI Mod.Header.GetHashBytes()
    for tag, fields in (
        ("AddMethod", ("AssemblyName", "TypeName", "ReturnType", "Path", "MethodName", "CheckSum")),
        ("AddField", ("AssemblyName", "TypeName", "FieldType", "FieldName", "Path", "CheckSum")),
        ("AddClass", ("TypeName", "CheckSum")),
        ("InjectInto", ("AssemblyName", "TypeName", "MethodName", "Path", "CheckSum")),
    ):
        for entry in entries:
            if entry["tag"] != tag:
                continue
            for key in fields:
                b += str(entry["attrs"][key]).encode("utf-8")
            if tag == "InjectInto":
                b += struct.pack("<i", int(entry["attrs"]["Priority"]))

    return bytes(b)


def generate_entries(module, stub_module):
    base_type_name = "CoopSteamNGUI"
    base_methods = set()
    stub_type = stub_module.GetType(base_type_name)
    for m in stub_type.Methods:
        base_methods.add((str(m.Name), m.Parameters.Count))

    add_methods, add_fields, add_classes, inject_intos = [], [], [], []
    for type_def in module.Types:
        if str(type_def.FullName) == "<Module>":
            continue
        base = type_def.BaseType
        if base is not None and str(base.FullName) == base_type_name:
            for field in type_def.Fields:
                if field.IsLiteral:
                    # compile-time constants are inlined into IL; no runtime field needed
                    continue
                add_fields.append({
                    "tag": "AddField",
                    "attrs": {
                        "AssemblyName": "Assembly-CSharp",
                        "TypeName": base_type_name,
                        "FieldType": str(field.FieldType.FullName),
                        "FieldName": str(field.Name),
                        "Path": str(field.FullName),
                        "CheckSum": field_checksum(field),
                    },
                })
            for method in type_def.Methods:
                checksum = method_checksum(method)
                is_inject = (
                    (method.IsVirtual or method.IsStatic or method.IsConstructor)
                    and (str(method.Name), method.Parameters.Count) in base_methods
                )
                if is_inject:
                    inject_intos.append({
                        "tag": "InjectInto",
                        "attrs": {
                            "AssemblyName": "Assembly-CSharp",
                            "TypeName": base_type_name,
                            "MethodName": str(method.Name),
                            "Path": str(method.FullName),
                            "Priority": "0",
                            "CheckSum": checksum,
                        },
                    })
                else:
                    add_methods.append({
                        "tag": "AddMethod",
                        "attrs": {
                            "AssemblyName": "Assembly-CSharp",
                            "TypeName": base_type_name,
                            "MethodName": str(method.Name),
                            "ReturnType": str(method.ReturnType.FullName),
                            "Path": str(method.FullName),
                            "CheckSum": checksum,
                        },
                    })
        else:
            add_classes.append({
                "tag": "AddClass",
                "attrs": {
                    "TypeName": str(type_def.FullName),
                    "CheckSum": class_checksum(type_def),
                },
            })
    return add_methods + add_fields + add_classes + inject_intos


def verify_mod(mod_path, module, meta, entries):
    raw = gzip.decompress(mod_path.read_bytes()).decode("utf-8")
    lines = raw.split("\n")
    header = ""
    header_size = 0
    for line in lines:
        header += line + "\n"
        header_size += len(line) + 1
        if line.rstrip("\r ").endswith("</Mod>"):
            break
    else:
        raise RuntimeError("ModAPI header terminator </Mod> not found")

    root = ET.fromstring(header)
    assert root.attrib["ID"] == meta["id"]
    assert root.find("Compatible").text == meta["compatible"]
    assert root.find("Version").text == meta["version"]

    xml_entries = []
    for tag in ("AddMethod", "AddField", "AddClass", "InjectInto"):
        xml_entries += [{"tag": tag, "attrs": dict(el.attrib)} for el in root.findall(tag)]
    assert len(xml_entries) == len(entries), "entry count mismatch"
    for got, expected in zip(xml_entries, entries):
        assert got["attrs"] == expected["attrs"], "entry mismatch: %s" % got

    dll_b64 = raw[header_size:].strip()
    dll_bytes = base64.b64decode(dll_b64)
    assert dll_bytes == module_path_bytes(module), "embedded DLL does not match compiled output"
    assert b"v2.0.50727" in dll_bytes and b"v4.0.30319" not in dll_bytes, "DLL is not Mono 2.0"

    unique_id = "%s-%s-%s" % (
        meta["id"],
        meta["version"],
        hashlib.md5(hash_bytes(meta, xml_entries)).hexdigest(),
    )
    assert mod_path.name == unique_id + ".mod", "filename does not match UniqueId"
    assert mod_path.stat().st_size < 2_000_000_000, "mod exceeds max size"
    log("verified %s: %d header entries, %d DLL bytes, gzip %d bytes" % (
        mod_path.name, len(xml_entries), len(dll_bytes), mod_path.stat().st_size))
    return unique_id


def module_path_bytes(module):
    return Path(module.FileName).read_bytes()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compatible", default=None, help="override Compatible game version")
    parser.add_argument("--out", default=str(DIST), help="output folder")
    parser.add_argument("--variant-suffix", default="", help="suffix for subfolder naming")
    args = parser.parse_args()

    BUILD.mkdir(parents=True, exist_ok=True)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    ensure_deps()
    System, Array, mca, csharp = init_clr()
    from Mono.Cecil import ModuleDefinition

    meta = json.loads((ROOT / "config" / "modinfo.json").read_text(encoding="utf-8"))
    if args.compatible:
        meta["compatible"] = args.compatible

    mscorlib = Path(r"C:\Windows\Microsoft.NET\Framework\v2.0.50727\mscorlib.dll")
    if not mscorlib.is_file():
        raise RuntimeError(".NET Framework 2.0 mscorlib.dll not found at " + str(mscorlib))

    stub_dll = BUILD / "stub" / "Assembly-CSharp.dll"
    mod_dll = BUILD / (meta["assemblyName"] + ".dll")

    compile_assembly(
        System, Array, mca, csharp, "Assembly-CSharp",
        [TOOLS / "stubs" / "Assembly-CSharp.cs"],
        [mscorlib, LIBS / "UnityEngine.dll"],
        stub_dll,
    )
    compile_assembly(
        System, Array, mca, csharp, meta["assemblyName"],
        sorted((ROOT / "src" / "Forest20Coop").glob("*.cs")),
        [mscorlib, LIBS / "UnityEngine.dll", stub_dll],
        mod_dll,
    )

    stub_module = ModuleDefinition.ReadModule(str(stub_dll))
    module = ModuleDefinition.ReadModule(str(mod_dll))
    entries = generate_entries(module, stub_module)
    header = build_header_xml(meta, entries)
    payload = header + "\r\n" + base64.b64encode(mod_dll.read_bytes()).decode("ascii")
    unique_id = "%s-%s-%s" % (
        meta["id"], meta["version"],
        hashlib.md5(hash_bytes(meta, entries)).hexdigest(),
    )
    mod_path = out_dir / (unique_id + ".mod")
    mod_path.write_bytes(gzip.compress(payload.encode("utf-8"), compresslevel=9, mtime=0))

    verify_mod(mod_path, module, meta, entries)

    manifest = {
        "id": meta["id"],
        "version": meta["version"],
        "compatible": meta["compatible"],
        "uniqueId": unique_id,
        "file": mod_path.name,
        "sha256": hashlib.sha256(mod_path.read_bytes()).hexdigest(),
        "size": mod_path.stat().st_size,
        "dllSha256": hashlib.sha256(mod_dll.read_bytes()).hexdigest(),
        "entries": [{"tag": e["tag"], "attrs": e["attrs"]} for e in entries],
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log("manifest written to " + str(out_dir / "manifest.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
