#!/usr/bin/env python3
"""Deploy Forest20Cap to a local ModAPI installation.

Usage:
  python tools/deploy.py --download-modapi
  python tools/deploy.py --modapi "C:/path/to/ModAPI" --mod dist/Forest20Cap-*.mod
"""

import argparse
import json
import shutil
import sys
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODAPI_RELEASE = (
    "https://github.com/FluffyFishGames/ModAPI/releases/download/"
    "ModAPI_v2.0.9623/ModAPI.v2.0.9623-20260920.zip"
)


def download_modapi(target_dir):
    target_dir = Path(target_dir)
    if (target_dir / "ModAPI.exe").is_file():
        return target_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    zip_path = target_dir / "ModAPI.v2.0.9623-20260920.zip"
    if not zip_path.is_file():
        print("[deploy] downloading ModAPI v2.0.9623 ...", flush=True)
        urllib.request.urlretrieve(MODAPI_RELEASE, zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(target_dir)
    zip_path.unlink(missing_ok=True)
    return target_dir


def enable_in_config(modapi_dir, mod_id, version):
    cfg = Path(modapi_dir) / "configs" / "UserConfiguration.xml"
    if not cfg.is_file():
        return "pending (ModAPI has not generated UserConfiguration.xml yet; enable the mod in ModAPI UI)"
    tree = ET.parse(cfg)
    root = tree.getroot()
    node = root
    for part in ("Mods", "TheForest", mod_id, "Selected"):
        child = node.find(part)
        if child is None:
            child = ET.SubElement(node, part)
        node = child
    node.text = "true"
    node = root.find("Mods/TheForest/" + mod_id)
    ver = node.find("Version")
    if ver is None:
        ver = ET.SubElement(node, "Version")
    ver.text = version
    tree.write(cfg, encoding="utf-8", xml_declaration=True)
    return "enabled in UserConfiguration.xml"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--modapi", default=str(ROOT.parent / "deploy" / "ModAPI"))
    parser.add_argument("--mod", default=None)
    parser.add_argument("--download-modapi", action="store_true")
    args = parser.parse_args()

    modapi_dir = Path(args.modapi).resolve()
    if args.download_modapi:
        download_modapi(modapi_dir)
    if not modapi_dir.is_dir():
        raise RuntimeError("ModAPI directory does not exist: " + str(modapi_dir) + " (use --download-modapi)")

    if args.mod:
        mod_file = Path(args.mod).resolve()
    else:
        candidates = sorted((ROOT / "dist").glob("Forest20Cap-*.mod"))
        if not candidates:
            raise RuntimeError("no .mod found in dist/; run tools/build_mod.py first")
        mod_file = candidates[0]
    if not mod_file.is_file():
        raise RuntimeError("mod file not found: " + str(mod_file))

    mods_dir = modapi_dir / "mods" / "TheForest"
    mods_dir.mkdir(parents=True, exist_ok=True)
    for old in mods_dir.glob("Forest20Cap-*.mod"):
        if old.name != mod_file.name:
            old.unlink()
    dest = mods_dir / mod_file.name
    shutil.copy2(mod_file, dest)

    manifest = json.loads((mod_file.parent / "manifest.json").read_text(encoding="utf-8"))
    config_status = enable_in_config(modapi_dir, manifest["id"], manifest["version"])

    game_path = ""
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam")
        steam_dir = winreg.QueryValueEx(key, "InstallPath")[0]
        candidate = Path(steam_dir) / "steamapps" / "common" / "The Forest"
        if (candidate / "TheForest.exe").is_file():
            game_path = str(candidate)
    except Exception:
        pass

    report = {
        "modapiDir": str(modapi_dir),
        "modFile": str(dest),
        "uniqueId": manifest["uniqueId"],
        "compatible": manifest["compatible"],
        "version": manifest["version"],
        "sha256": manifest["sha256"],
        "configStatus": config_status,
        "gameDetected": bool(game_path),
        "gamePath": game_path,
        "note": (
            "The Forest detected at " + game_path + ". "
            "For a ModAPI v1 (BaseModLib) installation, use tools/inject_live.py to inject directly."
            if game_path else
            "The Forest was not detected; install it via Steam and launch ModAPI.exe."
        ),
    }
    (modapi_dir / "forest20cap-deploy.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("[deploy] installed:", dest)
    print("[deploy] config:", config_status)
    print("[deploy] report:", modapi_dir / "forest20cap-deploy.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
