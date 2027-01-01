import base64
import io
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

try:
    import numpy as np
    from PIL import Image
except ModuleNotFoundError as exc:  # The XPI build does not need the art dependencies.
    make_art = None
    ART_IMPORT_ERROR = exc
else:
    import make_art  # noqa: E402
    ART_IMPORT_ERROR = None

SKIP_REASON = "make_art.py needs numpy and Pillow"
if ART_IMPORT_ERROR is not None:
    SKIP_REASON += f" ({ART_IMPORT_ERROR})"
requires_art = unittest.skipUnless(make_art is not None, SKIP_REASON)
SVG_NS = "http://www.w3.org/2000/svg"


def decode_png_uri(uri):
    prefix = "data:image/png;base64,"
    if not uri.startswith(prefix):
        raise AssertionError(f"not a PNG data URI: {uri[:40]!r}")
    payload = base64.b64decode(uri[len(prefix):])
    if not payload.startswith(b"\x89PNG\r\n\x1a\n"):
        raise AssertionError("data URI does not contain a PNG")
    return payload


@requires_art
class BottomFadeTest(unittest.TestCase):
    def test_solid_rows_then_smoothstep_to_zero(self):
        alpha = make_art.bottom_fade(height=9, solid=4)

        self.assertEqual(alpha.shape, (9,))
        np.testing.assert_array_equal(alpha[:5], np.ones(5))
        self.assertAlmostEqual(alpha[6], 0.5)  # Halfway through the fade.
        self.assertEqual(alpha[-1], 0.0)
        self.assertTrue(np.all(np.diff(alpha) <= 0))
        self.assertTrue(np.all((alpha >= 0) & (alpha <= 1)))


@requires_art
class PngDataUriTest(unittest.TestCase):
    def test_rounds_clips_and_encodes_rgba_pixels(self):
        rgba = np.array([[[-1.0, 0.49, 1.5, 254.6], [255.6, 12.5, 13.5, 0.0]]])

        uri = make_art.png_data_uri(rgba)

        with Image.open(io.BytesIO(decode_png_uri(uri))) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.mode, "RGBA")
            self.assertEqual(image.size, (2, 1))
            self.assertEqual(
                np.asarray(image).tolist(),
                [[[0, 0, 2, 255], [255, 13, 14, 0]]],
            )


@requires_art
class DriftSvgTest(unittest.TestCase):
    def test_discrete_whole_pixel_loop_and_geometry(self):
        rgba = np.zeros((2, 4, 4), dtype=np.float64)
        rgba[..., 3] = 255

        svg = make_art.drift_svg(rgba, duration_s=1.0, steps_per_s=4)
        root = ET.fromstring(svg)

        self.assertEqual(root.attrib["width"], "4")
        self.assertEqual(root.attrib["height"], "2")
        self.assertEqual(root.attrib["viewBox"], "0 0 4 2")
        uses = root.findall(f".//{{{SVG_NS}}}use")
        self.assertEqual(len(uses), 2)
        self.assertNotIn("x", uses[0].attrib)
        self.assertEqual(uses[1].attrib["x"], "4")
        animation = root.find(f".//{{{SVG_NS}}}animateTransform")
        self.assertEqual(animation.attrib["calcMode"], "discrete")
        self.assertEqual(animation.attrib["values"], "0 0;-1 0;-2 0;-3 0")
        self.assertEqual(animation.attrib["dur"], "1.00s")
        self.assertEqual(animation.attrib["repeatCount"], "indefinite")
        embedded = root.find(f".//{{{SVG_NS}}}image")
        with Image.open(io.BytesIO(decode_png_uri(embedded.attrib["href"]))) as image:
            self.assertEqual(image.size, (4, 2))


@requires_art
class PaletteMapTest(unittest.TestCase):
    def setUp(self):
        self.palette = [
            (0.0, (0, 10, 20)),
            (0.5, (100, 110, 120)),
            (1.0, (200, 210, 220)),
        ]

    def test_linearly_interpolates_each_channel_between_stops(self):
        actual = make_art.palette_map(np.array([0.0, 0.25, 0.5, 0.75, 1.0]), self.palette)

        np.testing.assert_allclose(actual, [
            [0, 10, 20],
            [50, 60, 70],
            [100, 110, 120],
            [150, 160, 170],
            [200, 210, 220],
        ])

    def test_accepts_a_scalar_palette_position(self):
        actual = make_art.palette_map(np.array(0.25), self.palette)

        self.assertEqual(actual.shape, (3,))
        np.testing.assert_allclose(actual, [50, 60, 70])


@requires_art
class PeriodicNoiseTest(unittest.TestCase):
    def test_is_seeded_normalized_and_nonconstant(self):
        first = make_art.periodic_noise(12, 8, 3.0, np.random.default_rng(11))
        second = make_art.periodic_noise(12, 8, 3.0, np.random.default_rng(11))
        different = make_art.periodic_noise(12, 8, 3.0, np.random.default_rng(12))

        self.assertEqual(first.shape, (8, 12))
        self.assertTrue(np.all(np.isfinite(first)))
        self.assertEqual(first.min(), 0.0)
        self.assertEqual(first.max(), 1.0)
        np.testing.assert_array_equal(first, second)
        self.assertFalse(np.allclose(first, different))


@requires_art
class HexagonPatternTest(unittest.TestCase):
    def setUp(self):
        self.recipe = dict(
            cols=3,
            rows=2,
            dx=12.0,
            seed=7,
            noise_scales=((8.0, 1.0),),
            blur_scale=0.0,
        )

    def test_dimensions_cell_colours_and_determinism(self):
        cells = [[None] * 3 for _ in range(2)]

        first = make_art.hexagon_pattern(**self.recipe, cells=cells)
        second = make_art.hexagon_pattern(**self.recipe)

        self.assertEqual(first.shape, (21, 36, 3))
        np.testing.assert_array_equal(first, second)
        for row in cells:
            for colour in row:
                self.assertIsInstance(colour, tuple)
                self.assertEqual(len(colour), 3)
                for channel in colour:
                    self.assertIsInstance(channel, int)
                    self.assertGreaterEqual(channel, 0)
                    self.assertLessEqual(channel, 255)

    def test_gain_scales_the_generated_colours(self):
        base = make_art.hexagon_pattern(**self.recipe)
        gained = make_art.hexagon_pattern(**self.recipe, gain=1.25)

        np.testing.assert_allclose(gained, base * 1.25)


@requires_art
class WriteSurfaceTest(unittest.TestCase):
    def test_writes_jpeg_and_faded_svg_to_the_requested_directory(self):
        tile = np.zeros((make_art.STRIP_HEIGHT, 5, 3), dtype=np.float64)
        tile[..., 0] = np.arange(make_art.STRIP_HEIGHT)[:, None]
        tile[..., 1] = 80
        tile[..., 2] = 160

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            make_art.write_surface(tile, "backdrop.jpg", "drift.svg", out=out, speed=10.0)

            self.assertEqual({path.name for path in out.iterdir()}, {"backdrop.jpg", "drift.svg"})
            with Image.open(out / "backdrop.jpg") as image:
                self.assertEqual(image.format, "JPEG")
                self.assertEqual(image.mode, "RGB")
                self.assertEqual(image.size, (5, make_art.STRIP_HEIGHT))

            root = ET.parse(out / "drift.svg").getroot()
            animation = root.find(f".//{{{SVG_NS}}}animateTransform")
            self.assertEqual(animation.attrib["dur"], "0.50s")
            embedded = root.find(f".//{{{SVG_NS}}}image")
            with Image.open(io.BytesIO(decode_png_uri(embedded.attrib["href"]))) as image:
                rgba = np.asarray(image).copy()
            self.assertEqual(rgba.shape, (make_art.STRIP_HEIGHT, 5, 4))
            np.testing.assert_array_equal(rgba[..., :3], np.clip(tile + 0.5, 0, 255).astype(np.uint8))
            expected_alpha = make_art.bottom_fade(make_art.STRIP_HEIGHT, make_art.STRIP_SOLID)
            expected_alpha = np.clip(expected_alpha * 255.0 + 0.5, 0, 255).astype(np.uint8)
            np.testing.assert_array_equal(rgba[:, 0, 3], expected_alpha)
            np.testing.assert_array_equal(rgba[:, :, 3], np.broadcast_to(expected_alpha[:, None], (56, 5)))


@requires_art
class FlowSvgTest(unittest.TestCase):
    def test_keyframes_shapes_delays_and_fade(self):
        cells = [
            [(1, 2, 3), (4, 5, 6)],
            [(7, 8, 9), (10, 11, 12)],
            [(13, 14, 15), (16, 17, 18)],
            [(19, 20, 21), (22, 23, 24)],
        ]

        svg = make_art.flow_svg(cells, dx=10.0, height=20, solid=5)
        root = ET.fromstring(svg)

        self.assertEqual(root.attrib["width"], "20")
        self.assertEqual(root.attrib["height"], "20")
        self.assertEqual(root.attrib["viewBox"], "0 0 20 20")
        css = root.find(f"{{{SVG_NS}}}style").text
        self.assertEqual(css.count("@keyframes"), 4)
        self.assertIn(
            "@keyframes r0{0.0000%{fill:#010203}50.0000%{fill:#040506}100.0000%{fill:#010203}}",
            css,
        )
        self.assertIn(".r0{animation:r0 2s steps(12) infinite}", css)
        polygons = root.findall(f".//{{{SVG_NS}}}polygon")
        self.assertEqual(len(polygons), 16)
        self.assertEqual(polygons[0].attrib["transform"], "translate(-10.00 0.00)")
        self.assertEqual(polygons[4].attrib["transform"], "translate(-5.00 8.66)")
        self.assertEqual(
            [polygon.attrib["style"] for polygon in polygons[:4]],
            ["animation-delay:-1s", "animation-delay:-0s", "animation-delay:-1s", "animation-delay:-0s"],
        )
        stops = root.findall(f".//{{{SVG_NS}}}stop")
        alpha = make_art.bottom_fade(20, 5)
        self.assertEqual([stop.attrib["offset"] for stop in stops], ["0.000", "0.263", "0.526", "0.789", "1"])
        self.assertEqual(
            [stop.attrib["stop-opacity"] for stop in stops],
            [f"{alpha[y]:.3f}" for y in (0, 5, 10, 15)] + ["0"],
        )


@requires_art
class BuildTest(unittest.TestCase):
    def test_builds_the_requested_prefix_without_touching_real_outputs(self):
        recipe = {"cols": 2, "rows": 1, "dx": 10.0, "seed": 3}
        with mock.patch.object(make_art, "hexagon_pattern", return_value=mock.sentinel.tile) as pattern, \
                mock.patch.object(make_art, "write_surface") as write:
            make_art.build(recipe, "dark-")

        pattern.assert_called_once_with(**recipe)
        write.assert_called_once_with(mock.sentinel.tile, "dark-backdrop.jpg", "dark-drift.svg")


@requires_art
class BuildSwitcherTest(unittest.TestCase):
    def test_uses_temporary_switcher_output_and_distinct_blur_recipes(self):
        recipe = {"cols": 2, "rows": 1, "dx": 10.0, "seed": 3}
        slight = np.full((2, 3, 3), 50.0)
        clear = np.full((2, 3, 3), 100.0)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with mock.patch.object(make_art, "HEX_OUT", out), \
                    mock.patch.object(make_art, "hexagon_pattern", side_effect=[slight, clear]) as pattern, \
                    mock.patch.object(make_art, "write_surface") as write, \
                    mock.patch.object(make_art, "flow_svg", return_value="<svg/>") as flow:
                make_art.build_switcher(recipe, "test-")

            self.assertEqual(pattern.call_args_list[0].kwargs, dict(recipe, blur_scale=make_art.SLIGHT_BLUR))
            self.assertEqual(
                pattern.call_args_list[1].kwargs,
                dict(recipe, blur_scale=make_art.HEX_BLUR, cells=[[None, None]]),
            )
            write.assert_called_once_with(
                slight,
                "test-backdrop-slight.jpg",
                "test-drift-slight.svg",
                out,
                make_art.SLIGHT_SPEED_PX_PER_S,
            )
            flow.assert_called_once_with(
                [[None, None]], 10.0, make_art.STRIP_HEIGHT, make_art.STRIP_SOLID
            )
            with Image.open(out / "test-backdrop-hex.jpg") as image:
                self.assertEqual(image.format, "JPEG")
                self.assertEqual(image.size, (3, 2))
            self.assertEqual((out / "test-drift-hex.svg").read_text(encoding="utf-8"), "<svg/>")


@requires_art
class BuildIconsTest(unittest.TestCase):
    def test_composites_light_and_dark_art_and_writes_all_icon_sizes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            Image.new("RGB", (2, 2), (240, 30, 20)).save(out / "backdrop.jpg")
            Image.new("RGB", (2, 2), (10, 20, 240)).save(out / "dark-backdrop.jpg")
            with mock.patch.object(make_art, "OUT", out), \
                    mock.patch.object(make_art, "ICON_CROP", (0, 0, 2, 2)):
                make_art.build_icons()

            for px in (16, 32, 48, 96, 128):
                with Image.open(out / f"icon{px}.png") as icon:
                    self.assertEqual(icon.format, "PNG")
                    self.assertEqual(icon.mode, "RGBA")
                    self.assertEqual(icon.size, (px, px))
                    self.assertEqual(icon.getpixel((0, 0))[3], 0)
                    self.assertEqual(icon.getpixel((px // 2, px // 2))[3], 255)
            with Image.open(out / "icon128.png") as icon:
                self.assertGreater(icon.getpixel((32, 32))[0], icon.getpixel((32, 32))[2])
                self.assertGreater(icon.getpixel((96, 96))[2], icon.getpixel((96, 96))[0])


@requires_art
class MainTest(unittest.TestCase):
    def test_builds_both_modes_then_icons_and_reports_file_sizes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "src"
            out.mkdir()
            hex_out = root / "switcher"
            sizes = {
                "drift.svg": 2048,
                "backdrop.jpg": 1023,
                "dark-drift.svg": 4096,
                "dark-backdrop.jpg": 1536,
            }
            for name, size in sizes.items():
                (out / name).write_bytes(b"x" * size)
            stdout = io.StringIO()
            with mock.patch.object(make_art, "OUT", out), \
                    mock.patch.object(make_art, "HEX_OUT", hex_out), \
                    mock.patch.object(make_art, "build") as build, \
                    mock.patch.object(make_art, "build_switcher") as build_switcher, \
                    mock.patch.object(make_art, "build_icons") as build_icons, \
                    redirect_stdout(stdout):
                make_art.main()

            self.assertTrue(hex_out.is_dir())
            expected_builds = [mock.call(make_art.LIGHT, ""), mock.call(make_art.DARK, "dark-")]
            self.assertEqual(build.call_args_list, expected_builds)
            self.assertEqual(build_switcher.call_args_list, expected_builds)
            build_icons.assert_called_once_with()
            self.assertEqual(
                stdout.getvalue().splitlines(),
                ["drift.svg: 2 KiB", "backdrop.jpg: 0 KiB", "dark-drift.svg: 4 KiB", "dark-backdrop.jpg: 1 KiB"],
            )


if __name__ == "__main__":
    unittest.main()
