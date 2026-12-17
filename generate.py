#!/usr/bin/env python3
"""Generate Zed theme files from Rex's SuperUI design tokens.

Reads a themes.json (default: the one bundled inside Rex.app) and writes one
Zed theme JSON per Rex theme into themes/, plus an extension.toml manifest.

Usage: python3 generate.py [path/to/themes.json]
"""

import colorsys
import json
import re
import sys
from pathlib import Path

REX_THEMES = (
    "/Applications/Rex.app/Contents/Resources/SuperUI_SuperDesignTokens"
    ".bundle/Contents/Resources/themes.json"
)

ROOT = Path(__file__).resolve().parent
THEMES_DIR = ROOT / "themes"

RGB_RE = re.compile(r"^(\d+)\s+(\d+)\s+(\d+)$")
RGBA_RE = re.compile(r"^rgb\(\s*(\d+)\s+(\d+)\s+(\d+)\s*(?:/\s*([\d.]+)\s*)?\)$")
HEX_RE = re.compile(r"^#([0-9a-fA-F]{6})$")


def parse_color(value: str):
    """Parse a cssVariables color value into (r, g, b, a) with 0-255 rgb."""
    value = value.strip()
    m = RGB_RE.match(value)
    if m:
        return (int(m[1]), int(m[2]), int(m[3]), 1.0)
    m = RGBA_RE.match(value)
    if m:
        return (int(m[1]), int(m[2]), int(m[3]), float(m[4]) if m[4] else 1.0)
    m = HEX_RE.match(value)
    if m:
        n = int(m[1], 16)
        return ((n >> 16) & 255, (n >> 8) & 255, n & 255, 1.0)
    raise ValueError(f"unrecognized color: {value!r}")


def to_hex(rgb) -> str:
    r, g, b, _ = rgb
    return f"#{r:02x}{g:02x}{b:02x}"


def hex_to_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(x))) for x in rgb)


def mix(h1: str, h2: str, t: float) -> str:
    return rgb_to_hex(tuple(a + t * (b - a) for a, b in zip(hex_to_rgb(h1), hex_to_rgb(h2))))


def rgb_dist(h1: str, h2: str) -> float:
    a, b = hex_to_rgb(h1), hex_to_rgb(h2)
    return (sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5) / 255


def wcag_contrast(h1: str, h2: str) -> float:
    def lum(h):
        def ch(c):
            c /= 255
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        r, g, b = map(ch, hex_to_rgb(h))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    l1, l2 = lum(h1), lum(h2)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)



def blend(fg, bg_hex: str) -> str:
    """Composite a possibly-translucent color over an opaque background."""
    r, g, b, a = fg
    br, bg_, bb = parse_color(bg_hex)[:3]
    return to_hex((
        round(r * a + br * (1 - a)),
        round(g * a + bg_ * (1 - a)),
        round(b * a + bb * (1 - a)),
        1.0,
    ))


def build_theme(rex: dict) -> dict:
    css = rex["cssVariables"]
    src = rex["source"]

    def c(name: str) -> str:
        return to_hex(parse_color(css[name]))

    def overlay(name: str, base: str) -> str:
        return blend(parse_color(css[name]), base)

    bg = c("--super-bg")
    sidebar = c("--super-sidebar")
    raised = c("--super-raised")
    pane = c("--super-pane")
    term_bg = c("--super-term-bg")
    border = c("--super-border")
    border_strong = c("--super-border-strong")
    scrollbar_hover = c("--super-scrollbar-hover")
    text = c("--super-text")
    text_secondary = c("--super-text-secondary")
    text_tertiary = c("--super-text-tertiary")
    accent = c("--super-accent")
    danger = c("--super-danger")
    success = c("--super-success")
    warning = c("--super-warning")
    info = c("--super-info")
    danger_bg = c("--super-danger-container")
    success_bg = c("--super-success-container")
    warning_bg = c("--super-warning-container")
    info_bg = c("--super-info-container")
    accent_bg = c("--super-accent-container")
    tt_fg = c("--super-tt-fg")
    tt_cursor = c("--super-tt-cursor")
    tt_sel = c("--super-tt-selection")
    tt_sel_fg = c("--super-tt-selection-foreground")

    ansi = src["ansi"]  # sRGB hex, 0-15
    purple = ansi[5]

    # Per-theme syntax selection: each role keeps its hue family (keyword
    # purple, string green, number amber, function blue, type teal), but the
    # exact color is chosen from the theme's palette plus light/dark variants
    # to maximize separation and contrast — fixed ANSI indices collide badly
    # in muted or grayscale palettes.
    fg_hex = src["foreground"]
    pool = list(ansi) + [accent, danger, success, warning, info]
    variants = list(dict.fromkeys(
        pool
        + [mix(x, fg_hex, 0.3) for x in pool]
        + [mix(x, bg, 0.3) for x in pool]
    ))
    # Hard readability gate: syntax colors must contrast with the editor
    # background; only fall back to the full pool if nothing qualifies.
    readable = [v for v in variants if wcag_contrast(v, pane) >= 3.0] or variants

    def role_score(cand: str, target_hue: float, chosen_colors) -> float:
        h, s, _ = colorsys.rgb_to_hsv(*(v / 255 for v in hex_to_rgb(cand)))
        hue_pen = min(abs((h * 360 - target_hue + 180) % 360 - 180) / 60.0, 3.0)
        if s < 0.12:  # near-gray: hue can't help, only lightness can
            hue_pen = 2.5
        sep = min((rgb_dist(cand, c) for c in chosen_colors), default=1.0)
        contrast_pen = max(0.0, 3.0 - wcag_contrast(cand, pane)) / 3.0
        return sep - 0.6 * hue_pen - 0.8 * contrast_pen

    targets = {"keyword": 285, "string": 130, "number": 45, "function": 210, "type": 175}
    chosen = {}
    for role, target_hue in targets.items():
        chosen[role] = max(
            readable,
            key=lambda cand: role_score(cand, target_hue, chosen.values()),
        )
    # Coordinate ascent: re-optimize each role against the others' final picks;
    # greedy order alone leaves close pairs in tight or grayscale palettes.
    for _ in range(4):
        improved = False
        for role in targets:
            others = [c for r, c in chosen.items() if r != role]
            best = max(readable, key=lambda cand: role_score(cand, targets[role], others))
            if best != chosen[role]:
                chosen[role] = best
                improved = True
        if not improved:
            break
    kw, st, num, fn, ty = (chosen[r] for r in ("keyword", "string", "number", "function", "type"))

    syntax = {
        "attribute": {"color": text},
        "boolean": {"color": num},
        "comment": {"color": text_tertiary},
        "comment.doc": {"color": text_tertiary},
        "constant": {"color": num},
        "constant.builtin": {"color": num},
        "constructor": {"color": fn},
        "embedded": {"color": text_secondary},
        "function": {"color": fn},
        "function.builtin": {"color": ty},
        "function.call": {"color": fn},
        "function.macro": {"color": kw},
        "keyword": {"color": kw},
        "keyword.coroutine": {"color": kw},
        "label": {"color": text_secondary},
        "link_text": {"color": accent},
        "link_uri": {"color": accent},
        "namespace": {"color": ty},
        "number": {"color": num},
        "operator": {"color": text_secondary},
        "preproc": {"color": kw},
        "property": {"color": text},
        "punctuation": {"color": text_secondary},
        "punctuation.bracket": {"color": text},
        "punctuation.delimiter": {"color": text_tertiary},
        "punctuation.special": {"color": text_secondary},
        "string": {"color": st},
        "string.escape": {"color": ty},
        "string.regex": {"color": st},
        "string.special": {"color": st},
        "symbol": {"color": text_secondary},
        "tag": {"color": text},
        "type": {"color": ty},
        "type.builtin": {"color": ty},
        "variable": {"color": text},
        "variable.builtin": {"color": text},
        "variable.member": {"color": text},
        "variable.parameter": {"color": text},
    }

    player_colors = [accent, danger, success, warning, info, purple]

    style = {
        "background": bg,
        "surface.background": sidebar,
        "elevated_surface.background": raised,
        "border": border,
        "border.variant": border_strong,
        "border.focused": accent,
        "border.selected": border_strong,
        "border.transparent": "transparent",
        "border.disabled": border,
        "element.background": sidebar,
        "element.hover": overlay("--super-hover", sidebar),
        "element.active": overlay("--super-selected", sidebar),
        "element.selected": overlay("--super-selected", sidebar),
        "element.disabled": text_tertiary,
        "ghost_element.background": "transparent",
        "ghost_element.hover": overlay("--super-hover", pane),
        "ghost_element.active": overlay("--super-selected", pane),
        "ghost_element.selected": overlay("--super-selected", pane),
        "ghost_element.disabled": text_tertiary,
        "text": text,
        "text.muted": text_secondary,
        "text.disabled": text_tertiary,
        "text.placeholder": text_tertiary,
        "text.accent": accent,
        "icon": text,
        "icon.muted": text_secondary,
        "icon.disabled": text_tertiary,
        "icon.placeholder": text_tertiary,
        "icon.accent": accent,
        "editor.background": pane,
        "editor.gutter.background": pane,
        "editor.foreground": text,
        "editor.active_line.background": overlay("--super-hover", pane),
        "editor.highlighted_line.background": overlay("--super-selected", pane),
        "editor.line_number": text_tertiary,
        "editor.active_line_number": text_secondary,
        "editor.indent_guide": border,
        "editor.indent_guide_active": border_strong,
        "editor.wrap_guide": border,
        "editor.active_wrap_guide": border_strong,
        "editor.invisible": text_tertiary,
        "editor.document_highlight.read_background": overlay("--super-accent-dim", pane),
        "editor.document_highlight.write_background": overlay("--super-accent-dim", pane),
        "editor.document_highlight.bracket_background": overlay("--super-accent-dim-subtle", pane),
        "editor.subheader.background": sidebar,
        "search.match_background": overlay("--super-accent-dim", pane),
        "drop_target.background": overlay("--super-accent-dim", pane),
        "tab_bar.background": bg,
        "tab.active_background": pane,
        "tab.inactive_background": bg,
        "title_bar.background": bg,
        "title_bar.inactive_background": bg,
        "status_bar.background": sidebar,
        "toolbar.background": sidebar,
        "panel.background": pane,
        "panel.focused_border": accent,
        "panel.indent_guide": border,
        "panel.indent_guide_active": border_strong,
        "panel.indent_guide_hover": border_strong,
        "pane.focused_border": accent,
        "pane_group.border": border,
        "scrollbar.track.background": bg,
        "scrollbar.track.border": "transparent",
        "scrollbar.thumb.background": border_strong,
        "scrollbar.thumb.border": "transparent",
        "scrollbar.thumb.hover_background": scrollbar_hover,
        "error": danger,
        "error.background": danger_bg,
        "error.border": danger,
        "warning": warning,
        "warning.background": warning_bg,
        "warning.border": warning,
        "info": info,
        "info.background": info_bg,
        "info.border": info,
        "hint": info,
        "hint.background": info_bg,
        "hint.border": info,
        "success": success,
        "success.background": success_bg,
        "success.border": success,
        "conflict": warning,
        "conflict.background": warning_bg,
        "conflict.border": warning,
        "created": success,
        "created.background": success_bg,
        "created.border": success,
        "modified": info,
        "modified.background": info_bg,
        "modified.border": info,
        "deleted": danger,
        "deleted.background": danger_bg,
        "deleted.border": danger,
        "renamed": accent,
        "renamed.background": accent_bg,
        "renamed.border": accent,
        "ignored": text_tertiary,
        "ignored.background": sidebar,
        "ignored.border": border,
        "hidden": text_tertiary,
        "hidden.background": sidebar,
        "hidden.border": border,
        "unreachable": text_tertiary,
        "unreachable.background": bg,
        "unreachable.border": border,
        "predictive": text_tertiary,
        "predictive.background": overlay("--super-hover", pane),
        "predictive.border": "transparent",
        "link_text.hover": accent,
        "syntax": syntax,
        "accents": player_colors,
        "players": [
            {
                "cursor": color,
                "background": blend(parse_color(color), pane),
                "selection": blend(parse_color(color), pane),
            }
            for color in player_colors
        ],
        "terminal.background": term_bg,
        "terminal.foreground": tt_fg,
        "terminal.bright_foreground": tt_sel_fg,
        "terminal.dim_foreground": text_secondary,
        "terminal.ansi.black": ansi[0],
        "terminal.ansi.red": ansi[1],
        "terminal.ansi.green": ansi[2],
        "terminal.ansi.yellow": ansi[3],
        "terminal.ansi.blue": ansi[4],
        "terminal.ansi.magenta": ansi[5],
        "terminal.ansi.cyan": ansi[6],
        "terminal.ansi.white": ansi[7],
        "terminal.ansi.bright_black": ansi[8],
        "terminal.ansi.bright_red": ansi[9],
        "terminal.ansi.bright_green": ansi[10],
        "terminal.ansi.bright_yellow": ansi[11],
        "terminal.ansi.bright_blue": ansi[12],
        "terminal.ansi.bright_magenta": ansi[13],
        "terminal.ansi.bright_cyan": ansi[14],
        "terminal.ansi.bright_white": ansi[15],
        "terminal.ansi.dim_black": ansi[8],
        "terminal.ansi.dim_red": ansi[9],
        "terminal.ansi.dim_green": ansi[10],
        "terminal.ansi.dim_yellow": ansi[11],
        "terminal.ansi.dim_blue": ansi[12],
        "terminal.ansi.dim_magenta": ansi[13],
        "terminal.ansi.dim_cyan": ansi[14],
        "terminal.ansi.dim_white": ansi[15],
    }

    return {
        "$schema": "https://zed.dev/schema/themes/v0.2.0.json",
        "name": rex["name"],
        "author": "nijaru (converted from Rex design tokens)",
        "themes": [
            {
                "name": rex["name"],
                "appearance": rex["appearance"],
                "style": style,
            }
        ],
    }


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(REX_THEMES)
    rex_themes = json.loads(source.read_text())

    THEMES_DIR.mkdir(exist_ok=True)
    for old in THEMES_DIR.glob("*.json"):
        old.unlink()

    manifest_paths = []
    for rex in rex_themes:
        theme = build_theme(rex)
        path = THEMES_DIR / f"{rex['id']}.json"
        path.write_text(json.dumps(theme, indent=2) + "\n")
        manifest_paths.append(f"themes/{rex['id']}.json")

    dark = sum(1 for t in rex_themes if t["appearance"] == "dark")
    light = len(rex_themes) - dark
    theme_lines = "".join(f'    "{p}",\n' for p in manifest_paths)
    manifest = f"""id = "rex-themes"
name = "Rex Themes"
version = "0.0.1"
schema_version = 1
description = "The {len(rex_themes)} color themes from the Rex terminal app ({dark} dark, {light} light), converted for Zed."
repository = "https://github.com/nijaru/zed-rex-themes"
authors = ["nijaru <nijaru7@gmail.com>"]
themes = [
{theme_lines}]
icon_themes = []
languages = []
capabilities = []

[lib]

[grammars]

[language_servers]

[context_servers]

[slash_commands]
"""
    (ROOT / "extension.toml").write_text(manifest)
    print(f"wrote {len(manifest_paths)} themes to {THEMES_DIR}")


if __name__ == "__main__":
    main()