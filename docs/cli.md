# CLI behaviour

[Build Glyphbolt](../README.md#get-started) first. Run the examples from the repository root.

Run `glyphbolt` or `gbolt` with no arguments or `--version` to print the build description. Use `--help` or `-h` for commands. Run `gbolt banner --help` or `gbolt text --help` for rendering options. Supply one text argument, `--input FILE` or a pipe. Use `--` before text that starts with a dash. Empty input and missing interactive input fail without a prompt.

```sh
./gbolt text 'wide 界 and narrow i' --width 12
./glyphbolt text --input README.md --tab-width 4 --wrap char --ascii
./gbolt banner 'Hello!' --width 40 --text-anchor n
./gbolt banner 'Hello!' --fg '#ff8040' --bg blue --colour rgb
./glyphbolt completions bash
./gbolt completions zsh
```

- **Layout.** Width follows the output terminal or defaults to 80 columns. Set `--width` explicitly or use `--ignore-terminal` for stable dimensions. Height grows to fit unless you set `--height`. Tabs use input display columns before wrapping. The default `--wrap word` splits long words between graphemes. Use `char` to wrap at each character or `none` to reject overflow. Output omits trailing spaces.
- **Position.** `--text-anchor` places lines inside the canvas. `--canvas-anchor` positions the canvas inside the output terminal or an explicit `--viewport 80x24`. Both accept `nw`, `n`, `ne`, `w`, `c`, `e`, `sw`, `s` and `se`. The default is top left (`nw`). The viewport adds leading space without clipping or filling the rest of the terminal.
- **Limits.** Limit text to 1 MiB both before and after decoding. UTF-8 is the default. Use 1–4096 columns, 1–16384 rows, up to 1,048,576 cells and tab stops every 1–32 columns (default 4).
- **Unicode.** The original [MIT](../LICENSE) [banner font](../lib/font.blood) draws printable ASCII and frames other visible graphemes in [keycaps](banners.md#unicode-banners). Use `--ascii` with the built-in banner or `text` to replace each non-ASCII grapheme with `?`.
- **Colour.** Redirected terminal output and text files default to plain text. Recordings default to RGB. `--no-colour` forces plain output. Force ANSI output with `--colour 16` for the standard and bright colours, `--colour 256` for indexed colours or `--colour rgb` for truecolour. Automatic colour respects `NO_COLOR` and `TERM=dumb`. Set `--fg` or `--bg` to a named ANSI colour or a quoted `#RRGGBB` value. Input controls are removed. `--preserve-colour` reads the foreground and background from ANSI SGR sequences. An SGR reset restores the terminal default, including when the initial foreground or background was set with an option. Raw escapes never pass through.
- **Still exports.** Run `glyphbolt --export-formats` for output names. Use [`--format NAME`](exports.md) on text, banners, diagrams, images, drawing scripts and animation snapshots. The format sets the default colour mode. It ignores terminal dimensions.
- **Files.** `--output FILE` and `--record FILE` save instead of writing to stdout. A new file requires a filesystem with hard links for atomic creation. `--overwrite` can replace a regular file and preserves its POSIX permission bits. New files use mode 0666 subject to umask. Input, font, plugin and control file aliases and symbolic destinations are protected.
- **Completions.** Use `eval "$(gbolt completions bash)"` in Bash or `source <(gbolt completions zsh)` in Zsh after `compinit`. Each script registers both names.

Use [image --url URL](images.md#http-and-https-input) to fetch a single HTTP or HTTPS image. A positional image argument always names a local source.

Use [diagram](diagrams.md) to render local Mermaid flowcharts, sequences and entity relationships. It reports source lines on syntax errors. A width warning is a successful render. With `--json-errors` the warning includes `code` (`diagram_width`), `actual`, `target` and `message`.

For [timed drawings](drawing.md#timed-drawing), use `draw --play` to show explicit refreshes or `draw --step-ms 150` to show each drawing operation. `--loops` sets a finite pass count and `--frames` caps the whole run. The script runs once before any artwork appears. An `invalid_drawing` error includes the one-based source `line`.

For [text animation](animation.md), use `gbolt animate --help`. Run `gbolt animate --list-effects` for the built-in names. Run `gbolt animate --effect waves --help` to see the [setting for one effect](animation.md#built-in-effect-settings). Use `gbolt animate --plugin FILE --help` to discover the flags of a [local effect plugin](animation.md#local-effect-plugins). For the [interactive picker](animation.md#interactive-picker), add `--picker` with an ANSI terminal on stdin and stdout. Use `--effect slide,rain --frames 30 --loops 2` for two passes of 60 frames each. For [animated images and slides](images.md#playback-and-snapshots), use `gbolt image --help`. Pipes get a finite stream of frames. Use `--snapshot` for one frame and `--output` to save it. Continuous playback, alternate screen and timed holds require an ANSI terminal.

Use `--format gif` or `--format webp` to [save a finite animation](animation-encoding.md). Omit `--snapshot`. Choose a new `--output FILE` or redirect stdout. The default is one play. Use `--plays 0` to repeat the file forever.

Run `gbolt simulate --help` for [fire and the dripping BLOOD banner](simulations.md). Each mode generates its own frames. Set `--width`, `--height` and `--seed` for reproducible output. Only `simulate fire --interactive` reads arrow keys. Ctrl+C stops playback with SIGINT, normally reported by the shell as status 130.

To [save terminal frames](recordings.md), use `--record FILE` with `animate`, `simulate`, `draw --play`, `draw --step-ms N`, `image --play` or `image --slideshow-ms N`. Use `gbolt replay FILE` to play once or `gbolt replay --shuffle DIR --seed 7` for a directory of recordings. All selected files are validated before output.

Errors go to stderr. Add `--json-errors` for one object with a stable `code` and a human-readable `message`. An `invalid_plugin` error also gives the one-based `line` or zero for errors without a source line. Errors for one member of an [image batch](images.md#image-batches-and-layout) also include its one-based `image` number. For example, `./gbolt --json-errors --unknown` leaves stdout empty and exits with 2.

| Exit | Meaning | JSON codes |
| ---: | --- | --- |
| 0 | Success or a closed output pipe | Optional `diagram_width` warning |
| 1 | Cannot read input, fonts, plugins or control files, install, save or write output | `input_error`, `font_error`, `plugin_error`, `control_error`, `output_exists`, `output_error` |
| 2 | Bad arguments, invalid input, drawing, diagram or animation, unsupported fonts or images, or a layout or export that cannot fit | `invalid_arguments`, `invalid_input`, `invalid_drawing`, `invalid_diagram`, `unsupported_image`, `invalid_image`, `image_limit`, `image_layout`, `export_empty`, `export_limit`, `invalid_control`, `invalid_plugin`, `invalid_font`, `invalid_archive`, `font_selection`, `layout_error`, `animation_error`, `invalid_recording`, `recording_limit` |
