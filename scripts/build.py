#!/usr/bin/env python3
"""Build the theme XPIs from src/ and the add-on from switcher/.

Tidelight follows the system's light or dark mode. Tidelight Day is the same
light theme on its own, and Tidelight Night the same for the dark one. Their
manifests are derived from src/manifest.json, so there is only one copy of the
colours and artwork to edit.
"""
from __future__ import annotations

import json
import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


DAY_ID = "{ad93a24a-c26b-4605-8d04-29e6dff20763}"  # its own ID, so Firefox treats it as a second theme
DAY_VERSION = "1.1"
DAY_DESCRIPTION = (
    "For people who like it bright. "
    "Soft blue and peach blobs drift across your toolbar, and they stay that way even at night."
)


NIGHT_ID = "{5d4b8845-5d00-45b9-8fb0-e3a007fa27a8}"
NIGHT_VERSION = "1.0"
NIGHT_DESCRIPTION = (
    "For people who like it dim. "
    "Soft sunset blobs drift across your toolbar, and they stay that way even in the daytime."
)

STILL_ID = "{112ad97d-e57a-4575-a8a5-c8b28cfa5f80}"  # its own ID, so it can sit next to Tidelight
STILL_VERSION = "1.0"
STILL_DESCRIPTION = (
    "Tidelight without the motion: soft blue and peach blobs at rest, "
    "turning to sunset colours when your computer goes dark."
)


def write_xpi(files: dict[str, bytes], out: Path) -> None:
    """Write files into out, atomically.

    Firefox memory-maps an XPI that was loaded as a temporary add-on
    (about:debugging) and reads images from it lazily. Rewriting that file in
    place makes later reads (e.g. the dark-mode images on the first switch to
    dark mode) fall outside the shrunken file and crashes Firefox with
    KERN_MEMORY_ERROR. So write a new file and rename it over the old one: the
    running Firefox keeps the old inode, and a reload picks up the new one.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            archive.writestr(name, data)
    os.replace(tmp, out)


def theme_files() -> dict[str, bytes]:
    """Everything that goes into Tidelight, keyed by its path in the XPI."""
    src = ROOT / "src"
    files = {}
    for path in src.rglob("*"):
        rel = path.relative_to(src)
        if path.is_file() and not any(part.startswith(".") or part == "__pycache__" for part in rel.parts):
            files[rel.as_posix()] = path.read_bytes()
    # The licence and credits live at the repo root and ship inside the theme.
    files["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    files["CREDITS.txt"] = (ROOT / "CREDITS.md").read_bytes()
    return files


def day_files(files: dict[str, bytes]) -> dict[str, bytes]:
    """Tidelight without its dark half."""
    manifest = json.loads(files["manifest.json"])
    del manifest["dark_theme"]
    manifest.update(name="Tidelight Day", version=DAY_VERSION, description=DAY_DESCRIPTION)
    manifest["browser_specific_settings"]["gecko"]["id"] = DAY_ID
    day = {name: data for name, data in files.items() if not name.startswith("images/dark-")}
    day["manifest.json"] = json.dumps(manifest, indent=2).encode()
    return day


def night_files(files: dict[str, bytes]) -> dict[str, bytes]:
    """Tidelight's dark half on its own."""
    manifest = json.loads(files["manifest.json"])
    manifest["theme"] = manifest.pop("dark_theme")
    # Like Day, leave websites following the computer.
    manifest["theme"]["properties"]["content_color_scheme"] = "system"
    manifest.update(name="Tidelight Night", version=NIGHT_VERSION, description=NIGHT_DESCRIPTION)
    manifest["browser_specific_settings"]["gecko"]["id"] = NIGHT_ID
    light = ("images/drift.svg", "images/backdrop.jpg")
    night = {name: data for name, data in files.items() if name not in light}
    night["manifest.json"] = json.dumps(manifest, indent=2).encode()
    return night


def still_files(files: dict[str, bytes]) -> dict[str, bytes]:
    """Tidelight with no animation: one still backdrop, following light/dark.

    Drops the SVG strips and keeps only the full backdrop tile, which is the
    same picture the drifting strip starts from, repeated over the window.
    Nothing is repainted after first paint, so Firefox idles at ~0% CPU.
    """
    manifest = json.loads(files["manifest.json"])
    for key in ("theme", "dark_theme"):
        theme = manifest[key]
        theme["images"]["additional_backgrounds"] = [theme["images"]["additional_backgrounds"][1]]
        props = theme["properties"]
        for prop in ("additional_backgrounds_alignment", "additional_backgrounds_tiling",
                     "additional_backgrounds_size"):
            props[prop] = [props[prop][1]]
    manifest.update(name="Tidelight Still", version=STILL_VERSION, description=STILL_DESCRIPTION)
    manifest["browser_specific_settings"]["gecko"]["id"] = STILL_ID
    still = {name: data for name, data in files.items() if "drift" not in name}
    still["manifest.json"] = json.dumps(manifest, indent=2).encode()
    return still


def switcher_files(files: dict[str, bytes]) -> dict[str, bytes]:
    """The extension: its own code and hexagon art, plus Tidelight's art and colours."""
    manifest = json.loads(files["manifest.json"])
    themes = {"light": manifest["theme"], "dark": manifest["dark_theme"]}
    out = {name: data for name, data in files.items() if name != "manifest.json"}
    root = ROOT / "switcher"
    for path in root.rglob("*"):
        if path.is_file() and not path.name.startswith("."):
            out[path.relative_to(root).as_posix()] = path.read_bytes()
    out["themes.json"] = json.dumps(themes).encode()
    return out


def main() -> None:
    files = theme_files()
    write_xpi(files, DIST / "Tidelight.xpi")
    write_xpi(day_files(files), DIST / "TidelightDay.xpi")
    write_xpi(night_files(files), DIST / "TidelightNight.xpi")
    write_xpi(still_files(files), DIST / "TidelightStill.xpi")
    write_xpi(switcher_files(files), DIST / "TidelightAddon.xpi")
    print("Built Tidelight, TidelightDay, TidelightNight, TidelightStill and TidelightAddon in dist/")


if __name__ == "__main__":
    main()
