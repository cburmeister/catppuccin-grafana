"""Checks on the generated theme definitions.

Run with `make test`. The Grafana schema is not kept in this repository: it is
downloaded once from the pinned Grafana tag, checked against a pinned hash and
cached in .cache/. Set GRAFANA_THEME_SCHEMA to a local copy to run offline.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import unittest
import urllib.request
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build  # noqa: E402

GRAFANA_VERSION = "13.4.0"
SCHEMA_URL = (
    f"https://raw.githubusercontent.com/grafana/grafana/v{GRAFANA_VERSION}"
    "/packages/grafana-data/src/themes/schema.generated.json"
)
SCHEMA_SHA256 = "8815e69e0c7027b73481882e39fd03236aa3d059ffb0e671a647c7f694049681"

PALETTE_VERSION = "1.8.0"
PALETTE_SHA256 = "4bc114bb6b3c9a9c9e156564aa84625aef32c5da514d9dd431cf1fcad433a05f"

HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
FUNCTIONAL = re.compile(r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\([^()]*\)")
RGB = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*[\d.]+\s*)?\)")
# What may be left of a value once its colours are taken out: gradient and
# shadow syntax, and the one keyword that is not a colour.
LEFTOVER_WORDS = {"linear-gradient", "deg", "px", "transparent"}
# Keys whose strings are names, not colours.
NAME_KEYS = {"name", "id", "mode"}


def load_schema() -> dict:
    local = os.environ.get("GRAFANA_THEME_SCHEMA")
    path = Path(local) if local else ROOT / ".cache" / f"grafana-{GRAFANA_VERSION}-theme-schema.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(SCHEMA_URL, timeout=30) as response:
            path.write_bytes(response.read())
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != SCHEMA_SHA256:
        raise AssertionError(f"{path} is not the Grafana {GRAFANA_VERSION} theme schema (sha256 {digest})")
    return json.loads(data)


def strings(node, key=None):
    """Yield (path key, string) for every string in a theme definition that is not a name."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield from strings(v, k)
    elif isinstance(node, list):
        for v in node:
            yield from strings(v, key)
    elif isinstance(node, str) and key not in NAME_KEYS:
        yield key, node


def palette_sets(flavor: dict) -> tuple[set, set]:
    colors = flavor["colors"].values()
    return {c["hex"].lower() for c in colors}, {(c["rgb"]["r"], c["rgb"]["g"], c["rgb"]["b"]) for c in colors}


def foreign_colours(value: str, hexes: set, triples: set) -> list[str]:
    """Return the parts of a theme value that are colours from outside the palette."""
    problems = []
    rest = value
    for call in FUNCTIONAL.findall(value):
        match = RGB.fullmatch(call)
        if not match or tuple(map(int, match.groups())) not in triples:
            problems.append(call)
        rest = rest.replace(call, " ")
    for found in HEX.findall(rest):
        if found.lower() not in hexes:
            problems.append(found)
        rest = rest.replace(found, " ")
    problems += sorted(set(re.findall(r"#|[a-zA-Z][a-zA-Z-]*", rest)) - LEFTOVER_WORDS)
    return problems


class ThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.palette = json.loads(build.PALETTE.read_text())
        cls.themes = {
            flavor: json.loads((build.THEMES_DIR / f"catppuccin_{flavor}.json").read_text())
            for flavor in build.FLAVORS
        }

    def test_palette_is_the_pinned_release(self):
        self.assertEqual(self.palette["version"], PALETTE_VERSION)
        self.assertEqual(hashlib.sha256(build.PALETTE.read_bytes()).hexdigest(), PALETTE_SHA256)

    def test_generated_files_are_current(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "build.py"), "--check"], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_definitions_validate_against_the_grafana_schema(self):
        validator = jsonschema.Draft7Validator(load_schema())
        for flavor, theme in self.themes.items():
            with self.subTest(flavor=flavor):
                errors = [f"{'/'.join(map(str, e.path))}: {e.message}" for e in validator.iter_errors(theme)]
                self.assertEqual(errors, [])

    def test_schema_check_rejects_a_bad_definition(self):
        # Guards the test above: the validator must be able to fail.
        validator = jsonschema.Draft7Validator(load_schema())
        bad = json.loads(json.dumps(self.themes["mocha"]))
        bad["colors"]["notAColor"] = "#ffffff"
        self.assertTrue(list(validator.iter_errors(bad)))

    def test_ids_modes_and_names(self):
        for flavor, theme in self.themes.items():
            with self.subTest(flavor=flavor):
                source = self.palette[flavor]
                self.assertEqual(theme["id"], f"catppuccin_{flavor}")
                self.assertEqual(theme["name"], f"Catppuccin {source['name']}")
                self.assertEqual(theme["colors"]["mode"], "dark" if source["dark"] else "light")

    def test_every_colour_comes_from_the_flavor_palette(self):
        for flavor, theme in self.themes.items():
            hexes, triples = palette_sets(self.palette[flavor])
            for key, value in strings(theme):
                with self.subTest(flavor=flavor, key=key, value=value):
                    self.assertEqual(foreign_colours(value, hexes, triples), [])

    def test_colour_check_rejects_colours_outside_the_palette(self):
        # Guards the test above: each of these forms must be caught.
        hexes, triples = palette_sets(self.palette["mocha"])
        for value in ("#ffffff", "rgba(1, 4, 9, 0.75)", "hsl(0 0% 0%)", "white", "0px 1px 2px #000"):
            with self.subTest(value=value):
                self.assertNotEqual(foreign_colours(value, hexes, triples), [])
        for value in ("#1e1e2e", "rgba(17, 17, 27, 0.6)", "transparent", "0px 1px 2px rgba(17, 17, 27, 0.75)"):
            with self.subTest(value=value):
                self.assertEqual(foreign_colours(value, hexes, triples), [])

    def test_series_palette_is_the_fourteen_accents(self):
        for flavor, theme in self.themes.items():
            accents = {c["hex"] for c in self.palette[flavor]["colors"].values() if c["accent"]}
            self.assertEqual(set(theme["visualization"]["palette"]), accents)
            self.assertEqual(len(theme["visualization"]["palette"]), 14)

    def test_text_contrast(self):
        # WCAG contrast ratios on the panel background. The floors are what the
        # palette allows: Latte's blue is the tightest at 4.34.
        floors = {"primary": 7.0, "secondary": 4.5, "disabled": 4.0, "link": 4.0}
        for flavor, theme in self.themes.items():
            by_hex = {c["hex"]: c["rgb"] for c in self.palette[flavor]["colors"].values()}
            background = by_hex[theme["colors"]["background"]["primary"]]
            for role, floor in floors.items():
                with self.subTest(flavor=flavor, role=role):
                    ratio = build.contrast(by_hex[theme["colors"]["text"][role]], background)
                    self.assertGreaterEqual(ratio, floor)
            for tag in theme["components"]["tag"]["colors"]:
                with self.subTest(flavor=flavor, tag=tag["background"]):
                    ratio = build.contrast(by_hex[tag["text"]], by_hex[tag["background"]])
                    self.assertGreaterEqual(ratio, build.TAG_MIN_CONTRAST)
            self.assertGreaterEqual(len(theme["components"]["tag"]["colors"]), 3)

    def test_plugin_embeds_the_definitions_and_is_wired_up(self):
        plugin = json.loads((build.PLUGIN_DIR / "plugin.json").read_text())
        self.assertEqual(plugin["id"], build.PLUGIN_ID)
        self.assertTrue(plugin["preload"])
        module = (build.PLUGIN_DIR / "module.js").read_text()
        start = module.index("var THEMES = ") + len("var THEMES = ")
        embedded, _ = json.JSONDecoder().raw_decode(module, start)
        self.assertEqual(embedded, self.themes)
        self.assertIn(build.PLUGIN_ID, (ROOT / "compose.yaml").read_text())
        self.assertIn(build.PLUGIN_ID, (ROOT / "provisioning" / "plugins" / "catppuccin.yaml").read_text())


if __name__ == "__main__":
    unittest.main()
