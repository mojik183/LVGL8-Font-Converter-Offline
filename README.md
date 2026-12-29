# LVGL Font Converter — initial implementation

A lightweight Windows desktop GUI for generating LVGL 8 C fonts with the
official `lv_font_conv` engine. The GUI is built with PySide6.

## Current features

- Add multiple TTF, OTF, WOFF and WOFF2 font sources.
- Assign ranges separately to each source (important when merging text and icon fonts).
- Two character browser modes:
  - Unicode grid: browse codepoints in a selected Unicode block.
  - Font glyph browser: show only codepoints present in the selected font's cmap.
- Common Unicode blocks, including BMP Private Use Area `U+E000–U+F8FF`,
  icon-oriented `U+F000–U+F8FF`, and supplementary private-use areas.
- Select individual cells or multiple cells; adjacent codepoints are compacted into ranges.
- Paginated browsing for large blocks such as PUA, so the full block is accessible.
- Add custom decimal/hexadecimal ranges and `source=>destination` mappings.
- Optional literal `--symbols` character list.
- Output formats: LVGL C source, binary font, and glyph dump.
- Size, BPP 1–4, bitmap alignment, compression, prefilter, kerning,
  fast kerning, autohint, LCD, color info, symbols and debug options.
- Exact command preview, copy command, embedded live stdout/stderr console,
  stop conversion, exit code reporting.
- No terminal window is spawned by the application.

## Requirements

- Windows 10 or 11, 64-bit.
- Python 3.10+ for development.
- Node.js for the initial engine installation.
- Internet is needed only for the initial dependency installation unless
  you provide a pre-populated `engine/node_modules` and local Node runtime.

## Development setup

1. Install Python 3.10+ and Node.js.
2. Open this folder in Windows Explorer.
3. Run `run_windows.bat` to create a virtual environment, install Python
   dependencies, and launch the GUI.
4. Run `setup_engine.bat` once to install the pinned `lv_font_conv` 1.5.3
   package into the local `engine` directory.
5. Restart the app if it was already open.

The app searches for Node in this order:
- `runtime/node.exe` (recommended for portable/offline distribution)
- `node.exe` beside the project
- `LVFC_NODE` environment variable
- `node` on PATH

The engine is loaded from `engine/node_modules/lv_font_conv/lv_font_conv.js`.

## Fully offline distribution

For a truly self-contained offline Windows release:

1. On a build machine, install the pinned engine using `setup_engine.bat`.
2. Place a redistributable `node.exe` in `runtime/node.exe`.
3. Install Python requirements and build using `build_windows.bat`. The script adds the `app` directory to PyInstaller's module search path so `font_browser` and `converter` are included.
4. Launch `dist/LVGLFontConverter/LVGLFontConverter.exe` and distribute the entire `dist/LVGLFontConverter` folder. Distribute the application folder with the PyInstaller output, `engine`,
   and `runtime` directories. Do not assume the one-file executable alone
   contains the Node engine and runtime.
5. Test on a clean Windows machine with network disconnected.

The first-time setup scripts download dependencies. The running application
does not make network requests.

## Character selection notes

The Unicode grid can show codepoints that are not present in the font. Such
cells are dimmed and their tooltip indicates that they are absent. Selecting
one anyway lets `lv_font_conv` report the missing glyph. The font glyph browser
uses the font's cmap tables and lists mapped Unicode codepoints only.

The glyph grid displays up to 512 codepoints per page to keep it responsive.
Use the page controls to browse the complete selected block, including the
full BMP PUA and supplementary PUA ranges. Custom ranges are also available.

The `--range` syntax supports single values, ranges, comma-separated values,
and explicit source-to-output mappings. Each range is associated with the
font declared immediately before it in the generated command.

## Engine options and compatibility

The project pins `lv_font_conv` 1.5.3. The application exposes the documented conversion switches applicable to
the pinned engine and the LVGL 8 workflow. Output formats include `lvgl`,
`bin`, and `dump`. BPP values are 1, 2, 3 and 4; BPP 8 is not offered because
it is not a documented supported value for this engine version. LVGL 9.3+
`--stride` options are not included in this LVGL 8-focused UI. The removed
`--byte-align` switch is not included.

Some CLI options are conditional on engine version or output format. The
pinned engine's own `--help` output is authoritative. Advanced options not
represented as dedicated controls can be added to the command builder after
their exact semantics are verified.

## Known MVP limitations

- Font preview is a Unicode glyph grid, not a full typographic specimen renderer.
- The current glyph grid displays at most 512 codepoints at a time for large blocks.
- No persistent project/session files yet.
- No generated glyph bitmap inspector yet.
- No automatic font fallback discovery.
- No signed installer or code signing.
- A separate `.h` is not generated by the converter; LVGL output is a C source
  file that defines the font object.

## Build

```bat
run_windows.bat
setup_engine.bat
build_windows.bat
```

## License

The application scaffold is provided as an implementation starter. The
`lv_font_conv` engine is a separate upstream project; retain its license and
notices when redistributing it. See https://github.com/lvgl/lv_font_conv.
AI Assitant : OpenAI Chatgpt 
