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

The generator maps Rex's semantic tokens and ANSI palette onto Zed's theme style fields (UI surfaces, syntax captures, terminal ANSI colors), blending translucent tokens over opaque backgrounds since Zed theme colors are opaque.
