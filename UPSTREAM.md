# Taking the themes upstream

What a pull request to [grafana/grafana](https://github.com/grafana/grafana)
would change to make the four flavors real, selectable themes. Checked against
the `v13.4.0` tag; re-check against `main` before starting, the theme code
moves often. Nothing here has been proposed to Grafana.

Earlier attempt:
[grafana/grafana#133037](https://github.com/grafana/grafana/pull/133037),
"Add catppuccin themes as a part of the experimental theme collection". It was
closed unmerged by the stale bot on 2026-11-10 without a review. It touched the
same files as the list below.

## Files

1. **`packages/grafana-data/src/themes/themeDefinitions/catppuccin_{latte,frappe,macchiato,mocha}.json`**
   (new). The four files in [`themes/`](themes), unchanged. Their ids are
   already `catppuccin_<flavor>`.
2. **`packages/grafana-data/src/themes/registry.ts`**. Import the four files
   and add them to `extraThemes`. The registry parses each with
   `NewThemeOptionsSchema` and registers it as an extra theme.
3. **`pkg/services/preference/themes_generated.go`**. Do not edit: run
   `go generate ./pkg/services/preference/` (`make build-go` depends on this
   file too). `generate_themes.go` reads the
   `themeDefinitions` folder and writes the list the preferences API validates
   against. Without it, saving the theme fails with "must match a configured
   theme" and `?theme=catppuccin_mocha` is ignored.
4. **`public/app/core/components/ThemeSelector/getSelectableThemes.ts`**. Add
   the four ids to `allowedExtraThemes`. This list decides what the profile
   page, the theme drawer and the command palette offer.
5. **`public/app/features/theme-playground/ThemePlayground.tsx`**. Import the
   four files and add them to `experimentalDefinitions`, so they can be picked
   as a base theme in the playground.
6. **Tests.** The earlier pull request added
   `ThemeSelector/getSelectableThemes.test.ts`; 13.4.0 has no test for that
   file. Run the theme tests in `packages/grafana-data/src/themes/` to see
   whether any of them counts or lists the registered themes.

## Things a reviewer is likely to ask

- **Which fields are set.** These definitions set more than the existing extra
  themes do: `visualization.palette` and `visualization.hues`, and under
  `components` the table, tag, badge, code editor, overlay and home-page
  colours. That is what keeps Grafana's built-in oranges and blues out, and it
  is also more surface to keep working as the schema changes.
- **Shade mapping.** Several named shades share a colour (see the README). A
  dashboard that separates series by `green` and `dark-green` loses that
  distinction.
- **Contrast.** Latte's green, peach and yellow are below 3:1 as text, and
  Grafana's colour-filled table cells pick white text on the dark flavors' red
  and blue. Neither can be fixed from a theme definition.
- **Provenance.** The colours are generated from catppuccin/palette (MIT) by
  `scripts/build.py`. Grafana keeps its definitions as hand-written JSON, so
  the script would stay here and the pull request would carry only its output.
- **Licence.** Grafana is AGPL-3.0 and its `CONTRIBUTING.md` requires a signed
  CLA before a pull request is accepted. The
  definitions here are original work generated from an MIT palette; nothing in
  this repository is copied from Grafana or from the earlier pull request.
- **Whether Catppuccin wants it.** An upstream theme carrying the Catppuccin
  name should be raised with the Catppuccin project first.

## Checking a build

With the files in place in a Grafana checkout:

```sh
go generate ./pkg/services/preference/
make run-frontend                 # fetches dependencies, rebuilds on change
make run                          # backend
```

Then pick each flavor under Profile → Preferences, reload to confirm the
preference was saved, and open `/theme-playground` to confirm all four are
offered as base themes.
