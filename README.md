# Rex Themes for Zed

All 41 color themes from the [Rex](https://rex.rs) terminal app, converted for use in [Zed](https://zed.dev) as a theme extension.

## Install as a dev extension

1. Open Zed.
2. Run `zed: install dev extension` from the command palette.
3. Select this directory.
4. Open the theme selector (`theme selector: toggle`) and pick any Rex theme.

## Or use locally

Copy any file from `themes/` into `~/.config/zed/themes/` and restart Zed.

## Themes

27 dark and 14 light themes, including Basalt Shore, Merino Dark/Light, Abyssal Trench, Neon Arcade, Cathode Amber, and the rest of the Rex lineup.

## Regenerating

`themes/` is generated from Rex's bundled design tokens:

```bash
python3 generate.py
```

By default this reads `themes.json` from the installed Rex.app. Pass a path to use another copy:

```bash
python3 generate.py /path/to/themes.json
```

UI surfaces and terminal colors come straight from Rex's semantic tokens and ANSI palette. Syntax colors are chosen per theme: each role keeps its hue family (keyword purple, string green, number amber, function blue, type teal), but the exact color is picked from the theme's palette plus light/dark variants to maximize separation and WCAG contrast, since fixed ANSI indices collide badly in muted or grayscale palettes.
