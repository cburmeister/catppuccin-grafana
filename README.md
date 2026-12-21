# Catppuccin for Grafana (unofficial)

The four [Catppuccin](https://catppuccin.com) flavors as Grafana themes: Latte
in light mode, and Mocha, Macchiato or Frappé in dark mode.

This is a personal project. It is not an official Catppuccin port and is not
affiliated with Catppuccin or Grafana Labs.

| Mocha | Latte |
| --- | --- |
| ![Mocha](docs/screenshots/mocha.png) | ![Latte](docs/screenshots/latte.png) |
| **Macchiato** | **Frappé** |
| ![Macchiato](docs/screenshots/macchiato.png) | ![Frappé](docs/screenshots/frappe.png) |

<img src="docs/screenshots/mocha-phone.png" alt="Mocha on a phone" width="240"> <img src="docs/screenshots/latte-phone.png" alt="Latte on a phone" width="240">

## Try it

```sh
make up        # or: docker compose up -d
```

Open <http://127.0.0.1:3000>. It starts the stock `grafana/grafana:13.4.0`
image with the theme and a sample board on Grafana's built-in test data. The
theme follows your OS: Latte in light, Mocha in dark. Add `?theme=light` or
`?theme=dark` to a URL to force one. `GRAFANA_PORT=3001 make up` uses another
port; `make down` stops it.

## Use it in your own Grafana

No rebuild of Grafana is needed. Three things, all visible in
[`compose.yaml`](compose.yaml):

1. Put the folder `plugin/cburmeister-catppuccin-app` in Grafana's plugin
   directory (`/var/lib/grafana/plugins` in the Docker image).
2. Allow it to load. It is not signed by Grafana Labs:
   `GF_PLUGINS_ALLOW_LOADING_UNSIGNED_PLUGINS=cburmeister-catppuccin-app`.
3. Enable it, by provisioning
   [`provisioning/plugins/catppuccin.yaml`](provisioning/plugins/catppuccin.yaml).

That file also picks the flavors:

```yaml
jsonData:
  light: latte
  dark: mocha # or frappe, macchiato
```

Users keep choosing Light, Dark or System preference as before; they get the
Catppuccin flavor for that mode.

### With Docker Compose

If your Grafana already runs from a `compose.yaml`, you do not have to change
that file. Clone this repo, then put the three things in a
`compose.override.yaml` next to it. Docker Compose merges that file in when it
exists. Use your own service name and the path to your clone:

```yaml
services:
  grafana:
    environment:
      GF_PLUGINS_ALLOW_LOADING_UNSIGNED_PLUGINS: cburmeister-catppuccin-app
      GF_USERS_DEFAULT_THEME: system # follow the light or dark setting of the system
    volumes:
      - ~/src/catppuccin-grafana/plugin/cburmeister-catppuccin-app:/var/lib/grafana/plugins/cburmeister-catppuccin-app:ro
      - ~/src/catppuccin-grafana/provisioning/plugins:/etc/grafana/provisioning/plugins:ro
```

Then `docker compose up -d`. To go back, delete the file and run it again.

## How it works, and its limits

Grafana can only use themes compiled into its frontend. There is no setting or
folder for custom themes, and the backend rejects a theme id it does not know.
A real theme therefore means a change to Grafana itself; the last attempt is
the closed pull request
[grafana/grafana#133037](https://github.com/grafana/grafana/pull/133037), and
[`UPSTREAM.md`](UPSTREAM.md) lists what a new one would need.

Until then this repository ships a small app plugin. Grafana preloads it on
every page, and it replaces the stock Light and Dark themes with a Catppuccin
flavor through the same event Grafana's own theme switcher uses. The theme
object is built by Grafana's `createTheme` from the definitions in
[`themes/`](themes), so it is what a compiled-in theme would be. What follows
from doing it this way:

- The flavors are not in Grafana's theme picker. Dark *is* the dark flavor.
  Any other theme a user picks (Gloom, Tron, …) is left alone.
- The plugin is unsigned, so it needs the setting above and cannot be installed
  on Grafana Cloud.
- The plugin calls `createTheme` from `@grafana/data`, which Grafana exports
  but marks as internal. A Grafana upgrade can break it; see "Tested with".
- Grafana's loading screen is drawn in the stock colours. On a local instance
  the flavor was in place about a quarter of a second after the page started
  loading, before Grafana drew its first frame.
- After switching between light and dark without a reload, values and series
  already on screen keep the previous mode's colours until the panel next
  refreshes. Stock Grafana does the same with its own themes.

Limits that come from Catppuccin's colours meeting Grafana's rules, and would
be the same for a compiled-in theme:

- **Colour-filled table cells.** Grafana chooses black or white cell text by
  the fill's brightness and ignores the theme. On the dark flavors' red and
  blue, and a few more accents in Frappé, that gives white on pastel, a
  contrast of about 2:1. Use the *Colored text* cell style instead.
- **Latte accents as text.** Latte's green, peach and yellow are below 3:1 on
  its background. They read at stat-panel size, less well at table size.
- **Shades.** Grafana names five shades of six hues (`light-green`,
  `dark-red`, …). Catppuccin has one colour per hue, so shades map to the
  nearest accent and some are equal: all five oranges are Peach.
- **Pie charts** draw each slice as a gradient that Grafana derives from the
  series colour, so slices are more saturated than the palette.

## Tested with

| | |
| --- | --- |
| Grafana | 13.4.0, the `grafana/grafana` Docker image. No other version has been tried. |
| Catppuccin palette | [1.8.0](https://github.com/catppuccin/palette/releases/tag/v1.8.0) |
| Browser | Chrome, at 1440 and 390 pixels wide |

## Development

The definitions are generated; do not edit them by hand.

```sh
make build     # palette/palette.json -> themes/*.json and the plugin's module.js
make test      # needs uv
```

`scripts/build.py` holds the whole mapping from Catppuccin colours to Grafana's
theme fields. The tests check that each definition validates against Grafana
13.4.0's theme schema (downloaded from the Grafana tag and checked against a
pinned hash, not kept here), that every colour in a definition is a colour of
that flavor's palette, and that body text meets a contrast floor.

To try a definition without the plugin, use Grafana's theme playground: a JSON
editor with a live preview at `/theme-playground`. On 13.4.0 a direct load of
that address returns 404, so reach it from inside the app: the sample board's
About panel links to it.

## Credits

Colours come from [catppuccin/palette](https://github.com/catppuccin/palette),
copied unchanged into [`palette/`](palette) with its MIT licence.
