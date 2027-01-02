# Tidelight

Soft, blurry blobs of colour that slowly drift across the top of Firefox.

| Light | Dark |
| --- | --- |
| ![Tidelight in light mode](docs/screenshots/light.png) | ![Tidelight in dark mode](docs/screenshots/dark.png) |

## Get it

- [Tidelight Theme](https://addons.mozilla.org/firefox/addon/tidelight-switch/)
  has a toolbar button for settings. Pick soft blobs, slight blur or hexagons,
  and light colours, dark colours or whatever your computer is using. The
  hexagons stay put while the colour moves through them.
- [Tidelight Classic](https://addons.mozilla.org/firefox/addon/tidelight/)
  is the soft look with nothing to set up. It follows your computer's light or
  dark mode.

![The Tidelight popup](docs/screenshots/switch-light.png)

## Tidelight Still

Classic without the movement, so it uses no CPU while Firefox sits open. Version
1.0 has been submitted to Mozilla Add-ons. Until it's up, build it with the steps
below and load `dist/TidelightStill.xpi`.

## Tidelight Day and Tidelight Night

Two plain themes that never switch. Day stays bright even when your computer goes
dark, and Night stays dim even in the daytime. They aren't listed in search.

- [Download Tidelight Day](https://github.com/SSoggyTacoMan/tidelight/releases/download/day-1.1/TidelightDay.xpi),
  then open the file with Firefox.
- [Download Tidelight Night](https://github.com/SSoggyTacoMan/tidelight/releases/download/night-1.0/TidelightNight.xpi),
  then open the file with Firefox.

## Building it

```bash
python3 scripts/build.py
```

You get five packages in `dist/`: `Tidelight.xpi` (Classic),
`TidelightStill.xpi`, `TidelightDay.xpi`, `TidelightNight.xpi` and
`TidelightAddon.xpi` (Theme). To try one, open
`about:debugging`, choose **This Firefox**, then **Load Temporary Add-on** and
pick the file. After a rebuild, press **Reload** there. Don't copy over a loaded
file by hand, because Firefox reads images from it as it goes and will crash.

To rebuild everything from nothing, artwork included, these are the versions the
released files were made with, on macOS 27.2:

- Python 3.15.2
- Pillow 13.0.0
- NumPy 2.5.5

```bash
python3 -m venv .venv
.venv/bin/pip install pillow==13.0.0 numpy==2.5.5
.venv/bin/python scripts/make_art.py
python3 scripts/build.py
```

## Changing the artwork

The images in `src/images/` are generated, so edit `scripts/make_art.py` instead
of the files themselves.

```bash
python3 -m venv .venv
.venv/bin/pip install pillow numpy
.venv/bin/python scripts/make_art.py
```

The colours are in `LIGHT_PALETTE` and `DARK_PALETTE`. The further apart they are
in brightness, the easier the movement is to see.

## What's where

| Path | What it is |
| --- | --- |
| `src/` | shared source for Classic, Still, Day and Night |
| `switcher/` | the add-on, plus its hexagon art |
| `scripts/` | build, art generator, old version cleanup |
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
Sunset Ambience (Animated). Details are in [CREDITS.md](CREDITS.md). Licensed
[CC BY-SA 4.0](LICENSE).
