# Converting images

[Build Glyphbolt](../README.md#get-started) first. Run the examples from the repository root.

Run `gbolt image FILE`, pipe an image to `gbolt image` or [arrange several images](#image-batches-and-layout). Try the original [Ridge landscape](../examples/ridge.png), distributed under the [MIT licence](../LICENSE).

```sh
./gbolt image --formats
./gbolt image examples/beacon.svg --width 72 --symbols half --colour rgb
./gbolt image examples/ridge.png --width 40 --ascii --no-colour
./glyphbolt image --width 80 --symbols half --colour rgb < examples/ridge.png
./gbolt image examples/ridge.png --width 80 --symbols braille --threshold 96
./gbolt image examples/ridge.png --width 80 --ramp ' .:+#@' --contrast 130
./gbolt image examples/ridge.png --width 72 --symbols braille --outline 12:32
./gbolt image examples/ridge.png --width 72 --ramp ' @' --dither diffusion
./gbolt image examples/ridge.png --width 80 --ascii --auto-contrast --dither noise --seed 42
./gbolt image examples/ridge.png --width 72 --symbols octants --no-colour
./gbolt image examples/ridge.png --width 72 --repeat Glyphbolt --threshold 96
./gbolt image examples/ridge.png --width 72 --classes ascii,lines --exclude digits --fill ' .#'
tmp=$(mktemp -d)
./gbolt image examples/ridge.png --width 80 --output "$tmp/ridge.txt"
cmp "$tmp/ridge.txt" benchmarks/image.txt
./gbolt image examples/ridge.png --width 80 --colour 256 --output "$tmp/ridge.ansi"
```

- **Formats.** Read BMP, DDS, OpenEXR, Farbfeld, GIF, Radiance HDR, ICO, JPEG, PGM, PNG, PPM, QOI, static SVG, TGA, TIFF, WebP and XWD. The decoder uses file signatures. Footerless TGA 1.0 requires a `.tga` filename. By default, take the first frame of a GIF or WebP, the default PNG image and the first page of a TIFF. Use [playback or a snapshot](#playback-and-snapshots) to decode later animation frames.
- **Orientation.** JPEG input uses the primary EXIF orientation before sizing or flipping. Use `--no-orient` for the stored pixels. Missing or malformed orientation metadata leaves the pixels unchanged. Colour profiles are ignored.
- **Size.** Without dimensions, fit the output terminal and leave a row for the prompt. Multi-row grids use the terminal width and can scroll. Redirected, saved and `--ignore-terminal` output defaults to 80 columns. Set `--width` or `--height` to derive the other dimension. Set both to fit inside a box. Add `--stretch` to fill it exactly. `--cell-aspect 1:2` means a cell twice as tall as it is wide. Trailing blanks are omitted.
- **Symbols.** Plain output defaults to the `ascii` ramp. Use `--symbols dense` for more levels, `blocks` for shades, `half` for two samples per row or `braille` for eight dots per cell. `--threshold` sets the inclusive dot or monochrome half-block threshold (0–255, default 128). A custom `--ramp` has 2–64 printable single-column glyphs from least to most ink. Each can contain up to 16 bytes, including combining accents. `--ascii` rejects non-ASCII symbol choices.
- **Colour.** With sampled colour enabled, the default `half` uses two colours per cell. `blocks` uses a solid block per sample. Force `--colour rgb`, `--colour 256` or `--colour 16` to save ANSI. `--invert` reverses brightness for character and dot selection. It preserves RGB colours. Use `--flip-x` and `--flip-y` to mirror the image.
- **Sampling.** By default, each sample averages its source area with alpha weighting, using the encoded channel values. Fully transparent pixels contribute no colour. `--alpha-threshold` skips samples below a specified opacity (0–255, default 1). Zero opacity always stays blank. `--matte '#RRGGBB'` sets the background for partial opacity. It defaults to black or white with `--invert`. Set `--contrast` from 0 to 400 percent around mid-grey (default 100), then add `--brightness` from −255 to 255 (default 0).
- **Limits.** Each image can contain up to 16 MiB of encoded data, 16,384 pixels per side and 16,777,216 pixels in total. Off-spec, truncated and excessively complex files can fail. The [grid limits](cli.md) apply to the output. Use a smaller bounding box for an extreme aspect ratio. Run `gbolt image --help` for the full command.

## HTTP and HTTPS input

Use `--url` for a single trusted address. Paths, list entries and standard input never trigger a download. The library accepts bytes and has no network access.

```sh
url='https://raw.githubusercontent.com/danjdewhurst/glyphbolt/main/examples/ridge.png'
./gbolt image --url "$url" --width 80 --no-colour | cmp - benchmarks/image.txt
```

- Use a quoted HTTP or HTTPS URL of up to 4096 ASCII bytes. Percent-encode spaces and non-ASCII text. Omit credentials. Avoid secret URLs because they can appear in shell history and process listings.
- Glyphbolt needs `/usr/bin/curl` [7.63.0 or later](https://curl.se/ch/7.63.0.html) to keep the status code separate from the image bytes. It starts curl directly with its configuration file disabled and a clean environment. It uses the system trust store. Proxy and certificate environment settings do not apply. If you need a different client, pipe its output to `gbolt image`.
- The request allows five seconds to connect and twelve seconds in total. It follows at most three redirects. Redirects can change the host and reach local addresses. An HTTPS input can only redirect to HTTPS. Use HTTPS for private data.
- The response must have a final 2xx status and contain 1 byte to 16 MiB. Detection uses its bytes, so a footerless TGA still needs a local filename. `--play`, `--snapshot` and `--record` use the same single download. Omit paths, `--input`, lists, labels, links, watching and slideshows.
- With `--json-errors`, an invalid option gives `invalid_arguments` (exit 2). A missing client, transfer failure or refused redirect gives `input_error` (exit 1). Empty or oversized responses give `invalid_input` (exit 2). The normal decoding errors apply to the image itself. Diagnostics omit the URL and response.

## Playback and snapshots

Use `--record FILE` with `--play` or `--slideshow-ms` to [save terminal frames](recordings.md) with their playback timing. Set `--width` and `--colour` to choose the grid and palette to keep. A recording contains the rendered glyphs, so you can replay it without decoding the images again.

Use `--play` for a single GIF, APNG or animated WebP. The default is still output. Use `--snapshot N` to save or print a composited frame. Frame numbers start at zero and cover one pass. An APNG can have a separate poster, so the default image can differ from snapshot zero.

```sh
./gbolt image examples/flight.png --play --width 64 --loops 1
./gbolt image --play --frames 12 --speed 150 < examples/flight.png
./gbolt image tests/images/two.webp --play --fps 2 --loops 3
./glyphbolt image examples/flight.png --snapshot 7 --width 36 --colour 256
./gbolt image examples/ridge.png examples/beacon.svg --slideshow-ms 900 --frame --labels --width 40
```

The original [Flight example](../examples/flight.png) uses 32 frames of 64 × 28 pixels at 12 frames per second. The [MIT licence](../LICENSE) applies to the artwork.

### Timing and limits

- **File timing.** Use the stored delays or change the speed with `--speed N` (1–10000 percent, default 100). For example, 200 halves the time per frame. A zero delay means 100 ms. Scaled delays stay between 1 and 60000 ms. Alternatively, set a fixed `--fps N` (1–1000).
- **Passes.** The default honours finite play counts. An infinite file or a slideshow plays once. Use `--loops N` for a fixed number of complete passes, including the first. Use `--frames N` to cap the total. An infinite file with only `--frames N` plays exactly N frames. Both options accept 1–1000000. If the requested number of passes exceeds the playback limit, use `--loops 1` or a smaller `--frames` value.
- **Slides.** Use `--slideshow-ms N` (1–60000) to show one still per file. Supply paths or a [file list](#input-and-output). Each slide uses the widest and tallest tile in the stack. Use labels, borders, margins and centring with slides or ordinary stills. Grids and linked labels require ordinary still output.
- **Terminal.** Play inline or use `--alternate-screen`. Add `--hold-ms N` (0–60000) to pause on the last frame. For a continuous loop use `--continuous` alone with a playback mode, omitting passes, frame limits and holds. These three controls require an ANSI terminal. If a resize makes the frame too large, playback restores the screen and reports `layout_error`. See [terminal behaviour](animation.md#terminal-playback) for interruption and flow control.
- **Pipes and files.** A pipe or `TERM=dumb` receives consecutive frames without delays or cursor motion. The last line of each frame ends with a newline. Use `--no-newline` to omit the final newline of the stream or snapshot. Use `--output` for a still, a snapshot or a [GIF or WebP animation](animation-encoding.md). Use `--format gif` or `--format webp` with `--play` or `--slideshow-ms N` to encode all requested frames before writing. Text playback streams as it decodes. A damaged later frame can fail after valid frames have reached stdout. Check the exit status and use `--json-errors` for [diagnostics](cli.md#cli-behaviour).
- **File limits.** Even for a snapshot or a short run, the file must fit within 4,096 chunks or GIF blocks and 536,870,912 decoded frame pixels in one pass. When decoding GIF, Blood also counts extension sub-blocks against the 4,096 limit. Very long comments or application data can cause an `invalid_image` error during playback. The first frame must fit the logical screen. Later updates are clipped. If the first frame is opaque, clearing a rectangle can restore a palette colour where Chrome shows transparency. See [GIF disposal](image-animation.md).
- **Playback limits.** A finite run can show at most 1,000,000 frames and 134,217,728 cells. Animated files can sample 536,870,912 full-canvas pixels and read up to 512 MiB across passes. For GIF, charge the largest frame rectangle per frame if it exceeds the canvas area. Count the full file for each pass started. A single-frame file decodes once. Continuous playback applies these limits per pass. Slides use the batch limits below.

Blood callers can [read GIF, APNG and WebP animations](image-animation.md) one composited frame at a time.

## Image viewport

Place a 32-column picture in a 64 × 16 display area.

```sh
./gbolt image examples/ridge.png --width 32 --viewport 64x16 --canvas-anchor c
./gbolt image examples/flight.png --width 24 --viewport 64x16 --canvas-anchor se --play --frames 6
```

`--viewport WIDTHxHEIGHT` supplies a display size in cells, up to 4096 × 16384. With no `--width` or `--height`, fit the image or grid within the requested box. Without `--grid`, each image fits separately and the stack can be taller. Use `--grid 1` to fit a single column as a unit. With either dimension set, size the image independently. A smaller viewport never clips or shrinks an explicitly sized picture.

Use `--canvas-anchor` to position the result. Choose `nw` (default), `n`, `ne`, `w`, `c`, `e`, `sw`, `s` or `se`. Without an explicit viewport, this uses the output terminal when available and reserves one row for the prompt. Leading space positions the whole sheet, each slide or each animation frame. No trailing spaces or rows fill the rest of the viewport. Use `--centre-x` and `--centre-y` to centre individual tiles within a sheet.

The 1,048,576-cell limit includes leading space. Terminal playback checks the actual window even with an explicit viewport. An explicit viewport uses every requested row.

## Watch a file

Use `--watch` to preview edits to a single local image. Glyphbolt draws the initial still and checks the path every 250 ms. It reopens the file when its identity or metadata changes and checks it again on the next poll. Only a change to the bytes produces a new picture. Several rapid edits can appear as one change. Write a new image beside the original and rename it into place so a reader never sees a partial file.

```sh
./gbolt image examples/ridge.png --watch --duration-ms 5000 --width 40
./gbolt image examples/ridge.png --watch --frames 1 --width 40 --no-colour
```

The default duration is 30 seconds. Set `--duration-ms` from 1 to 3600000. Add `--frames N` to stop earlier after N pictures, including the initial one. A repaint after a job-control pause does not count as a file change. A terminal can run until interrupted with `--continuous` and neither limit. To watch an animated file, use its first still. Omit `--play`, `--snapshot` and slideshow options.

A terminal reuses the area of the largest image so a smaller replacement leaves no stray rows. A pipe receives consecutive pictures without cursor controls or blank separators. Set both dimensions with `--stretch` for a fixed row count. Omit `--output` and `--format`. Initial errors stop the command immediately. If an edit briefly removes or truncates the file, Glyphbolt keeps the last picture and retries at the next two polls if time permits. If the problem persists, it restores the terminal and exits with a diagnostic. Use `--json-errors` for structured errors.

## Screen controls

These options are off by default. Use `--relative on` or `--clear` only for character output to an ANSI terminal. Omit `--output` and `--format`. Choose one of these modes at a time.

- `--relative on` starts each row at the current cursor column. Leave room on the right for the full image, including its viewport and margins. Automatic width assumes column 1. Set `--width` to fit the remaining columns. Glyphbolt checks the terminal width but does not query the cursor position. This mode replaces the terminal's saved cursor position. Playback erases the image rectangle between frames. After a job-control pause, the picture starts at the new cursor column. Omit `--alternate-screen`.
- `--clear` erases the visible screen and moves to the top left before each file or slide. It clears once for a grid or an animated file. Use a slideshow to leave time between pictures.
- `--polite on` sends finite frames as consecutive lines without playback delays, automatic colour, graphics probes or cursor controls. It also works in pipes. Use `--colour rgb` if you want explicit colour. Omit links, explicit graphics protocols, escape compression, holds, continuous playback and screen changes.

```sh
printf 'Ridge   '
./gbolt image examples/ridge.png --relative on --width 24
./gbolt image examples/ridge.png examples/beacon.svg --slideshow-ms 900 --clear
./gbolt image examples/flight.png --play --frames 2 --polite on
```

## Image batches and layout

Supply local files in display order. Glyphbolt separates images with one blank row. Add `--grid N` to arrange them in up to N columns, running left to right and then down.

```sh
./gbolt image examples/ridge.png tests/images/f.bmp --width 40 --ascii
./gbolt image examples/ridge.png tests/images/f.bmp --grid 2 --width 80 --frame --labels --centre-x
printf '%s\n' examples/ridge.png tests/images/f.bmp | ./glyphbolt image --files-from - --grid 2
printf '%s\0' examples/ridge.png tests/images/f.bmp | ./gbolt image --files-from - --null --labels
```

### Input and output

- Use `--` before paths that start with a dash. A single `-` reads an image from stdin. Use `./-` for a file named `-`. Use `--input FILE` for one image only.
- Use `--files-from LIST` instead of image arguments. Supply a regular file or use `--files-from -` to read the list from stdin. Each UTF-8 line names one local file. LF and CRLF work. Use `--null` for NUL separators if names can contain newlines. The final separator is optional.
- List entries are literal paths relative to the working directory or absolute paths. Spaces and leading dashes are part of the name. Empty entries, a bare `-` and embedded NUL bytes in a newline list are errors.
- Use `--output FILE` to save the whole batch in one file. Glyphbolt renders every input before writing. A failed conversion leaves stdout empty and the destination unchanged. [File protection](cli.md#cli-behaviour) covers every image, the input list and the font, including aliases.
- Use `--json-errors` for [structured errors](cli.md#cli-behaviour). If one image in a batch fails, the extra `image` field gives its position in the input order, starting at 1. Paths stay out of diagnostics.
- Supply 1–64 images. Limit each path to 4,096 UTF-8 bytes and the list to 256 KiB. The encoded images together can use up to 64 MiB and decode to 67,108,864 pixels. A batch of SVGs can use four times the per-image [drawing budgets](#static-svg) for expanded elements, tag bytes, shapes, paths and layers. Glyphbolt decodes one image at a time and keeps its sampled character grid. The complete result, including blank space, must fit 4,096 columns, 16,384 rows and 1,048,576 cells.

### Arranging the images

- Without a grid, each image has its own `--width`, `--height` and margins. With `--grid 1` through `--grid 64`, the dimensions and margins apply to the whole sheet. Adjacent tiles have one blank column or row between them. Glyphbolt divides the available space equally, rounding tile limits down to whole cells. The last row can be incomplete. To fit all rows on one screen, set both dimensions. For an 80 × 24 terminal, use `--width 80 --height 23` to leave a prompt row.
- Use `--margin 2` to reserve two cells on every side or `--margin 2:1` for two columns left and right and one row above and below. The default is zero. Use `--frame` for a one-cell border around each fitted image. Frames, labels, margins and gaps count towards the dimensions. Right margins stay blank without adding trailing spaces.
- Images start at the top left of each tile. Use `--centre-x` and `--centre-y` separately or together. With a height limit, vertical centring reserves the available rows. Without one, the tallest image sets the row height. With only a height limit, the widest image sets the column width.
- Use `--labels` to print the filename directly below each image. A piped image gets the label `stdin`. Glyphbolt escapes control characters, keeps combining accents with their base and clips long names at a display-column boundary. `--centre-x` centres each label. `--centre-y` centres the image and label together. `--ascii` selects ASCII borders and replaces non-ASCII label characters with `?`.
- Add `--links` to `--labels` for terminal hyperlinks. Glyphbolt uses OSC 8 with a percent-encoded, resolved local `file://` path. It omits links for stdin, paths it cannot resolve, plain output, pipes and saved files. Even forced ANSI output to a file contains no links.

See [still exports](exports.md) to save a single image, a complete sheet or one `--snapshot` as a document or graphic. File exports omit terminal links. Leave out `--links` when using `--format`.

## Terminal graphics

The default `--graphics characters` uses the character renderer above. Use `auto` to try an inline picture on a direct output terminal. The other modes explicitly request a protocol, **even when stdout is redirected**. Test a stream with `wc -c` to keep control bytes out of logs.

```sh
./gbolt image examples/ridge.png --graphics auto
./gbolt image examples/ridge.png --graphics kitty | wc -c
./gbolt image examples/ridge.png --graphics iterm2 | wc -c
./gbolt image examples/ridge.png --graphics sixel | wc -c
```

Automatic selection sends no probes and never waits for a reply. It checks stdout, including when stdin is a pipe. It requires room for the picture and a prompt row in the reported terminal pixel dimensions. It recognises `TERM=xterm-kitty` with a positive `KITTY_WINDOW_ID`, or `TERM=xterm-256color` with `TERM_PROGRAM=iTerm.app`, a non-empty `ITERM_SESSION_ID` and `TERM_PROGRAM_VERSION` of 3.5 or later. This ensures iTerm2 can accept multipart images. Use explicit Sixel on a terminal that supports it.

Auto uses characters when hints are absent or ambiguous, `NO_COLOR` is non-empty, `TMUX`, `STY` or `ZELLIJ` is set, or the picture is too large. It keeps normal rendering for pipes, saves, batches, playback, snapshots and character options such as `--width`. The normal colour rules still apply. Auto keeps the normal sampling of small SVGs so fallback matches the default.

**Explicit protocols.** Send one still image at its source pixel dimensions. Omit lists, playback, snapshots, `--format` and `--output`. The input can be a local file or a pipe. JPEG orientation still applies unless you set `--no-orient`. SVG uses the intrinsic raster size. The stream contains no filename, original file metadata or external reference. Omit `--output` and all character options, including cell sizes, filters and colour settings. For a predictable size, resize the source first.

| Mode | Data and limits |
| --- | --- |
| [Kitty](https://sw.kovidgoyal.net/kitty/graphics-protocol/) | Straight RGBA8 in direct, quiet APC commands. Each payload has at most 4096 base64 bytes. |
| [iTerm2](https://iterm2.com/documentation-images.html) | A freshly encoded inline PNG with alpha. Above 786,336 PNG bytes, multipart transfer requires iTerm2 3.5 or later. |
| [Sixel](https://vt100.net/dec/ek-vt3xx-hr-002.pdf#page=106) | Square pixels with up to 256 adaptive colours. Fully transparent pixels leave the background untouched. Partial alpha blends over black. |

Use at most 4096 pixels on either side and 2,097,152 pixels in total. The complete protocol stream, including wrappers, is limited to 16 MiB. A limit error exits with 2 and `image_limit` before any output. Invalid combinations report `invalid_arguments`. A terminal gets a final newline for the prompt. Redirected protocol streams have no trailing newline. An interrupted TTY write sends a cancellation sequence when the terminal can still accept it. A suspended transfer restarts on resume. A TTY write that stalls for 60 seconds reports `output_error`.

**Multiplexers.** Pass `--passthrough tmux` or `--passthrough screen` with an explicit protocol. The default is `none`. Use one multiplexer and a compatible outer terminal. [tmux 3.3 and later](https://github.com/tmux/tmux/wiki/FAQ#what-is-the-passthrough-escape-sequence-and-how-do-i-use-it) must already allow passthrough. Glyphbolt does not change its settings. tmux needs room for each command in its input buffer. Sixel must fit one 1 MiB packet. On a tmux TTY with known pixel dimensions, Glyphbolt reserves rows before drawing, clears the first cell at the image origin and moves below the picture afterwards. Choose an image short enough to leave at least one row for the prompt. Without pixel dimensions, Glyphbolt can only advance one row. GNU screen gets packets of at most 200 payload bytes. Redrawing or resizing a multiplexer pane can erase graphics that the outer terminal drew.

```sh
./gbolt image examples/ridge.png --graphics kitty --passthrough tmux
./gbolt image examples/ridge.png --graphics sixel --passthrough screen
```

**Compression.** Use `--escape-compression on` or `off`. Kitty tries zlib and keeps it only if smaller. Sixel uses repeat counts. Both default to on. Omit this option with `auto`, `probe` and `iterm2`. PNG compression is inherent to the iTerm2 encoder.

For characters, compression is off by default. It works for stills and sheets on stdout. Omit `--format` and playback options. Opt in only for a terminal that implements [REP](https://invisible-island.net/xterm/ctlseqs/ctlseqs.html). Use `--colour 16`, `256` or `rgb` on stdout. REP shortens repeated one-column characters within the same style. Wide characters and combining sequences stay literal.

```sh
./gbolt image examples/ridge.png --width 80 --symbols half --colour 256 --escape-compression on
```

### Interactive probe

Run `./gbolt image examples/ridge.png --graphics probe` at a local prompt when the environment does not identify your terminal. Use one still image from a file. Keep stdin and stdout on the same direct terminal. Give the picture enough room for its native pixels and one prompt row.

This is the only graphics mode that sends queries. Glyphbolt asks for a [Kitty test pixel](https://sw.kovidgoyal.net/kitty/graphics-protocol/#querying-support-and-available-transmission-mediums), [terminal version](https://iterm2.com/documentation-escape-codes.html) and [primary device attributes](https://invisible-island.net/xterm/ctlseqs/ctlseqs.html). A complete reply selects Kitty, iTerm2 3.5+ or Sixel, in that order. Missing or malformed replies give character output.

Glyphbolt reads up to 512 bytes for up to 150 ms. Avoid typing during that interval. Keystrokes can be consumed as replies and late replies on slow connections can reach the shell. Use `auto` or select a protocol explicitly when working remotely. Ctrl+C during the probe exits with status 130. A failed query write or terminal restore reports `output_error` and exits with 1.

Glyphbolt skips the query for pipes on either side, pending input, missing pixel dimensions, non-empty `NO_COLOR` and detected multiplexers. It also skips an unset or empty `TERM`, `TERM=dumb`, `TERM=unknown` and `TERM=linux`. The same file, batch and character-option rules apply as for `auto`. Redirection never includes a query.

## Choosing colours

```sh
./gbolt image examples/ridge.png --width 64 --colour 256 --quantise din99d
./gbolt image examples/ridge.png --width 64 --colour rgb --palette sepia --cell-colour median
./gbolt image examples/ridge.png --width 64 --colour 16 --fg bright-cyan --symbols braille
```

- **Sampled colour.** The default `--palette rgb` keeps the source colours. Choose `greyscale`, `green`, `amber` or `sepia` to map brightness to a tint. This colours both halves of a half block.
- **Fixed ink.** Use `--fg` with a [colour name or hex value](cli.md#cli-behaviour) for one foreground and no painted background. This selects the ASCII ramp by default. It also works with monochrome half blocks, shading and dithering. Omit `--palette` and `--cell-colour`. To keep colour when redirecting, specify a colour mode too.
- **Sampling.** Use `--cell-colour median` to reduce the influence of outliers. With exact sampling, each channel uses the median weighted by pixel overlap and opacity. An even split averages the two middle values. Dots and matched shapes take a second median over their selected samples, weighted by opacity. Brightness for symbol selection still uses the average. The default `--cell-colour average` is faster.
- **Terminal palette.** With explicit `--colour 16` or `--colour 256`, use `--quantise rgb` (default) for RGB distance or `--quantise din99d` for [perceptual distance](https://doi.org/10.1002/col.10066). DIN99d compares more candidates and costs more time. The 16-colour mode uses standard and bright ANSI codes. Their appearance depends on the terminal theme. The 256-colour mode maps RGB to the fixed xterm cube and grey ramp. Named colours keep their slots.

## Shape matching and repeated text

- Use `--symbols sextants` for 2×3 subcells or `--symbols octants` for 2×4. Both use the Braille threshold. Some fonts lack these symbols. Try `--symbols braille` or `--ascii` if the terminal shows boxes.
- Use `--repeat TEXT` in place of a ramp or preset. The 1–64 printable single-column glyphs repeat in row order. Transparent positions and samples below `--threshold` draw nothing but still advance the pattern. Use `--threshold 0` to keep every visible sample.
- Use `--symbols match` for lines and silhouettes. Glyphbolt compares a 4×8 sample of each cell with up to 128 shapes. A brightness range below 32 uses a separate `--fill` ramp, default `' .:-=+*#%@'`. Fully visible cells also use this ramp when the nearest shape misses a sparse highlight. Matching supports colour, manual adjustments and automatic contrast. Turn off outlines and dithering.
- Select shape classes with `--classes ascii,lines,blocks` (the default). The `ascii` class combines `letters`, `digits` and `punctuation`. Use `--exclude` to subtract classes. With `--ascii` the default is just `ascii`. All shape options imply `--symbols match`.
- To import silhouettes, replace the class options with `--font FILE --glyphs TEXT`. Supply 1–64 printable single-column characters, each a single Unicode scalar. Each non-space character must draw ink. The source font determines which character matches. The terminal font determines how that character looks.
- For a [FIGlet or TOIlet font](banners.md#external-fonts), choose a font in a ZIP with `--font-entry NAME`. For TrueType, pass the font file directly. Glyphbolt reads `glyf` outlines from the first face, up to 16 MiB. It uses the advance width and baseline, clips overhangs to the cell and skips hinting. The selected outlines must total fewer than 131,072 line segments, with 16 segments per quadratic curve. CFF, CFF2 and bitmap fonts are unsupported. Use [`--raster-font`](exports.md#raster-fonts-and-backgrounds) to draw the final grid with a TrueType face in PNG or TGA.

Try the [small test font](../tests/images/shapes.ttf) or substitute a local monospace font. The fixture contains original shapes under the [MIT licence](../LICENSE). It is for testing without installation.

```sh
./gbolt image examples/ridge.png --width 64 --font tests/images/shapes.ttf --glyphs ' .AILORT' --colour 256
```

## Image threads

Use `--threads N` to set an upper limit of 1–8 workers for character conversion. The default is one. For example, `gbolt image picture.png --threads 4 --width 120 --colour rgb` can split the output into four bands once the picture is large enough. The same options and seed give the same output at any limit.

Each worker uses its own row buffers. Glyphbolt reduces the worker count for small images, low sampling budgets, narrow strips and a smaller Blood task pool. `BLOOD_THREADS` can limit the pool further. These settings limit concurrent row work. The runtime may start extra threads to manage the pool.

Decoding, the global tone histogram, outlines, error diffusion, assembling sheets, encoding and writing output stay serial. Images and frames stay in input order. More workers can use more memory and may take longer for small inputs. Native graphics bypass character sampling. Omit `--threads` or set it to 1 with an explicit graphics protocol. With a higher limit, automatic graphics selection uses characters.

## Preview quality

```sh
./gbolt image examples/ridge.png --effort balanced --width 24 --ascii --no-colour
./gbolt image examples/ridge.png --preprocess on --width 48 --colour 16 --symbols half
```

Use `--effort exact` (the default) for a final render. Each source pixel contributes in proportion to its overlap with a sample. A symbol can use several samples, for example two for a half block or eight for a Braille cell.

For a quick preview, `--effort balanced` reads up to four evenly spaced points per axis per sample. `--effort fast` reads just the centre. Glyphbolt keeps the exact filter if the reduction fits the selected budget on **both** axes. Otherwise it uses the preview grid on both axes, with equal point weights before applying opacity. A median uses the same points as the mean. Preview modes can miss highlights, thin lines and small areas of transparency. They still decode the full input and enforce the same size limits.

Use `--preprocess on` for low-contrast pictures, especially with a small terminal palette. This applies the same tone stretch as `--auto-contrast` once, then increases each RGB channel's distance from the adjusted brightness by a quarter, clamped to 0–255. Greys stay neutral. In plain or greyscale output only the stretch matters. The default is `off`. An explicit `--auto-contrast` still works when preprocessing is off.

The defaults `--preprocess off` and `--effort exact` also work with terminal graphics. Other values require character output. Automatic graphics selection then uses characters.

## Image contrast, outlines and dithering

All three effects are off by default. They run in this order.

1. `--auto-contrast` stretches the visible brightness range after manual adjustments. It ignores the darkest and lightest 1% of samples when finding the range. Uniform images stay unchanged.
2. `--outline 32` traces the strongest part of each Sobel edge. Use `--outline 12:32` to keep weaker edges only where they connect to strong ones. Both thresholds are 1–255, low first. Edges use a 2×4 sample grid per cell (2×3 for sextants). Braille and octants show the finest detail. Outlines are monochrome. With ANSI output, `--invert` draws dark edges for a light background.
3. `--dither ordered` uses a repeating 4×4 pattern. `diffusion` spreads the error to neighbouring samples with alternating scan directions. `noise` uses an unsigned 64-bit `--seed` (default 0). Choose `--grain` from 1 to 16 for the tile size or diffusion spacing in samples (default 1). Set `--intensity` from 0 to 100 percent (default 100). Zero disables dithering.

Active dithering defaults to the ASCII ramp even on a colour terminal. It changes symbol selection and keeps sample colours. For shaded or half blocks, use `--no-colour` or a fixed `--fg` with dithering. For colour output, try a short ramp or Braille.

## Supported image profiles

| Input | What Glyphbolt reads |
| --- | --- |
| PGM and Farbfeld | Plain P2 or binary P5 greyscale with maximum value 1–65535. Farbfeld uses straight RGBA16. Both convert to 8-bit channels. |
| XWD | X11 version 7 ZPixmap without an X offset. TrueColor with 8, 16, 24 or 32 bits per pixel, or an 8-bit indexed image. |
| SVG | [Static vectors](#static-svg) with paths, basic shapes, transforms, solid fills and strokes, inline styles and linear gradients. |
| DDS | Top level of one 2D texture. Masked RGB(A), BC1, BC2 and BC3, including DX10 RGBA8, BGRA8, BGRX8 and BC1–3 UNORM or sRGB. Declared mip levels must fit the file. No BC4–7, cubemaps, volumes or arrays. |
| ICO | Largest icon by area, then highest declared bit depth. PNG or uncompressed 1, 4, 8, 16, 24 or 32-bit Windows bitmap with a transparency mask. |
| Radiance HDR | RGBE, flat or run-length encoded. All scan directions. Uses the midpoint of each [Radiance quantisation interval](https://github.com/NREL/Radiance/blob/master/src/common/color.c). Very bright saturated colours can wash out. No XYZE or exposure adjustment. |
| OpenEXR | Version 2 single-part scanlines with contiguous chunks in increasing or decreasing Y order. Uncompressed, RLE, ZIPS or ZIP. Full-resolution RGB or Y with optional alpha. HALF, FLOAT and normalised UINT channels. No tiles, extra channels, deep data, PIZ, PXR24, B44 or DWA. |

HDR and OpenEXR assume linear sRGB, clip to the unit range and convert to sRGB bytes. OpenEXR returns the data window with straight alpha. It allows at most 4,096 attributes and 4,096 chunks. Each compressed ZIP stream allows eight DEFLATE blocks plus one per full 4 KiB of decoded data.

### Static SVG

Try the original [Beacon at dusk](../examples/beacon.svg) illustration, distributed under the [MIT licence](../LICENSE). Glyphbolt reads UTF-8 SVG. It derives missing dimensions from the `viewBox` or falls back to 300×150. The CLI takes extra samples for small icons. It scales both dimensions by the same whole number, subject to the work limits.

Use presentation attributes or inline styles. A `use` element can reference a local ID with `href="#name"` or `xlink:href`. The target must exist and cannot itself contain a `use`. A DOCTYPE can precede the root without an internal subset. Glyphbolt never fetches resources or runs code. Convert text to paths. Export to PNG for external assets, embedded images, stylesheets, filters, masking, clipping paths, markers, dashed strokes or radial gradients. Unsupported elements can fail with `unsupported_image`. The renderer can ignore unrecognised properties.

Limit SVG to 2 MiB, 2,097,152 pixels, 8,192 elements and 64 nesting levels. Allow up to 256 attributes per element and 32,768 in total. Each reference also counts the work of its target. After expansion, allow 32,768 elements and 4 MiB of opening tags per image, or 131,072 elements and 16 MiB of opening tags across a batch. The pixel count times the number of shapes must fit within 536,870,912. At 1920×1080 this allows 258 shapes and up to 64 opacity layers, including at most eight at once. Long paths or repeated references can also cause `image_limit`. Simplify the source or reduce the document dimensions before retrying.
