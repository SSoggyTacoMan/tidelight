# Tidelight

Soft, blurry blobs of colour that slowly drift across the top of Firefox.

| Light | Dark |
| --- | --- |
| ![Tidelight in light mode](docs/screenshots/light.png) | ![Tidelight in dark mode](docs/screenshots/dark.png) |

## Pick one

**[Tidelight](https://addons.mozilla.org/firefox/addon/tidelight/)** follows your computer. Blue and peach
by day, sunset colours when your system goes dark.

**[Tidelight Day](https://addons.mozilla.org/firefox/addon/tidelight-day/)** is only the light half. Pick it if
your computer goes dark at night but you'd like Firefox to stay bright. Themes
can't offer a switch for that, which is why there are two.

## Want to choose?

**Tidelight Switch** is a small add-on with a popup. Pick soft blobs, a slight
blur or clear hexagons, and light, dark or whatever your computer is doing. The
two blurred looks drift sideways; in the hexagon look the tiles stay put and
the colour flows through them. It lives in `switcher/`.

![Tidelight Switch with its popup](docs/screenshots/switch-light.png)

## Building it

```bash
python3 scripts/build.py
```

You get `dist/Tidelight.xpi`, `dist/TidelightDay.xpi` and `dist/TidelightSwitch.xpi`. To try one, open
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
| `src/` | the theme itself (Tidelight Day is built from it too) |
| `switcher/` | Tidelight Switch, plus its hexagon art |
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
