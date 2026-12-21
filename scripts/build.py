#!/usr/bin/env python3
"""Generate the Grafana theme definitions and the plugin from the Catppuccin palette.

Reads palette/palette.json (catppuccin/palette, pinned) and writes:

  themes/catppuccin_<flavor>.json           one Grafana theme definition per flavor
  plugin/<plugin id>/module.js              the plugin, with the four definitions inlined

Run with --check to fail when the files on disk differ from what would be written.
Standard library only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PALETTE = ROOT / "palette" / "palette.json"
THEMES_DIR = ROOT / "themes"
PLUGIN_ID = "cburmeister-catppuccin-app"
PLUGIN_DIR = ROOT / "plugin" / PLUGIN_ID
MODULE_TEMPLATE = ROOT / "scripts" / "module.template.js"

FLAVORS = ("latte", "frappe", "macchiato", "mocha")

# Series colours for the "Classic palette" scheme, ordered so that neighbours differ in hue.
SERIES = (
    "green", "yellow", "blue", "peach", "red", "mauve", "teal",
    "pink", "sapphire", "maroon", "sky", "lavender", "flamingo", "rosewater",
)  # fmt: skip

# Grafana names five shades of six hues; dashboards store those names ("green",
# "semi-dark-red"). Catppuccin has one colour per hue, so each shade maps to the
# nearest accent, lightest first. Order: super-light, light, base, semi-dark, dark.
HUES = {
    "red": ("rosewater", "flamingo", "red", "maroon", "maroon"),
    "orange": ("peach", "peach", "peach", "peach", "peach"),
    "yellow": ("yellow", "yellow", "yellow", "yellow", "yellow"),
    "green": ("teal", "teal", "green", "green", "green"),
    "blue": ("sky", "sapphire", "blue", "blue", "lavender"),
    "purple": ("pink", "pink", "mauve", "mauve", "lavender"),
}
SHADES = ("super-light-{}", "light-{}", "{}", "semi-dark-{}", "dark-{}")

# A tag is small text on an accent. An accent is only used as a tag background
# when the flavor has a neutral colour that reaches this contrast ratio on it.
# All fourteen pass in the dark flavors; three pass in Latte.
TAG_MIN_CONTRAST = 4.0


def luminance(rgb: dict) -> float:
    def channel(value: int) -> float:
        v = value / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(rgb["r"]) + 0.7152 * channel(rgb["g"]) + 0.0722 * channel(rgb["b"])


def contrast(a: dict, b: dict) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def build_theme(flavor_id: str, flavor: dict) -> dict:
    colors = flavor["colors"]
    dark = flavor["dark"]
    c = {name: color["hex"] for name, color in colors.items()}

    def rgba(name: str, alpha: float) -> str:
        rgb = colors[name]["rgb"]
        return f"rgba({rgb['r']}, {rgb['g']}, {rgb['b']}, {alpha})"

    # Text on a filled accent (buttons, checkboxes, banners, tags): whichever
    # neutral colour of the flavor reads best on that accent.
    def on(accent: str) -> str:
        return max(("crust", "base", "text"), key=lambda n: contrast(colors[accent]["rgb"], colors[n]["rgb"]))

    def rich(name: str, accent: str) -> dict:
        return {
            "name": name,
            "main": c[accent],
            "text": c[accent],
            "border": c[accent],
            "contrastText": c[on(accent)],
        }

    # Latte's neutrals are closer to its background than the dark flavors' are,
    # so its muted text sits one step nearer to the body text.
    muted = c["subtext0"] if dark else c["subtext1"]
    faint = c["overlay2"] if dark else c["subtext0"]

    def badge(accent: str) -> dict:
        return {"text": c[accent], "background": rgba(accent, 0.15), "border": rgba(accent, 0.25)}

    tags = [
        {"background": c[accent], "text": c[on(accent)]}
        for accent in SERIES
        if contrast(colors[accent]["rgb"], colors[on(accent)]["rgb"]) >= TAG_MIN_CONTRAST
    ]

    return {
        "name": f"Catppuccin {flavor['name']}",
        "id": f"catppuccin_{flavor_id}",
        "colors": {
            "mode": "dark" if dark else "light",
            "border": {"weak": c["surface0"], "medium": c["surface1"], "strong": c["surface2"]},
            "text": {
                "primary": c["text"],
                "secondary": muted,
                "disabled": faint,
                "link": c["blue"],
                "maxContrast": c["text"],
            },
            "primary": rich("primary", "blue"),
            "secondary": {
                "name": "secondary",
                "main": c["surface0"] if dark else c["crust"],
                "shade": c["surface1"] if dark else c["surface0"],
                "transparent": rgba("text", 0.08),
                "text": c["text"],
                "contrastText": c["text"],
                "border": c["surface2"],
            },
            "tertiary": rich("tertiary", "mauve"),
            "accent": rich("accent", "mauve"),
            "info": rich("info", "blue"),
            "error": rich("error", "red"),
            "success": rich("success", "green"),
            "warning": rich("warning", "peach"),
            "background": {
                "canvas": c["crust"],
                "page": c["base"],
                "primary": c["base"],
                "secondary": c["surface0"] if dark else c["mantle"],
                "elevated": c["surface0"] if dark else c["base"],
            },
            "action": {
                "hover": rgba("text", 0.16 if dark else 0.12),
                "selected": rgba("text", 0.12 if dark else 0.08),
                "selectedBorder": c["mauve"],
                "focus": rgba("text", 0.16 if dark else 0.12),
                "hoverOpacity": 0.08,
                "disabledText": faint,
                "disabledBackground": rgba("text", 0.04),
                "disabledOpacity": 0.38,
            },
            "gradients": {
                "brandHorizontal": f"linear-gradient(270deg, {c['mauve']} 0%, {c['pink']} 100%)",
                "brandVertical": f"linear-gradient(0deg, {c['mauve']} 0%, {c['pink']} 100%)",
                "ai": f"linear-gradient(90deg, {c['mauve']}, {c['peach']})",
            },
            "scrollbar": c["surface2"],
            "contrastThreshold": 3,
            "hoverFactor": 0.03,
            "tonalOffset": 0.15,
        },
        "shadows": {
            "z1": f"0px 1px 2px {rgba('crust', 0.75) if dark else rgba('text', 0.2)}",
            "z2": f"0px 4px 8px {rgba('crust', 0.75) if dark else rgba('text', 0.2)}",
            "z3": f"0px 8px 24px {rgba('crust', 1) if dark else rgba('text', 0.18)}",
        },
        "visualization": {
            "hues": [
                {
                    "name": hue,
                    "shades": [
                        {"name": shade.format(hue), "color": c[accent]}
                        for shade, accent in zip(SHADES, accents, strict=True)
                    ],
                }
                for hue, accents in HUES.items()
            ],
            "palette": [c[name] for name in SERIES],
        },
        "components": {
            "codeEditor": {
                "keyword": c["mauve"],
                "controlKeyword": c["mauve"],
                "variable": c["text"],
                "type": c["yellow"],
                "function": c["blue"],
                "number": c["peach"],
                "string": c["green"],
                "operator": c["sky"],
                "regexp": c["pink"],
                "comment": faint,
                "heading": c["blue"],
                "link": c["blue"],
                "invalid": c["red"],
            },
            "overlay": {"background": rgba("crust", 0.6)},
            "textHighlight": {"background": c["yellow"], "text": c[on("yellow")]},
            "table": {
                "rowHoverBackground": c["surface0"] if dark else c["mantle"],
                "headerBackground": c["mantle"],
                "border": c["surface0"],
                "rowStripedBackground": c["mantle"],
                "rowSelectedBackground": c["surface1"] if dark else c["surface0"],
            },
            "tag": {"colors": tags},
            "home": {
                "background": {
                    "fade": c["mantle"],
                    "highlight": "transparent",
                    "right": rgba("mauve", 0.3),
                    "left": rgba("blue", 0.25),
                }
            },
            "badge": {
                "blue": badge("blue"),
                "red": badge("red"),
                "green": badge("green"),
                "orange": badge("peach"),
                "purple": badge("mauve"),
                "darkgrey": badge("overlay2"),
                "brand": {
                    "text": c[on("mauve")],
                    "background": f"linear-gradient(270deg, {c['mauve']} 0%, {c['pink']} 100%)",
                    "border": "transparent",
                },
            },
        },
    }


def render(palette: dict) -> dict[Path, str]:
    themes = {flavor: build_theme(flavor, palette[flavor]) for flavor in FLAVORS}
    files = {
        THEMES_DIR / f"catppuccin_{flavor}.json": json.dumps(theme, indent=2) + "\n"
        for flavor, theme in themes.items()
    }
    module = MODULE_TEMPLATE.read_text()
    module = module.replace("__PALETTE_VERSION__", palette["version"])
    module = module.replace("__THEMES__", json.dumps(themes, indent=2).replace("\n", "\n  "))
    files[PLUGIN_DIR / "module.js"] = module
    return files


def main(argv: list[str]) -> int:
    files = render(json.loads(PALETTE.read_text()))
    if "--check" in argv:
        stale = [p for p, text in files.items() if not p.exists() or p.read_text() != text]
        for path in stale:
            print(f"stale: {path.relative_to(ROOT)} (run: make build)", file=sys.stderr)
        return 1 if stale else 0
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
