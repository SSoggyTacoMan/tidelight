# Tidelight

A Firefox theme with soft hexagons that drift along the toolbar. It follows your
computer: switch the system to dark mode and the theme switches with it. Vertical
tabs get the same pattern.

| Light | Dark |
| --- | --- |
| ![Tidelight in light mode](docs/screenshots/light.png) | ![Tidelight in dark mode](docs/screenshots/dark.png) |

It used to be called Coral Drift.

**[Get it on Firefox Add-ons](https://addons.mozilla.org/firefox/addon/tidelight/)**

## Building it

```bash
python3 scripts/build.py
```

That writes `dist/Tidelight.xpi`. To try it, open `about:debugging`, choose
**This Firefox**, then **Load Temporary Add-on** and pick the file. After a
rebuild, press **Reload** there. Don't copy over a loaded XPI by hand: Firefox
reads images from it as it goes and will crash.

## Changing the artwork

The images in `src/images/` are generated, so edit `scripts/make_art.py` rather
than the files themselves.

```bash
python3 -m venv .venv
.venv/bin/pip install pillow numpy
.venv/bin/python scripts/make_art.py
```

The colours are in `LIGHT_PALETTE` and `DARK_PALETTE`. Colours that are further
apart in brightness make the movement easier to see.

## What's where

| Path | What it is |
| --- | --- |
| `src/` | the theme itself |
| `scripts/` | build, art generator, old-version cleanup |
| `assets/source/` | Docmine17's original images, for reference |
| `docs/` | screenshots and the add-on page text |

## Coming from 1.4 to 1.6?

Those versions added a `userChrome.css` fix that now paints over the theme.
Remove it, then restart Firefox:

```bash
./scripts/uninstall-userchrome.sh "/path/to/Firefox/Profile"
```

## Credits and licence

Artwork and colours by Docmine17. The animation idea comes from nhemauer's
Sunset Ambience (Animated). Details in [CREDITS.md](CREDITS.md). Licensed
[CC BY-SA 4.0](LICENSE).
