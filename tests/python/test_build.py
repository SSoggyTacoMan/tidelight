import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import build  # noqa: E402


def make_theme(prefix: str) -> dict:
    return {
        "images": {"additional_backgrounds": [f"images/{prefix}drift.svg", f"images/{prefix}backdrop.jpg"]},
        "properties": {
            "color_scheme": "dark" if prefix else "light",
            "additional_backgrounds_alignment": ["top", "left"],
            "additional_backgrounds_tiling": ["repeat-x", "repeat"],
            "additional_backgrounds_size": ["auto", "auto"],
        },
    }


def make_files() -> dict:
    manifest = {
        "name": "Tidelight",
        "version": "1.0",
        "theme": make_theme(""),
        "dark_theme": make_theme("dark-"),
        "browser_specific_settings": {"gecko": {"id": "tidelight@example"}},
    }
    return {
        "manifest.json": json.dumps(manifest).encode(),
        "images/drift.svg": b"<svg/>",
        "images/backdrop.jpg": b"jpg",
        "images/dark-drift.svg": b"<svg dark/>",
        "images/dark-backdrop.jpg": b"dark jpg",
        "images/icon48.png": b"png",
        "LICENSE": b"licence",
    }


def manifest_of(files: dict) -> dict:
    return json.loads(files["manifest.json"])


class DayFilesTest(unittest.TestCase):
    def test_keeps_only_the_light_theme(self):
        day = build.day_files(make_files())
        manifest = manifest_of(day)
        self.assertNotIn("dark_theme", manifest)
        self.assertEqual(manifest["name"], "Tidelight Day")
        self.assertEqual(manifest["version"], build.DAY_VERSION)
        self.assertEqual(manifest["browser_specific_settings"]["gecko"]["id"], build.DAY_ID)
        self.assertFalse(any(name.startswith("images/dark-") for name in day))
        self.assertIn("images/drift.svg", day)


class NightFilesTest(unittest.TestCase):
    def test_promotes_the_dark_theme(self):
        files = make_files()
        night = build.night_files(files)
        manifest = manifest_of(night)
        self.assertNotIn("dark_theme", manifest)
        self.assertEqual(manifest["theme"]["images"], manifest_of(files)["dark_theme"]["images"])
        self.assertEqual(manifest["theme"]["properties"]["content_color_scheme"], "system")
        self.assertEqual(manifest["name"], "Tidelight Night")
        self.assertEqual(manifest["browser_specific_settings"]["gecko"]["id"], build.NIGHT_ID)
        self.assertNotIn("images/drift.svg", night)
        self.assertNotIn("images/backdrop.jpg", night)
        self.assertIn("images/dark-drift.svg", night)


class StillFilesTest(unittest.TestCase):
    def test_drops_the_drifting_strip(self):
        still = build.still_files(make_files())
        manifest = manifest_of(still)
        for key, prefix in (("theme", ""), ("dark_theme", "dark-")):
            theme = manifest[key]
            self.assertEqual(theme["images"]["additional_backgrounds"], [f"images/{prefix}backdrop.jpg"])
            props = theme["properties"]
            self.assertEqual(props["additional_backgrounds_alignment"], ["left"])
            self.assertEqual(props["additional_backgrounds_tiling"], ["repeat"])
            self.assertEqual(props["additional_backgrounds_size"], ["auto"])
        self.assertEqual(manifest["browser_specific_settings"]["gecko"]["id"], build.STILL_ID)
        self.assertFalse(any("drift" in name for name in still))

    def test_does_not_mutate_input(self):
        files = make_files()
        before = dict(files)
        build.still_files(files)
        self.assertEqual(files, before)


class SwitcherFilesTest(unittest.TestCase):
    def test_bundles_switcher_code_and_themes(self):
        out = build.switcher_files(make_files())
        self.assertIn("images/drift.svg", out)
        themes = json.loads(out["themes.json"])
        self.assertEqual(set(themes), {"light", "dark"})
        self.assertEqual(themes["dark"]["images"]["additional_backgrounds"][0], "images/dark-drift.svg")
        for name in ("background.js", "popup.js", "popup.html"):
            self.assertIn(name, out)
        # The switcher's own manifest wins over the theme's.
        self.assertIn("background", json.loads(out["manifest.json"]))


class RealSourcesTest(unittest.TestCase):
    """Run the transforms against the real src/ so manifest changes can't break the build silently."""

    def test_all_variants_build_from_real_sources(self):
        files = build.theme_files()
        self.assertIn("LICENSE", files)
        self.assertIn("CREDITS.txt", files)
        for variant in (build.day_files, build.night_files, build.still_files, build.switcher_files):
            out = variant(files)
            json.loads(out["manifest.json"])

    def test_night_drops_the_real_light_art(self):
        # night_files hardcodes the light art names; catch a rename in src/manifest.json.
        files = build.theme_files()
        light_art = json.loads(files["manifest.json"])["theme"]["images"]["additional_backgrounds"]
        night = build.night_files(files)
        for path in light_art:
            self.assertNotIn(path, night)
        for path in manifest_of(night)["theme"]["images"]["additional_backgrounds"]:
            self.assertIn(path, night)

    def test_switcher_art_exists_for_every_shape(self):
        # background.js rewrites images to "<name>-<shape>.<ext>"; each must ship.
        out = build.switcher_files(build.theme_files())
        themes = json.loads(out["themes.json"])
        for theme in themes.values():
            for path in theme["images"]["additional_backgrounds"]:
                stem, ext = path.rsplit(".", 1)
                for shape in ("slight", "hex"):
                    self.assertIn(f"{stem}-{shape}.{ext}", out)


class WriteXpiTest(unittest.TestCase):
    def test_writes_and_replaces_atomically(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "nested" / "Test.xpi"
            build.write_xpi({"b.txt": b"b", "a.txt": b"a"}, out)
            with zipfile.ZipFile(out) as original:
                self.assertEqual(original.namelist(), ["a.txt", "b.txt"])
                build.write_xpi({"c.txt": b"c"}, out)
                self.assertEqual(original.namelist(), ["a.txt", "b.txt"])
                self.assertEqual(original.read("a.txt"), b"a")
                self.assertEqual(original.read("b.txt"), b"b")
            with zipfile.ZipFile(out) as archive:
                self.assertEqual(archive.namelist(), ["c.txt"])
                self.assertEqual(archive.read("c.txt"), b"c")
            self.assertFalse(out.with_name("Test.xpi.tmp").exists())


if __name__ == "__main__":
    unittest.main()
