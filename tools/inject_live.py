#!/usr/bin/env python3
"""Inject Forest20Cap directly into an installed The Forest Assembly-CSharp.dll.

This reproduces ModAPI v2's AddField / AddMethod / InjectInto IL transformation
using Mono.Cecil, so the mod also works in a ModAPI v1 (BaseModLib) environment
without replacing the user's existing mod setup.

Usage:
    python tools/inject_live.py --game "E:/steam/steamapps/common/The Forest"
    python tools/inject_live.py --game "..." --restore backup/Assembly-CSharp.dll
"""

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CECIL = ROOT / "tools" / "libs" / "Mono.Cecil.dll"
MOD_DLL = ROOT / "build" / "Forest20Cap.dll"
TARGET = "TheForest_Data/Managed/Assembly-CSharp.dll"
MARKER = "Forest20Cap.Injected"

FIELDS = []
HELPER_METHODS = ["ExpandPlayerCountOptions"]
ADDED_METHODS = list(HELPER_METHODS)
INJECT_METHODS = ["Awake", "GetHostPlayersMax"]


def init_cecil():
    from pythonnet import load
    load("coreclr")
    import clr
    clr.AddReference(str(CECIL))
    import Mono.Cecil as Cecil
    from Mono.Cecil import ModuleDefinition, MethodDefinition, FieldDefinition
    from Mono.Cecil.Cil import Instruction, VariableDefinition, ExceptionHandler, ExceptionHandlerType
    return Cecil


def cecil_types():
    init_cecil()
    from Mono.Cecil import (AssemblyDefinition, ModuleDefinition, MethodDefinition,
                            FieldDefinition, TypeDefinition, MethodReference,
                            FieldReference, TypeReference, FieldAttributes,
                            MethodAttributes, ParameterDefinition, CustomAttribute,
                            DefaultAssemblyResolver, ReaderParameters)
    from Mono.Cecil.Cil import (Instruction, VariableDefinition,
                                ExceptionHandler, ExceptionHandlerType, OpCodes)
    from types import SimpleNamespace
    return SimpleNamespace(**locals())


def find_type(module, full_name):
    for t in module.Types:
        if t.FullName == full_name:
            return t
        if full_name.startswith(t.FullName + "/"):
            sub = find_nested(t, full_name[len(t.FullName) + 1:])
            if sub is not None:
                return sub
    return None


def find_nested(parent, name):
    for n in parent.NestedTypes:
        if n.FullName == parent.FullName + "/" + name:
            return n
        r = find_nested(n, name)
        if r is not None:
            return r
    return None


def find_method(ctype, name):
    for m in ctype.Methods:
        if m.Name == name:
            return m
    return None


def find_field(ctype, name):
    for f in ctype.Fields:
        if f.Name == name:
            return f
    return None


def make_mapper(C, host, host_type, src_mod, added, renamed):
    """Build a reference mapper from the mod module into the game module."""
    host_name = host.Assembly.Name.Name

    def map_type(tr):
        full = tr.FullName
        if full in ("Forest20Cap.CoopLobby", "CoopSteamNGUI"):
            return host_type
        scope = getattr(tr, "Scope", None)
        if scope is not None and getattr(scope, "Name", "") == host_name:
            local = find_type(host, full)
            if local is not None:
                return local
        return host.ImportReference(tr)

    def map_method(mr):
        decl = mr.DeclaringType.FullName
        if decl in ("Forest20Cap.CoopLobby", "CoopSteamNGUI"):
            key = (decl, mr.Name, mr.FullName)
            if key in added:
                return added[key]
            target = None
            if decl == "Forest20Cap.CoopLobby":
                target = find_method(host_type, mr.Name)
                if target is None and mr.Name == "Awake":
                    target = renamed.get("Awake")
            elif decl == "CoopSteamNGUI":
                target = find_method(host_type, mr.Name) or renamed.get(mr.Name)
            if target is None:
                raise RuntimeError("cannot map method " + mr.FullName)
            return target
        return host.ImportReference(mr)

    def map_field(fr):
        decl = fr.DeclaringType.FullName
        if decl in ("Forest20Cap.CoopLobby", "CoopSteamNGUI"):
            target = find_field(host_type, fr.Name)
            if target is None:
                raise RuntimeError("cannot map field " + fr.FullName)
            return target
        return host.ImportReference(fr)

    return map_type, map_method, map_field


def copy_method(C, host, src, new_name, attributes, map_type, map_method, map_field,
                overrides=None):
    """Mirror MonoHelper.CopyMethod + IL operand remapping."""
    m = C.MethodDefinition(new_name, attributes, map_type(src.ReturnType))
    for p in src.Parameters:
        m.Parameters.Add(C.ParameterDefinition(p.Name, p.Attributes, map_type(p.ParameterType)))
    body = src.Body
    if body is not None:
        m.Body.InitLocals = body.InitLocals
        m.Body.MaxStackSize = body.MaxStackSize
        var_map = {}
        for v in body.Variables:
            nv = C.VariableDefinition(map_type(v.VariableType))
            m.Body.Variables.Add(nv)
            var_map[v] = nv
        param_map = dict(zip(list(src.Parameters), list(m.Parameters)))
        ins_map = {}
        for ins in body.Instructions:
            ni = C.Instruction(ins.OpCode, None)
            m.Body.Instructions.Add(ni)
            ins_map[ins] = ni
        for old, new in zip(list(body.Instructions), list(m.Body.Instructions)):
            op = old.Operand
            if op is None:
                continue
            if isinstance(op, C.Instruction):
                new.Operand = ins_map.get(op, op)
            elif isinstance(op, C.VariableDefinition):
                new.Operand = var_map.get(op, op)
            elif isinstance(op, C.ParameterDefinition):
                new.Operand = param_map.get(op, op)
            elif isinstance(op, C.MethodReference):
                new.Operand = (overrides or {}).get(op.FullName) or map_method(op)
            elif isinstance(op, C.FieldReference):
                new.Operand = map_field(op)
            elif isinstance(op, C.TypeReference):
                new.Operand = map_type(op)
            elif isinstance(op, (list, tuple)):
                import System
                new.Operand = System.Array[C.Instruction]([ins_map.get(x, x) for x in op])
            elif isinstance(op, int) and not isinstance(op, bool):
                import System
                ot = str(old.OpCode.OperandType)
                if ot == "ShortInlineI":
                    new.Operand = System.SByte(op)
                elif ot == "InlineI8":
                    new.Operand = System.Int64(op)
                else:
                    new.Operand = System.Int32(op)
            elif isinstance(op, float):
                import System
                ot = str(old.OpCode.OperandType)
                new.Operand = System.Double(op) if ot == "InlineR" else System.Single(op)
            else:
                new.Operand = op
        for eh in body.ExceptionHandlers:
            neh = C.ExceptionHandler(eh.HandlerType)
            neh.TryStart = ins_map[eh.TryStart]
            neh.TryEnd = ins_map[eh.TryEnd]
            neh.HandlerStart = ins_map[eh.HandlerStart]
            neh.HandlerEnd = ins_map[eh.HandlerEnd]
            if eh.FilterStart is not None:
                neh.FilterStart = ins_map[eh.FilterStart]
            if eh.CatchType is not None:
                neh.CatchType = map_type(eh.CatchType)
            m.Body.ExceptionHandlers.Add(neh)
    return m


def inject(game_dir: Path, backup_dir: Path, mod_dll: Path):
    C = cecil_types()
    asm_path = game_dir / TARGET
    if not asm_path.is_file():
        raise FileNotFoundError(asm_path)
    if not mod_dll.is_file():
        raise FileNotFoundError(mod_dll)

    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / "Assembly-CSharp.dll"
    if not backup_path.is_file():
        shutil.copy2(asm_path, backup_path)

    src_mod = C.ModuleDefinition.ReadModule(str(mod_dll))
    src_type = find_type(src_mod, "Forest20Cap.CoopLobby")
    if src_type is None:
        raise RuntimeError("Forest20Cap.CoopLobby not found in " + str(mod_dll))

    resolver = C.DefaultAssemblyResolver()
    resolver.AddSearchDirectory(str(asm_path.parent))
    reader_params = C.ReaderParameters()
    reader_params.AssemblyResolver = resolver
    import System
    stream = System.IO.FileStream(
        str(asm_path),
        System.IO.FileMode.Open,
        System.IO.FileAccess.Read,
        System.IO.FileShare.ReadWrite | System.IO.FileShare.Delete,
    )
    host = C.ModuleDefinition.ReadModule(stream, reader_params)
    host_type = find_type(host, "CoopSteamNGUI")
    if host_type is None:
        raise RuntimeError("CoopSteamNGUI not found in game assembly")
    if find_field(host_type, MARKER) is not None:
        print("already injected; nothing to do")
        return

    added = {}
    renamed = {}
    map_type, map_method, map_field = make_mapper(C, host, host_type, src_mod, added, renamed)

    # 1. Add static fields (ModAPI AddField)
    for ftype, fname in FIELDS:
        src_f = find_field(src_type, fname)
        nf = C.FieldDefinition(fname, C.FieldAttributes.Public | C.FieldAttributes.Static,
                               map_type(src_f.FieldType))
        host_type.Fields.Add(nf)

    # 2. Mark the injected assembly
    marker = C.FieldDefinition(MARKER, C.FieldAttributes.Public | C.FieldAttributes.Static,
                               host.TypeSystem.String)
    host_type.Fields.Add(marker)

    def add_method(name, attributes=None, overrides=None):
        src_m = find_method(src_type, name)
        if src_m is None:
            raise RuntimeError("missing mod method " + name)
        nf = copy_method(C, host, src_m, name, attributes or src_m.Attributes,
                         map_type, map_method, map_field, overrides=overrides)
        host_type.Methods.Add(nf)
        added[("Forest20Cap.CoopLobby", name, src_m.FullName)] = nf
        return nf

    # 3. Add helper methods (ModAPI AddMethod)
    for name in HELPER_METHODS:
        add_method(name)

    # 4. InjectInto Awake and GetHostPlayersMax
    for name in INJECT_METHODS:
        orig = find_method(host_type, name)
        src_m = find_method(src_type, name)
        if orig is None or src_m is None:
            raise RuntimeError("missing injection method " + name)
        orig_full = orig.FullName
        orig.Name = "__" + name + "__Original"
        renamed[name] = orig
        method_overrides = {orig_full: orig} if name == "Awake" else None
        nf = add_method(name, orig.Attributes, method_overrides)
        added[("CoopSteamNGUI", name, orig_full)] = nf

    # 5. Remap vanilla callers of the renamed originals to the injected methods,
    #    mirroring ModAPI v2's MonoHelper.Remap(newMethods). Keep the base.Awake()
    #    call inside the injected Awake pointing at __Awake__Original.
    injected = {name: find_method(host_type, name) for name in INJECT_METHODS}
    for ty in host.Types:
        for me in ty.Methods:
            if not me.HasBody:
                continue
            for ins in me.Body.Instructions:
                op = ins.Operand
                if not isinstance(op, C.MethodReference):
                    continue
                full = str(op.FullName)
                if full == str(renamed["GetHostPlayersMax"].FullName):
                    ins.Operand = injected["GetHostPlayersMax"]
                elif full == str(renamed["Awake"].FullName):
                    if me == injected["Awake"] and str(ins.OpCode.Code) == "Call":
                        continue
                    ins.Operand = injected["Awake"]

    out = asm_path.with_suffix(".dll.tmp")
    if out.exists():
        out.unlink()
    host.Write(str(out))
    shutil.copyfile(out, asm_path)
    out.unlink()

    digest = hashlib.sha256(asm_path.read_bytes()).hexdigest()
    print("INJECTED", asm_path)
    print("backup  ", backup_path)
    print("sha256  ", digest)
    for name in INJECT_METHODS + HELPER_METHODS:
        print("  method", find_method(host_type, name).FullName)


def restore(game_dir: Path, backup_path: Path):
    asm_path = game_dir / TARGET
    shutil.copy2(backup_path, asm_path)
    print("RESTORED", asm_path, "from", backup_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True, help="The Forest installation folder")
    ap.add_argument("--backup", default=str(ROOT.parent / "backup_game_before_test" / "Managed"))
    ap.add_argument("--mod-dll", default=str(MOD_DLL))
    ap.add_argument("--restore", default=None, help="Restore this backup DLL instead of injecting")
    args = ap.parse_args()
    game_dir = Path(args.game)
    backup = Path(args.backup)
    if args.restore:
        restore(game_dir, Path(args.restore))
    else:
        inject(game_dir, backup, Path(args.mod_dll))


if __name__ == "__main__":
    main()
