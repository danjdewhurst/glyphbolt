# Glyphbolt

Glyphbolt renders UTF-8 text, banners, scripted drawings and still images. Use the built-in ASCII font, FIGlet fonts or TOIlet fonts for banners. It is written in [Blood](https://github.com/anomalyco/blood). Use `glyphbolt` or its shorthand `gbolt`. Both commands work without a terminal.

```sh
printf 'Glyphbolt\n' | gbolt banner --width 80 --no-colour
```

```text
 ### #            #    #         #   #
#    #  #  # ###  ###  ###   ##  #  ###
# ## #  #  # #  # #  # #  # #  # #   #
#  # #   ### ###  #  # #  # #  # #   #
 ### ## ###  #    #  # ###   ##  ##  ##
```

## Designed for AI agents

Build the [CLI](#development-setup), then run this example from the repository root. It saves the banner once, compares it with stdout and checks that it contains only printable ASCII, newlines and at most 80 columns per line.

```sh
set -eu
tmp=$(mktemp -d)
printf 'Glyphbolt\n' | ./glyphbolt banner --width 80 --no-colour --output "$tmp/art.txt"
printf 'Glyphbolt\n' | ./gbolt banner --width 80 --no-colour | cmp "$tmp/art.txt" -
LC_ALL=C awk 'length > 80 || /[^ -~]/ { exit 1 } END { if (!NR) exit 1 }' "$tmp/art.txt"
```

The CLI refuses to overwrite an existing file unless you specify `--overwrite`. Use `--json-errors` for [machine-readable diagnostics](#cli-behaviour). See the [roadmap](ROADMAP.md) for the remaining work on images, animation and diagrams.

## Development setup

The [Blood workspace](workspace.blood) contains a host-independent [library](lib) and a [CLI](cli). Build `glyphbolt` in the repository root to enable the `gbolt` symlink on systems that support symbolic links.

Install [Blood](https://github.com/anomalyco/blood) and a compatible Clang compiler. Run these commands from the repository root. The workspace selects Blood 0.0.30 without changing your global default.

```sh
blood toolchain install 0.0.30
blood pkg fetch
blood check
blood lint
blood test
blood build cli.main --release -o ./glyphbolt
./glyphbolt --help
./gbolt --version
```

### CLI behaviour

Run either name with no arguments or `--version` to print the build description. Use `--help` or `-h` for commands. Run `gbolt banner --help` or `gbolt text --help` for rendering options. Supply one text argument, `--input FILE` or a pipe. Use `--` before text that starts with a dash. Empty input and missing interactive input fail without a prompt.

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
- **Limits.** Limit text to 1 MiB both before and after decoding. UTF-8 is the default. Use 1–4096 columns, 1–16384 rows, up to 1,048,576 cells and tab stops every 1–32 columns (default 4). The original [MIT](LICENSE) [banner font](lib/font.blood) covers printable ASCII. The built-in banner and `text --ascii` replace other visible graphemes with `?`.
- **Colour.** Redirected and saved output defaults to plain text. `--no-colour` forces plain output. `--colour 256` and `--colour rgb` force indexed and truecolour ANSI output. Automatic colour respects `NO_COLOR` and `TERM=dumb`. Set `--fg` or `--bg` to a named ANSI colour or a quoted `#RRGGBB` value. Input controls are removed. `--preserve-colour` reads the foreground and background from ANSI SGR sequences. An SGR reset restores the terminal default, including when the initial foreground or background was set with an option. Raw escapes never pass through.
- **Files.** `--output FILE` saves instead of writing to stdout. A new file requires a filesystem with hard links for atomic creation. `--overwrite` can replace a regular file and preserves its POSIX permission bits. New files use mode 0666 subject to umask. Input, font and control file aliases and symbolic destinations are protected.
- **Completions.** Use `eval "$(gbolt completions bash)"` in Bash or `source <(gbolt completions zsh)` in Zsh after `compinit`. Each script registers both names.

Errors go to stderr. Add `--json-errors` for one object with a stable `code` and a human-readable `message`. For example, `./gbolt --json-errors --unknown` leaves stdout empty and exits with 2.

| Exit | Meaning | JSON codes |
| ---: | --- | --- |
| 0 | Success or a closed output pipe | None |
| 1 | Cannot read input, fonts or control files, install, save or write output | `input_error`, `font_error`, `control_error`, `output_exists`, `output_error` |
| 2 | Bad arguments, invalid input or drawing, unsupported fonts or images, or a layout that cannot fit | `invalid_arguments`, `invalid_input`, `invalid_drawing`, `unsupported_image`, `invalid_image`, `image_limit`, `image_layout`, `invalid_control`, `invalid_font`, `invalid_archive`, `font_selection`, `layout_error` |

### External fonts

Try the original [Keycaps](examples/keycaps.tlf) sample under the repository's [MIT licence](LICENSE). These commands install a copy in a temporary directory and render from that copy.

```sh
set -eu
tmp=$(mktemp -d)
./gbolt fonts validate examples/keycaps.tlf
./gbolt fonts inspect examples/keycaps.tlf
./gbolt fonts install examples/keycaps.tlf --to "$tmp"
./gbolt fonts list "$tmp"
./gbolt fonts preview "$tmp" --sample Bolt --width 40
./gbolt banner --font "$tmp/keycaps.tlf" Bolt --width 20
```

```text
╭───╮╭───╮╭───╮╭───╮
│ B ││ o ││ l ││ t │
╰───╯╰───╯╰───╯╰───╯
```

Use `fonts list`, `inspect` or `preview` without a path for the built-in font. With a path, each command reads a file, ZIP pack or one directory of unpacked fonts. You may name a symlink to a directory explicitly. Directory scans skip links inside it, subdirectories and names outside the installation rules. Listing returns portable names without decoding the font text. Use `validate` to check the contents. A preview defaults to `Glyphbolt` and accepts up to 256 bytes of sample text. It limits output to 16 MiB and shares a budget of 33,554,432 expanded row bytes and positioned cells across all fonts. Validation stops at the first error. A structural error includes the affected line number.

Pass the path directly to `banner --font`. Glyphbolt detects ZIP data even in files named `.flf` or `.tlf`. For a pack, use `fonts list pack.zip`, then select an exact name with `banner --font pack.zip --font-entry NAME`. An explicit selection can render one UTF-8 font even if another uses a legacy encoding. The CLI never searches system directories or installs fonts implicitly.

- **Format.** Use UTF-8 FIGlet or TOIlet data. Each glyph needs rectangular rows in display columns. Fonts can have up to 128 rows per glyph, 16,384 glyph records and 131,072 glyph rows. Files with inconsistent widths, unsafe controls or invalid tags fail validation. Each grapheme maps to one character code. Missing or multi-code-point graphemes use the font's glyph zero or `?`. `--ascii` converts non-ASCII output to one `?` per column.
- **Spacing.** `--direction font|ltr|rtl`, `--horizontal` and `--vertical` default to the font's settings. Both axes accept `full` (no overlap), `fit` (remove empty space), `smush` (use the font's collision rules) or a decimal mask. Sum horizontal rule bits 1, 2, 4, 8, 16 and 32 or vertical bits 256, 512, 1024, 2048 and 4096 as defined by the [FIGfont specification](https://github.com/cmatsuoka/figlet/blob/202a0a8110650a943f1125f536b3bb455cf72ee1/figfont.txt). Zero selects universal smushing. Vertical fitting can collapse empty rows. Use `--vertical full` to keep every input line at full font height. Use `--show-hardblank` to show reserved spaces. DEL hardblanks become the printable `␡`. Layout limits also apply to work on overlapping letters.
- **Packs.** Use stored or deflated ZIP entries. Limits are 512 entries, 1 MiB each and 16 MiB total before and after decompression. These limits include non-font entries. Glyphbolt checks paths and checksums, rejects links and unsafe names, and flattens font paths. Case-insensitive duplicate font names fail. Finder resource forks under `__MACOSX/` are skipped after safety checks. Only `.flf` and `.tlf` files are installed. Keep the original pack and check its licence before redistribution.
- **Installation.** Specify `fonts install FILE --to DIR`. Use portable names of at most 255 bytes with ASCII letters, digits, spaces, parentheses, `+`, `-`, `_` and `.`. Names cannot start with a space, dot or hyphen, or use a reserved device name. All fonts and destinations are checked before writing. The directory can be new or existing. Each file is published separately and existing files are protected. An interruption or write failure can leave earlier files installed.

### Paragraphs and input encodings

Both `text` and `banner` keep input lines separate by default. Use `--paragraphs` to join consecutive nonblank lines with one space before wrapping. It preserves indentation on the first line and ignores spaces and tabs around a join. A blank line starts a new paragraph. Unlike FIGlet’s `-p`, indentation alone does not start one. A final newline adds no space, including in right-to-left banners.

Use `--blank-lines trim` to remove blank rows around the artwork or `squeeze` to also reduce internal gaps to one row. The default is `keep`. This runs after font fitting and before alignment. Use `--vertical full` with an external font to preserve gaps during fitting. Layout limits apply before trimming. Trimming an entirely blank result leaves zero rows unless you request a height.

```sh
printf 'One\ntwo\n\nthree\n' | ./gbolt banner --paragraphs --blank-lines squeeze
printf '\332\304\277\n' | ./gbolt text --encoding cp437

tmp=$(mktemp -d)
printf 'flc2a\nt a-z A-Z\n' > "$tmp/upper.flc"
./gbolt text --control "$tmp/upper.flc" 'Hello'
python3 tools/make_control.py shift-jis > "$tmp/jp.flc"
printf '\223\372\226\173\n' | ./gbolt text --control "$tmp/jp.flc"
```

- **Source bytes.** Use `--encoding utf8`, `latin1` or `cp437` for files and pipes. A text argument is always UTF-8. The [table generator](tools/make_control.py) uses Python 3.10+ standard codecs. Choose `hz`, `shift-jis` or `iso-2022-jp` once, then reuse the generated file with `--control`. The last example prints `日本`. Banners need a font with matching glyphs.
- **Rules.** Use one uncompressed FIGlet control file of up to 256 KiB. Write `t` with Latin-1 literals, escaped character codes or equal-length ranges, or use pairs of decimal, octal or hex numbers. Glyphbolt also reads adjacent escapes and escaped ranges without a leading `t`, as found in FIGlet’s `upper.flc`. FIGlet 2.2.5 ignores those unprefixed ranges. The first match wins. Use `f` to start another translation pass. Limits are eight passes and 65,536 expanded entries in total. The file may start with `flc2a`. Start a comment with `#`.
- **Encoding commands.** The last of `u` (UTF-8), `h` (HZ), `j` (Shift-JIS), `b` (double-byte) or `g` (ISO 2022 graphic sets) overrides `--encoding`. Map packed and private character codes to Unicode before rendering. The generated Japanese tables exclude vendor extensions such as CP932. The ISO 8859-8 left-to-right and right-to-left marks are dropped. Invalid sequences, missing packed-code mappings and rules that introduce terminal controls or other bidirectional controls fail. The decoder supports ISO 2022 designations and shifts, without enforcing every profile's switching rules.

### Filtering text and banners

Use `--filter` up to 16 times. Each filter sees the previous result. A border placed before a colour filter takes the same colours as the lettering. A border placed last uses the terminal default.

```sh
./gbolt banner Glyphbolt --filter border --filter rainbow --colour rgb
./gbolt banner Metallic --filter metallic --filter border --colour rgb
./gbolt text '↗  PATH' --filter rotate-45 --filter border --filter rainbow
printf '  left\n  right\n' | ./gbolt text --filter crop --filter mirror --filter border --ascii
```

- **Colour.** `rainbow` replaces foreground colours. `metallic` adds bands of steel, tinted by existing RGB foregrounds. Both keep background colours. Use `--colour 256` or `--colour rgb` to save ANSI artwork. Plain output skips colour filters.
- **Geometry.** `mirror` reflects left to right. `flip` reflects top to bottom. Use `rotate-N` with 0, 45, 90, 135, 180, 225, 270 or 315 degrees clockwise. Directional symbols turn when an equivalent exists. A diagonal turn makes a square of side width + height − 1. Quarter turns reserve two columns for each source row containing a wide character. Repeated turns can expand these rows. A zero-width space separates graphemes that would otherwise combine.
- **Margins.** `crop` trims all four blank margins and preserves painted backgrounds. Cropping a blank canvas gives a 0×0 grid. `border` adds a one-cell frame on each side. Use `--ascii` for an ASCII frame. Automatic width reserves space for borders and drops unused right padding with the default top-left anchors. An explicit `--width` sets the canvas size **before** filtering. Each intermediate canvas must fit the [layout limits](#cli-behaviour). The CLI positions the finished canvas in the viewport. A rotated result can exceed the terminal size. Try a smaller starting width.

### Drawing on a canvas

Use `gbolt draw` with one instruction per line. Run `gbolt draw --help` for the complete syntax. Try the [38×11 badge](examples/bolt.draw) or pipe a script to the CLI.

```sh
./gbolt draw --input examples/bolt.draw --colour rgb
./glyphbolt draw --input examples/bolt.draw --ascii --no-colour | cmp - benchmarks/drawing.txt
printf 'rect 0 0 9 3\ntext 2 1 e Hello\n' | ./gbolt draw
printf 'rect 0 0 9 3\ntext 2 1 e Hello\nshow\nquit\n' | ./gbolt draw --repl
```

```text
┌───────┐
│ Hello │
└───────┘
```

- **Coordinates.** The canvas starts at (0,0) and grows in all directions. X increases to the right and Y downwards. Dimensions count display columns and rows. Use `grow X Y W H` to reserve blank space. Output trims unpainted right margins. The terminal width does not rescale the artwork.
- **Ink.** Use `text X Y DIR TEXT` with any of the eight compass directions, such as `ne` for northeast. `line`, `rect` and `polygon` join matching line segments automatically. Supply a brush to repeat single-column characters along an outline. `fg` and `bg` set colours for future marks. Use a JSON string to preserve spaces or include a row break (`\n`) in a tile. Lines starting with `#` are comments.
- **Fills.** `background TILE` repeats behind the ink from (0,0). `fill X Y TILE` starts the tile at the seed and follows matching ink and style up, down, left and right. Painted spaces differ from untouched cells. Fill stays inside the canvas. Wide characters block it.
- **Copies.** `copy X Y W H DX DY mirror` pastes a left-to-right reflection at (DX,DY). The source must contain whole glyphs and fit inside the current bounds. Copies use a snapshot, so overlap is safe. Unpainted cells leave the destination intact. Use `flip` for top-to-bottom or `rotate-90`, `rotate-180` or `rotate-270` for clockwise rotation. Omit the mode for an unchanged copy.
- **Inspection.** `bounds` and `cell X Y` each write one JSON object to stderr. Bounds include `x`, `y`, `width` and `height`. Cells include `x`, `y`, `text` and `width`. Both halves of a wide glyph report the same text. Outside the canvas, text is null and width is zero. Inspection reports the original characters even with `--ascii`. With `--json-errors`, a failing instruction writes an `invalid_drawing` record with a one-based `line` number. A failed script publishes no artwork.
- **Live input.** Start `gbolt draw --repl` to use the same instructions interactively. `show` prints the current canvas. `quit` or end of input prints any pending changes once. Changing pen colours alone does not repeat a snapshot. With a terminal on stdin and stderr, a prompt follows syntax and coordinate errors. A pipe or `--json-errors` disables prompts and stops at the first error. Use a script without `--repl` for file input or output.
- **Limits.** A session accepts 1 MiB and 65,536 lines. Each grapheme can use up to 256 bytes. The [grid limits](#cli-behaviour) apply. Drawing has a budget of 8,388,608 units, including input bytes, stroke lengths, copied areas and the full canvas area per flood fill. `clear` resets artwork and colours and keeps the budget already spent. Live display is limited separately to 8,388,608 cells and 64 MiB of output across all snapshots.

### Converting images

Run `gbolt image FILE` or pipe an image to `gbolt image`. Try the original [Ridge landscape](examples/ridge.png), distributed under the [MIT licence](LICENSE).

```sh
./gbolt image --formats
./gbolt image examples/ridge.png --width 40 --ascii --no-colour
./glyphbolt image --width 80 --symbols half --colour rgb < examples/ridge.png
./gbolt image examples/ridge.png --width 80 --symbols braille --threshold 96
./gbolt image examples/ridge.png --width 80 --ramp ' .:+#@' --contrast 130
./gbolt image examples/ridge.png --width 72 --symbols braille --outline 12:32
./gbolt image examples/ridge.png --width 72 --ramp ' @' --dither diffusion
./gbolt image examples/ridge.png --width 80 --ascii --auto-contrast --dither noise --seed 42
tmp=$(mktemp -d)
./gbolt image examples/ridge.png --width 80 --output "$tmp/ridge.txt"
cmp "$tmp/ridge.txt" benchmarks/image.txt
./gbolt image examples/ridge.png --width 80 --colour 256 --output "$tmp/ridge.ansi"
```

- **Formats.** Read BMP, DDS, OpenEXR, Farbfeld, GIF, Radiance HDR, ICO, JPEG, PGM, PNG, PPM, QOI, TGA, TIFF, WebP and XWD. The decoder uses file signatures. Footerless TGA 1.0 requires a `.tga` filename. Take the first frame of a GIF or WebP and the first page of a TIFF. Later frames and pages are not decoded.
- **Orientation.** JPEG input uses the primary EXIF orientation before sizing or flipping. Use `--no-orient` for the stored pixels. Missing or malformed orientation metadata leaves the pixels unchanged. Colour profiles are ignored.
- **Size.** Without dimensions, fit the output terminal and leave a row for the prompt. Redirected, saved and `--ignore-terminal` output defaults to 80 columns. Set `--width` or `--height` to derive the other dimension. Set both to fit inside a box. Add `--stretch` to fill it exactly. `--cell-aspect 1:2` means a cell twice as tall as it is wide. Trailing blanks are omitted.
- **Symbols.** Plain output defaults to the `ascii` ramp. Use `--symbols dense` for more levels, `blocks` for shades, `half` for two samples per row or `braille` for eight dots per cell. `--threshold` sets the inclusive dot or monochrome half-block threshold (0–255, default 128). A custom `--ramp` has 2–64 printable single-column glyphs from least to most ink. Each can contain up to 16 bytes, including combining accents. `--ascii` rejects non-ASCII symbol choices.
- **Colour.** With colour enabled, the default `half` uses two colours per cell. `blocks` uses a solid block per sample. Force `--colour rgb` or `--colour 256` to save ANSI. Use `--palette greyscale` for grey tones. `--invert` reverses brightness for character and dot selection. It preserves RGB colours. Use `--flip-x` and `--flip-y` to mirror the image.
- **Sampling.** Each sample averages its source area with alpha weighting, using the encoded channel values. Fully transparent pixels contribute no colour. `--alpha-threshold` skips samples below a specified opacity (0–255, default 1). Zero opacity always stays blank. `--matte '#RRGGBB'` sets the background for partial opacity. It defaults to black or white with `--invert`. Set `--contrast` from 0 to 400 percent around mid-grey (default 100), then add `--brightness` from −255 to 255 (default 0).
- **Limits.** Read up to 16 MiB of encoded data. Allow 16,384 pixels per side and 16,777,216 pixels in total. Off-spec, truncated and excessively complex files can fail. The [grid limits](#cli-behaviour) apply to the output. Use a smaller bounding box for an extreme aspect ratio. Run `gbolt image --help` for the full command.

#### Image contrast, outlines and dithering

All three effects are off by default. They run in this order.

1. `--auto-contrast` stretches the visible brightness range after manual adjustments. It ignores the darkest and lightest 1% of samples when finding the range. Uniform images stay unchanged.
2. `--outline 32` traces the strongest part of each Sobel edge. Use `--outline 12:32` to keep weaker edges only where they connect to strong ones. Both thresholds are 1–255, low first. Edges use a 2×4 sample grid per cell, so Braille shows the finest detail. Outlines are monochrome. With ANSI output, `--invert` draws dark edges for a light background.
3. `--dither ordered` uses a repeating 4×4 pattern. `diffusion` spreads the error to neighbouring samples with alternating scan directions. `noise` uses an unsigned 64-bit `--seed` (default 0). Choose `--grain` from 1 to 16 for the tile size or diffusion spacing in samples (default 1). Set `--intensity` from 0 to 100 percent (default 100). Zero disables dithering.

Active dithering defaults to the ASCII ramp even on a colour terminal. It changes symbol selection and keeps sample colours. For shaded or half blocks, use `--no-colour` with dithering. For colour output, try a short ramp or Braille.

#### Supported image profiles

| Input | What Glyphbolt reads |
| --- | --- |
| PGM and Farbfeld | Plain P2 or binary P5 greyscale with maximum value 1–65535. Farbfeld uses straight RGBA16. Both convert to 8-bit channels. |
| XWD | X11 version 7 ZPixmap without an X offset. TrueColor with 8, 16, 24 or 32 bits per pixel, or an 8-bit indexed image. |
| DDS | Top level of one 2D texture. Masked RGB(A), BC1, BC2 and BC3, including DX10 RGBA8, BGRA8, BGRX8 and BC1–3 UNORM or sRGB. Declared mip levels must fit the file. No BC4–7, cubemaps, volumes or arrays. |
| ICO | Largest icon by area, then highest declared bit depth. PNG or uncompressed 1, 4, 8, 16, 24 or 32-bit Windows bitmap with a transparency mask. |
| Radiance HDR | RGBE, flat or run-length encoded. All scan directions. Uses the midpoint of each [Radiance quantisation interval](https://github.com/NREL/Radiance/blob/master/src/common/color.c). Very bright saturated colours can wash out. No XYZE or exposure adjustment. |
| OpenEXR | Version 2 single-part scanlines with contiguous chunks in increasing or decreasing Y order. Uncompressed, RLE, ZIPS or ZIP. Full-resolution RGB or Y with optional alpha. HALF, FLOAT and normalised UINT channels. No tiles, extra channels, deep data, PIZ, PXR24, B44 or DWA. |

HDR and OpenEXR assume linear sRGB, clip to the unit range and convert to sRGB bytes. OpenEXR returns the data window with straight alpha. It allows at most 4,096 attributes and 4,096 chunks. Each compressed ZIP stream allows eight DEFLATE blocks plus one per full 4 KiB of decoded data.

### Blood library

Use `glyphbolt.decode_text(bytes, .Utf8, rules)?` before layout to apply a control file. For repeated calls, compile it once with `glyphbolt.TextDecoder.new(.Utf8, rules)?`. Each `decoder.decode(bytes)?` starts with a fresh shift state. Use the renderer to filter terminal sequences before display. Set `paragraphs: true` or `blank_lines: .Trim` or `.Squeeze` in the render options.

The [library](lib) has no host capabilities. Call `glyphbolt.render` to get text or `glyphbolt.layout` to inspect the grid. Coordinates start at zero. The two columns of a wide glyph refer to the same cell. Out-of-bounds lookups return `None`.

```blood
let art = glyphbolt.render("Glyphbolt", font: .Banner, width: 80)?
let grid = glyphbolt.layout("界", width: 2)?
assert grid.width() == 2
assert grid.cell(2, 0).is_none()
```

Use `glyphbolt.parse_figfont(source)?` for an in-memory font. Pass the result to `glyphbolt.render_figfont(text, font, options)?` or `glyphbolt.layout_figfont(text, font, options)?`. An optional `FigOptions` argument controls spacing, direction and hardblanks. `glyphbolt.read_font_zip(bytes)?` checks and expands a pack into names and UTF-8 source strings. Parse each source before use. For name discovery alone, call `glyphbolt.list_font_zip(bytes)?`.

Transform a grid with `grid.filtered([.Crop, .Rotate(2), .Rainbow, .Border(false)])?`. This consumes the grid and returns a new one. The [filter API](lib/filters.blood) counts clockwise eighth-turns. Use `.Border(true)` for ASCII. Call `grid.fit_width()` first to discard unused right padding while keeping indentation and blank rows. Filters preserve viewport offsets. Call `grid.in_viewport(80, 24, .Centre)?` after filtering to recalculate them.

Use [`Canvas.new()`](lib/canvas.blood) to draw directly or [`Drawing.new()`](lib/drawing.blood) to execute one instruction at a time. `execute` returns an optional inspection record. Pass `true` to `grid` for ASCII. The snapshot starts at the top-left of the current bounds.

```blood
let drawing = glyphbolt.Drawing.new()
let _ = drawing.execute("rect 0 0 9 3")?
let _ = drawing.execute("text 2 1 e Hello")?
assert drawing.grid(true)?.to_text(.Plain) == "+-------+\n| Hello |\n+-------+\n"
```

Decode image bytes with [`decode_image`](lib/image_decode.blood) or use `decode_tga` for a known footerless TGA. Use `decode_image(bytes, false)` to ignore JPEG orientation. You can also supply a `PixelImage` with width and height in pixels and a row-major vector of straight RGBA8 bytes. The [sampler](lib/image_grid.blood) checks the buffer before use and returns a grid. The library defaults to 80 columns, an ASCII ramp and no colour. Set the palette before generating a coloured grid.

```blood
let pixels = glyphbolt.decode_image(bytes)?
let plain = pixels.to_grid(width: 80)?.to_text(.Plain)
let colour = pixels.to_grid(width: 80, symbols: .Half, palette: .Rgb)?.to_text(.Indexed)
let edges = pixels.to_grid(width: 72, symbols: .Braille, outline: .Hysteresis { low: 12, high: 32 })?.to_text(.Plain)
let dots = pixels.to_grid(width: 80, dither: .Noise(42), auto_contrast: true)?.to_text(.Plain)
```

#### Reusing fonts and rendering asynchronously

Keep a `FontCache` in a long-running program. Pass the result of `read_font_zip` to `preload`, or supply named strings. This example assumes `source` contains the [Keycaps font](examples/keycaps.tlf). The caller grants `.Scheduler` for the worker pool.

```blood
let cache = glyphbolt.FontCache.new()
cache.preload([glyphbolt.ArchivedFont { name: "keycaps", source }])?
if cache.get("keycaps") is .Some(font) {
    let opts = glyphbolt.Options { width: 40 }
    let direct = glyphbolt.render_figfont("Bolt", font, opts)?
    provide { std.tasks.PoolTasks } {
        glyphbolt.render_figfont_async("Bolt", font, opts, .{}) { move task =>
            // Other work can run here before joining.
            assert task.join()? == direct
        }
    }
}
assert cache.evict("keycaps")
cache.clear()
```

Keys are case-sensitive and use 1–255 bytes. A cache holds at most 32 fonts, 4 MiB of source data by input size and 262,144 decoded glyph and comment rows. It retains parsed fonts only. Decoded fonts can use more memory than their source. A failed batch leaves existing entries intact. Errors identify the zero-based input index and distinguish the font, source and row limits. Evict a key before reusing it. Lookups borrow the font for the render.

`render_async` has the same task interface for normal text and the built-in banner. Join the task or call `std.tasks.Task.cancel(move task)` inside the callback. A join returns the synchronous result or error. The task cannot escape its scope. Cancellation can still wait for CPU work to finish. A single short banner typically costs less to render synchronously. The CLI stays synchronous and does not create a cache or worker pool.

## Feature comparison

The tables describe the verified commands and library. See the [performance checks](benchmarks/README.md) for reproducible measurements.

[Banners and drawing](#banners-and-drawing) · [Images](#images) · [Animation](#animation) · [Diagrams](#diagrams) · [Sources](#sources)

✓ supported · ◐ limited · ✗ no built-in support found · ? unverified

The overview compares shared features. The tables below compare tools within each task. A tick can include a library API or an optional build dependency. Standard input means piped content for rendering. Auto width means the tool can read the terminal width. RGB means 24-bit terminal colour. Animation includes terminal playback and scripted redraws.

| Project | Main use | Standard input | Auto width | RGB | Animation | HTML export | Animated GIF export |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Glyphbolt** | Text, banners, drawings and images | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| FIGlet.js | Text banners | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| pyfiglet | Text banners | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| FIGlet | Text banners | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| TOIlet | Banner filters | ✓ | ✓ | ✗ | ✗ | ✓ | ✗ |
| Charcoal | Scripted drawing | ◐ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Chafa | Terminal graphics | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| AIC | Image conversion | ✓ | ✓ | ✓ | ◐ | ✗ | ◐ |
| Artem | Image conversion | ✗ | ✓ | ✓ | ✗ | ✓ | ✗ |
| bloodscii | Image conversion | ✗ | ✓ | ✓ | ✓ | ◐ | ◐ |
| bloodascii | Image conversion | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ |
| TTE | Text animation | ✓ | ✓ | ✓ | ✓ | ✗ | ✓ |
| Mermaid | Diagrams | ✓ | ✓ | ✓ | ✗ | ◐ | ✗ |
| Drip | Dripping banner | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| bloodflame | Fire simulation | ✗ | ✓ | ✓ | ✓ | ✗ | ✗ |

AIC = ascii-image-converter. TTE = TerminalTextEffects. Mermaid = mermaid-ascii. Drip = blood-lang-drip-demo.

- Charcoal scripts can read piped answers, but prompts appear on stdout. Mermaid’s web and library renderers can emit HTML colour spans for graph labels, not a complete document.
- AIC rejects GIFs with frames of different sizes. Bloodscii exports files in the browser.
- The TTE revision includes features absent from 0.15.0, including the editor, recording and playback, repeat, hold, alternate screen, PowerShell completion and GIF/WebP export. Image export needs extra dependencies.

### Banners and drawing

#### Fonts

| Feature | Glyphbolt | FIGlet.js | pyfiglet | FIGlet | TOIlet | Charcoal |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Render arbitrary text as large banners | ◐ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Load external FIGlet (.flf) fonts | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Load TOIlet (.tlf) fonts | ✓ | ◐ | ✓ | ✓ | ✓ | ✗ |
| Read ZIP-compressed font files directly | ✓ | ✗ | ✓ | ✓ | ✓ | ✗ |
| List available fonts | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Inspect font metadata or comments | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Preview a sample in every font | ✓ | ✗ | ◐ | ✓ | ✗ | ✗ |
| Check font files for structural errors with a dedicated utility | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Install individual fonts or font packs from the CLI | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ |
| Parse a font from an in-memory string | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Preload fonts and clear the font cache | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Load fonts in a browser | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Render banners synchronously or asynchronously | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |

Glyphbolt's five-row built-in font covers printable ASCII. External fonts support [additional character codes](#external-fonts), including Unicode tags. Multi-code-point graphemes and missing characters use a fallback.

FIGlet enables TLF by default. FIGlet.js parses uncompressed TLF data, but its loader looks for `.flf` files. TOIlet uses libcaca for spacing and needs zlib support in libcaca for ZIP fonts. The pyfiglet preview script ships in the source tree only.

#### Text layout

| Feature | Glyphbolt | FIGlet.js | pyfiglet | FIGlet | TOIlet | Charcoal |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Use font-defined horizontal kerning and smushing | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Override horizontal spacing and overlap modes | ✓ | ✓ | ✗ | ✓ | ✓ | ✗ |
| Choose individual smushing rules by bitmask | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Adjust vertical fitting and smushing between lines | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Show hardblank markers in rendered output | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Override left-to-right or right-to-left banner direction | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Align banners left, centre or right | ✓ | ✗ | ✓ | ✓ | ✗ | ✗ |
| Wrap banners to a specified column count | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Switch between word and character wrapping | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Join line breaks within paragraphs before rendering | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Remap characters with .flc control files | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Read HZ, Shift-JIS and ISO 2022 input | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Strip or normalise blank lines around a banner | ✓ | ✗ | ✓ | ✗ | ✓ | ✗ |
| Set banner foreground and background with RGB values | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ |
| Set named ANSI foreground and background colours | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ |

Glyphbolt reads HZ, Shift-JIS and ISO 2022 through [control files](#paragraphs-and-input-encodings). The supplied generator covers HZ, standard Shift-JIS and ISO-2022-JP.

#### Filters and drawing

Use [`text --filter`](#filtering-text-and-banners) for the normal-size lettering that TOIlet calls `term`. Glyphbolt reads the text directly. It needs no font file.

| Feature | Glyphbolt | FIGlet.js | pyfiglet | FIGlet | TOIlet | Charcoal |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Apply a rainbow colour filter | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Apply a metallic colour filter | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Chain named filters in a specified order | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Filter normal-size text using the `term` font | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Mirror output horizontally | ✓ | ✗ | ✓ | ✗ | ✓ | ✓ |
| Flip output vertically | ✓ | ✗ | ✓ | ✗ | ✓ | ✓ |
| Rotate output by a quarter turn | ✓ | ✗ | ✗ | ✗ | ✓ | ✓ |
| Rotate the canvas in 45° increments | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Trim empty canvas margins | ✓ | ✗ | ◐ | ✗ | ✓ | ◐ |
| Add a border to rendered output | ✓ | ✗ | ✗ | ✗ | ✓ | ◐ |
| Export IRC colour codes | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Export banners as SVG or TGA | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Export PostScript, troff or BBCode | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| List available export formats | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Script drawings on an expandable character canvas | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Print in multiple directions, including diagonals | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Draw rectangles and polygons | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Flood-fill regions with text | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Set a repeating background pattern | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Copy the canvas or overlap it with a reflection or rotation | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Transform glyph shapes during reflection | ✓ | ✗ | ✓ | ✗ | ✓ | ✓ |
| Inspect neighbouring cells in a script | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Animate a canvas with timed refresh loops | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Step through drawing operations with a timed delay | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Experiment in a drawing REPL | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |

Glyphbolt uses its own [drawing instructions](#drawing-on-a-canvas). Use `cell` with explicit coordinates to inspect neighbours. Reflections transform supported directional symbols and leave other glyphs unchanged.

TOIlet can crop all four margins and apply a border. The pyfiglet option strips blank rows. Charcoal scripts can trim right padding, crop to a specified size and draw a frame manually.

### Images

#### Input and formats

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Raster images to ASCII | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Documented image conversion library API | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Multiple input files per invocation | ✗ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Fetch HTTP or HTTPS images | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| Read file lists with newline or NUL separators | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| PNG and JPEG input | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| GIF input | ✓ | ✓ | ◐ | ✓ | ✓ | ✓ |
| WebP and TIFF input | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| BMP input | ✓ | ◐ | ✓ | ✓ | ✓ | ✓ |
| QOI input | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ |
| PPM input | ✓ | ◐ | ✗ | ✓ | ✓ | ✓ |
| PGM input with 16-bit samples | ✓ | ◐ | ✗ | ✓ | ✗ | ✓ |
| SVG input | ✗ | ✓ | ✗ | ✗ | ◐ | ✗ |
| AVIF and HEIF input | ✗ | ✓ | ✗ | ✗ | ◐ | ✗ |
| JPEG XL input | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| X Window Dump input | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Apply JPEG EXIF orientation to local files | ✓ | ✓ | ✗ | ✓ | ✓ | ✗ |
| Live refresh when input file changes | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| TGA input | ✓ | ◐ | ✗ | ✓ | ◐ | ◐ |
| OpenEXR and Radiance HDR input | ◐ | ◐ | ✗ | ✓ | ✗ | ✗ |
| Farbfeld input | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| DDS and ICO input | ◐ | ◐ | ✗ | ✓ | ✗ | ✗ |

- Glyphbolt combines the Blood 0.0.30 image package with local decoders. See [formats and limits](#converting-images) and [supported image profiles](#supported-image-profiles).
- Chafa can use optional codecs. Its macOS ImageIO fallback accounts for the ◐ marks above. ImageIO decoded sample files for each of those formats on macOS 26.7.3, including 16-bit PGM. Other system versions may differ.
- Both Blood tools use a decoder that detects TGA 2.0 files with a footer. Bloodscii can also fall back to the browser for formats such as SVG and AVIF. HEIF support depends on the browser.
- GIF input can mean reading only the first frame. AIC needs `--only-save` to mix GIFs with stills or process several GIFs together.

#### Characters and detail

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Match cell shapes to glyphs | ✗ | ✓ | ✗ | ✗ | ✓ | ✗ |
| Map brightness directly to a user-defined character ramp | ✓ | ✗ | ✓ | ✓ | ✗ | ✓ |
| Choose a custom set of characters | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Built-in character set presets | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Combine or subtract symbol classes | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Independent fill symbols for gradients | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Import glyph shapes from fonts at runtime | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Repeat supplied text across the image | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Braille dot rendering | ✓ | ✓ | ✓ | ✗ | ✓ | ✗ |
| Adjustable Braille dot threshold | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ |
| Block, sextant and octant symbol sets | ◐ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Ordered dithering | ✓ | ✓ | ✗ | ✗ | ✓ | ✗ |
| Error diffusion dithering | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Noise dithering | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Dither grain size and intensity controls | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Outline extraction | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Hysteresis filter for outlines | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Adjust brightness and contrast independently | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Stretch contrast automatically using a histogram | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Reverse brightness or adapt to a light background | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Flip horizontally or vertically | ✓ | ✗ | ✓ | ✓ | ✗ | ✗ |

Glyphbolt supports shaded and half blocks. Sextants and octants are pending.

For custom character sets, bloodscii reduces text to printable ASCII. Bloodascii indexes bytes and AIC uses byte offsets, so use ASCII for reliable results in both.

Bloodscii uses ordered dithering for Braille. AIC offers Floyd–Steinberg dithering for Braille.

#### Colour and layout

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| 256-colour terminal output | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Basic ANSI palette (8 or 16 colours) | ✗ | ✓ | ✗ | ✓ | ✓ | ✗ |
| Colour the cell background from the image | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Fixed foreground colour | ✗ | ◐ | ✓ | ✗ | ✗ | ✗ |
| Render without colour | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Greyscale RGB output | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ |
| Green, amber and sepia palettes | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Choose average or median cell colour | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| RGB or DIN99d quantisation | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Adjustable transparency threshold | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Set width or maximum output columns | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Set height and derive width from the aspect ratio | ✓ | ✓ | ✓ | ◐ | ✗ | ✗ |
| Set both width and height in cells | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Stretch without preserving aspect ratio | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Set character cell aspect ratio | ✓ | ✓ | ✗ | ✓ | ✗ | ✗ |
| Centre horizontally and vertically | ✗ | ✓ | ✗ | ✓ | ✗ | ✗ |
| Grid of images | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Filename labels with optional links | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Reserve terminal margins | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Decorative frame around image | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |

Chafa’s `--fg` describes the display palette in two-colour and uncoloured modes. It does not force the terminal foreground colour. Artem defaults to 80 columns. Its `--width` and `--height` options use terminal dimensions and require a detectable terminal size.

#### Playback and files

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Play animated GIFs in the terminal | ✗ | ✓ | ◐ | ✗ | ✓ | ✗ |
| Animated PNG playback | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Animated AVIF playback | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Animated JPEG XL playback | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Animated WebP playback | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Choose still output for an animation | ✗ | ✓ | ✗ | ✗ | ✓ | ✗ |
| Playback speed or frame rate override | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Timed slideshow | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Save plain text without shell redirection | ✓ | ✗ | ✓ | ✓ | ◐ | ✗ |
| Export ANSI file without shell redirection | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Export SVG | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Export PNG | ✗ | ✗ | ✓ | ✗ | ◐ | ✗ |
| Choose font and background colour for raster exports | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |

AIC supports background alpha for PNG and RGB backgrounds for GIF. When stdout is redirected, Artem may need `CLICOLOR_FORCE=1` to retain colour in ANSI and SVG files.

#### Terminal protocols and performance

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Stream images via Kitty graphics protocol | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Stream images via iTerm2 graphics protocol | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Sixel output | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Graphics passthrough for tmux and screen | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Probe terminal capabilities interactively | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Control escape sequence compression | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Set CPU thread limit | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Set conversion effort or quality budget | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Use relative cursor positioning | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Limit disruptive escape sequences in polite mode | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Clear the screen before each file | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Set viewport dimensions separately from image dimensions | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Toggle image preprocessing | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Provide shell completion scripts | ✓ | ✓ | ✗ | ✓ | ✗ | ✗ |

#### Browser tools

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Local browser renderer using WebAssembly | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Paste or drop an image in the browser | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Live camera conversion in browser | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Record camera as animated ASCII GIF in browser | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Copy text to clipboard in browser | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |

### Animation

#### Text and canvas controls

| Feature | Glyphbolt | TTE | Mermaid | Drip | bloodflame |
| --- | :---: | :---: | :---: | :---: | :---: |
| Read text from a file | ✓ | ✓ | ✓ | ✗ | ✗ |
| Set canvas width or graph width target | ✓ | ✓ | ✓ | ✗ | ✗ |
| Set canvas height | ✓ | ✓ | ✗ | ✗ | ✗ |
| Set text and canvas anchors independently | ✓ | ✓ | ✗ | ✗ | ✗ |
| Wrap input text | ✓ | ✓ | ✗ | ✗ | ✗ |
| Set tab width | ✓ | ✓ | ✗ | ✗ | ✗ |
| Ignore terminal dimensions | ✓ | ✓ | ✗ | ✗ | ✗ |
| Disable colour via CLI flag | ✓ | ✓ | ✗ | ✓ | ✗ |
| Force ASCII drawing characters via CLI | ✓ | ✗ | ✓ | ✓ | ✗ |
| Force xterm 256-colour output | ✓ | ✓ | ✗ | ✗ | ✗ |
| Preserve ANSI colours from input | ✓ | ✓ | ✗ | ✗ | ✗ |
| Declare the terminal background colour for fades | ✗ | ✓ | ✗ | ✗ | ✗ |
| Choose gradient stops, step counts and direction | ✗ | ✓ | ✗ | ✗ | ✗ |

Glyphbolt exposes these controls for static text and banners. Input colour support covers standard, bright, indexed and RGB foreground and background SGR with semicolon or colon separators.

#### Playback and effects

| Feature | Glyphbolt | TTE | Mermaid | Drip | bloodflame |
| --- | :---: | :---: | :---: | :---: | :---: |
| Change frame rate via CLI | ✗ | ✓ | ✗ | ✓ | ✗ |
| Choose a random seed via CLI | ✗ | ✓ | ✗ | ✓ | ✗ |
| Run continuously | ✗ | ✓ | ✗ | ✓ | ✓ |
| Limit frame count via CLI | ✗ | ✗ | ✗ | ✓ | ✗ |
| Render one mid-animation snapshot via the CLI | ✗ | ✗ | ✗ | ✓ | ✗ |
| Animate inline without switching screens | ✗ | ✓ | ✗ | ✗ | ✗ |
| Animate in the alternate screen | ✗ | ✓ | ✗ | ✓ | ✓ |
| Select a random effect from an inclusion or exclusion list | ✗ | ✓ | ✗ | ✗ | ✗ |
| Repeat effects a set number of times | ✗ | ✓ | ✗ | ✗ | ✗ |
| Reuse the canvas for successive effects | ✗ | ✓ | ✗ | ✗ | ✗ |
| Hold the final frame | ✗ | ✓ | ✗ | ✗ | ✗ |
| Suppress the final newline | ✗ | ✓ | ✗ | ✗ | ✗ |
| Use an interactive effect picker | ✗ | ✓ | ✗ | ✗ | ✗ |
| Edit text and step through frames interactively | ✗ | ✓ | ✗ | ✗ | ✗ |
| Generate shell completions | ✓ | ✓ | ✓ | ✗ | ✗ |
| Load custom effect plugins | ✗ | ✓ | ✗ | ✗ | ✗ |
| Configure effects through generated CLI flags | ✗ | ✓ | ✗ | ✗ | ✗ |
| Iterate rendered frames from a library | ✗ | ✓ | ✗ | ✗ | ✗ |
| Animate characters along waypoints and curves | ✗ | ✓ | ✗ | ✗ | ✗ |
| Set movement easing | ✗ | ✓ | ✗ | ✗ | ✗ |
| Sequence symbol and colour changes in scenes | ✗ | ✓ | ✗ | ✗ | ✗ |
| Trigger callbacks on path and scene events | ✗ | ✓ | ✗ | ✗ | ✗ |
| Save and replay terminal frame recordings | ✗ | ✓ | ✗ | ✗ | ✗ |
| Shuffle a directory of recordings | ✗ | ✓ | ✗ | ✗ | ✗ |
| Export animated WebP | ✗ | ✓ | ✗ | ✗ | ✗ |
| Animate arbitrary input text | ✗ | ✓ | ✗ | ✗ | ✗ |

Drip renders inline only for a single snapshot. Its banner text is fixed. Bloodflame seeds its simulation internally.

#### Simulations

| Feature | Glyphbolt | TTE | Mermaid | Drip | bloodflame |
| --- | :---: | :---: | :---: | :---: | :---: |
| Pulse a fixed BLOOD banner with a heartbeat | ✗ | ✗ | ✗ | ✓ | ✗ |
| Simulate stretching drips and falling droplets | ✗ | ✗ | ✗ | ✓ | ✗ |
| Animate splash ripples and a filling blood pool | ✗ | ✗ | ✗ | ✓ | ✗ |
| Simulate rising fire with heat diffusion and cooling | ✗ | ✗ | ✗ | ✗ | ✓ |
| Map heat to characters and background glow | ✗ | ✗ | ✗ | ✗ | ✓ |
| Animate drifting sparks above the fire | ✗ | ✗ | ✗ | ✗ | ✓ |
| Adjust fire intensity with arrow keys | ✗ | ✗ | ✗ | ✗ | ✓ |
| Resize the active simulation with the terminal | ✗ | ✗ | ✗ | ✗ | ✓ |

<details>
<summary>Individual text effects (37)</summary>

#### Effect names

| Feature | Glyphbolt | TTE | Mermaid | Drip | bloodflame |
| --- | :---: | :---: | :---: | :---: | :---: |
| beams | ✗ | ✓ | ✗ | ✗ | ✗ |
| binarypath | ✗ | ✓ | ✗ | ✗ | ✗ |
| blackhole | ✗ | ✓ | ✗ | ✗ | ✗ |
| bouncyballs | ✗ | ✓ | ✗ | ✗ | ✗ |
| bubbles | ✗ | ✓ | ✗ | ✗ | ✗ |
| burn | ✗ | ✓ | ✗ | ✗ | ✗ |
| colorshift | ✗ | ✓ | ✗ | ✗ | ✗ |
| crumble | ✗ | ✓ | ✗ | ✗ | ✗ |
| decrypt | ✗ | ✓ | ✗ | ✗ | ✗ |
| errorcorrect | ✗ | ✓ | ✗ | ✗ | ✗ |
| expand | ✗ | ✓ | ✗ | ✗ | ✗ |
| fireworks | ✗ | ✓ | ✗ | ✗ | ✗ |
| highlight | ✗ | ✓ | ✗ | ✗ | ✗ |
| laseretch | ✗ | ✓ | ✗ | ✗ | ✗ |
| matrix | ✗ | ✓ | ✗ | ✗ | ✗ |
| middleout | ✗ | ✓ | ✗ | ✗ | ✗ |
| orbittingvolley | ✗ | ✓ | ✗ | ✗ | ✗ |
| overflow | ✗ | ✓ | ✗ | ✗ | ✗ |
| pour | ✗ | ✓ | ✗ | ✗ | ✗ |
| print | ✗ | ✓ | ✗ | ✗ | ✗ |
| rain | ✗ | ✓ | ✗ | ✗ | ✗ |
| randomsequence | ✗ | ✓ | ✗ | ✗ | ✗ |
| rings | ✗ | ✓ | ✗ | ✗ | ✗ |
| scattered | ✗ | ✓ | ✗ | ✗ | ✗ |
| slice | ✗ | ✓ | ✗ | ✗ | ✗ |
| slide | ✗ | ✓ | ✗ | ✗ | ✗ |
| smoke | ✗ | ✓ | ✗ | ✗ | ✗ |
| spotlights | ✗ | ✓ | ✗ | ✗ | ✗ |
| spray | ✗ | ✓ | ✗ | ✗ | ✗ |
| swarm | ✗ | ✓ | ✗ | ✗ | ✗ |
| sweep | ✗ | ✓ | ✗ | ✗ | ✗ |
| synthgrid | ✗ | ✓ | ✗ | ✗ | ✗ |
| thunderstorm | ✗ | ✓ | ✗ | ✗ | ✗ |
| unstable | ✗ | ✓ | ✗ | ✗ | ✗ |
| vhstape | ✗ | ✓ | ✗ | ✗ | ✗ |
| waves | ✗ | ✓ | ✗ | ✗ | ✗ |
| wipe | ✗ | ✓ | ✗ | ✗ | ✗ |

</details>

### Diagrams

#### Web interface and flowcharts

| Feature | Glyphbolt | Mermaid |
| --- | :---: | :---: |
| Host a browser-based diagram renderer | ✗ | ✓ |
| Render diagrams over HTTP with result caching | ✗ | ✓ |
| Detect Mermaid diagram type | ✗ | ✓ |
| Print a diagram title from YAML frontmatter | ✗ | ✓ |
| Render Mermaid graphs and flowcharts | ✗ | ✓ |
| Choose left-to-right or top-down layout | ✗ | ✓ |
| Set horizontal and vertical node spacing | ✗ | ✓ |
| Set padding inside node borders | ✗ | ✓ |
| Compact graph spacing to a width target and warn on overflow | ✗ | ✓ |
| Show graph coordinates | ✗ | ✓ |
| Route labelled edges around nodes | ✗ | ✓ |
| Draw dotted, thick, open, circle-ended and cross-ended edges | ✗ | ✓ |
| Parse chained edges and grouped endpoints | ✗ | ✓ |
| Colour graph node labels with Mermaid classes | ✗ | ✓ |
| Draw framed subgraphs including isolated nodes | ✗ | ✓ |

#### Sequence diagrams

| Feature | Glyphbolt | Mermaid |
| --- | :---: | :---: |
| Render Mermaid sequence diagrams | ✗ | ✓ |
| Declare actors and participant aliases | ✗ | ✓ |
| Group participants in labelled boxes | ✗ | ✓ |
| Create and destroy participants during a sequence | ✗ | ✓ |
| Highlight active lifelines, including nested activations | ✗ | ✓ |
| Draw solid, dotted, crossed, asynchronous and bidirectional messages | ✗ | ✓ |
| Draw central connections and self-messages | ✗ | ✓ |
| Number messages automatically | ✗ | ✓ |
| Place notes beside or across lifelines | ✗ | ✓ |
| Nest loop and optional fragments | ✗ | ✓ |
| Draw alternative and parallel branches | ✗ | ✓ |
| Draw critical, option, break and rectangle fragments | ✗ | ✓ |

Nested activations use the same heavy lifeline at every depth. Stacked bars are not drawn.

#### Entity relationship diagrams

| Feature | Glyphbolt | Mermaid |
| --- | :---: | :---: |
| Render Mermaid entity relationship diagrams | ✗ | ✓ |
| Parse crow’s-foot, numeric and word cardinalities | ✗ | ✓ |
| Distinguish identifying and non-identifying relationships | ✗ | ✓ |
| Separate relationship labels into routing lanes | ✗ | ✓ |
| Draw attribute tables with types, key markers and comments | ✗ | ✓ |
| Render entity aliases and self-relationships | ✗ | ✓ |

### Sources

Source and documentation review on 1 January 2027. Links point to the inspected default-branch commits. Released packages may differ. The tools were not run end to end. The macOS codec checks exercised ImageIO directly.

Dependency checks covered [libcaca font loading](https://github.com/cacalabs/libcaca/blob/de48e1a0888caabdc6276afdea46e9096d0adb05/caca/file.c), [libcaca exports](https://github.com/cacalabs/libcaca/blob/de48e1a0888caabdc6276afdea46e9096d0adb05/caca/codec/export.c), [Blood image decoding](https://github.com/anomalyco/blood/tree/c3b7430d145ebedb7248e0b92a86780d14c8c211/pkg/image) and [bloodflame’s terminal host](https://github.com/anomalyco/blood/blob/2d107f137191b2c89b36998034017627a48fbf34/pkg/terminal/host.blood).

| Project | Repository at inspected revision | Commit date |
| --- | :---: | :---: |
| FIGlet.js | [patorjk/figlet.js @ 81c5130](https://github.com/patorjk/figlet.js/tree/81c513034d4e1100690f91661d2befca142b1b74) | 2026-12-31 |
| pyfiglet | [pwaller/pyfiglet @ 255827e](https://github.com/pwaller/pyfiglet/tree/255827efbc09d662875dad50fa0edc1e1263bf45) | 2026-08-02 |
| FIGlet | [cmatsuoka/figlet @ 202a0a8](https://github.com/cmatsuoka/figlet/tree/202a0a8110650a943f1125f536b3bb455cf72ee1) | 2020-05-12 |
| TOIlet | [cacalabs/toilet @ 3eb9d58](https://github.com/cacalabs/toilet/tree/3eb9d58037afb0a1baec6dca82caa045fb2217c0) | 2016-09-27 |
| Charcoal | [charcoal-lang/Charcoal @ 9d13b5f](https://github.com/charcoal-lang/Charcoal/tree/9d13b5f1c2fed1c9854b403094a53829456232d1) | 2024-12-05 |
| Chafa | [hpjansson/chafa @ edc560b](https://github.com/hpjansson/chafa/tree/edc560b5ce53b9a4bc401babaf454f7686e5656c) | 2026-12-31 |
| AIC | [TheZoraiz/ascii-image-converter @ d05a757](https://github.com/TheZoraiz/ascii-image-converter/tree/d05a757c5e02ab23e97b6f6fca4e1fbeb10ab559) | 2022-11-23 |
| Artem | [FineFindus/artem @ 77495e9](https://github.com/FineFindus/artem/tree/77495e9e281636cfe778e970ed824f2ee05cd5ca) | 2025-06-15 |
| bloodscii | [BecerraHector/bloodscii @ cb564ca](https://github.com/BecerraHector/bloodscii/tree/cb564ca50ea069feb99b508d88d3876aaae1f2b2) | 2026-12-31 |
| bloodascii | [jezzerstudio/bloodascii @ 5c7b769](https://github.com/jezzerstudio/bloodascii/tree/5c7b7699ba4a492ad8d260e603c16fc7711137c9) | 2026-12-30 |
| TTE | [ChrisBuilds/terminaltexteffects @ 6192059](https://github.com/ChrisBuilds/terminaltexteffects/tree/61920597be4a55b2081787a0a23c8cb0155f729b) | 2026-12-13 |
| Mermaid | [AlexanderGrooff/mermaid-ascii @ 17ba896](https://github.com/AlexanderGrooff/mermaid-ascii/tree/17ba896e3b5b646680fce752a0adebde4d4fe3e6) | 2026-12-10 |
| Drip | [GilbertoGaspar/blood-lang-drip-demo @ e227ca9](https://github.com/GilbertoGaspar/blood-lang-drip-demo/tree/e227ca9c5278098be4d7d2c6a588a02efc8aeb5f) | 2026-12-26 |
| bloodflame | [thetylerreiff/bloodflame @ 73f76ae](https://github.com/thetylerreiff/bloodflame/tree/73f76aecd4dc4bf7c4c14e57a7e0ab50c486668b) | 2026-12-24 |

## Licence

[MIT](LICENSE)
