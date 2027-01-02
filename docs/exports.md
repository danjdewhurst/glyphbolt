# Exporting still artwork

[Build Glyphbolt](../README.md#get-started) first. Run these examples from the repository root.

```sh
set -eu
tmp=$(mktemp -d)
./glyphbolt --export-formats
./gbolt banner Glyphbolt --filter crop --filter rainbow --format html --output "$tmp/title.html"
./gbolt image examples/ridge.png --width 80 --format svg --output "$tmp/ridge.svg"
./gbolt banner Bolt --filter rainbow --format png --raster-bg transparent --output "$tmp/bolt.png"
./gbolt text TAILOR --format tga --raster-font tests/images/shapes.ttf --raster-bg '#253544' > "$tmp/type.tga"
./gbolt draw --input examples/bolt.draw --format ps --output "$tmp/badge.ps"
./gbolt draw --input examples/radio.draw --play --snapshot 2 --format png --output "$tmp/radio.png"
./gbolt diagram --input examples/publish.mmd --format svg --output "$tmp/build.svg"
./gbolt image examples/ridge.png examples/beacon.svg --grid 2 --labels --frame --format png --output "$tmp/sheet.png"
./gbolt image examples/flight.png --snapshot 7 --width 64 --format tga --output "$tmp/flight.tga"
./gbolt animate Bolt --width 12 --height 4 --text-anchor s --effect rain --seed 7 --snapshot 15 --format html --output "$tmp/rain.html"
printf 'A & B\n' | ./gbolt text --fg bright-blue --format bbcode
./glyphbolt image --width 80 --format svg < examples/ridge.png | cmp "$tmp/ridge.svg" -
```

Use `--format NAME` with `text`, `banner`, `diagram`, `image` or a `draw` script. An image batch produces one file with all margins, frames and labels. The live REPL displays terminal text only.

To export a single frame, use `--snapshot N` with `animate`, [`replay`](recordings.md), `image`, [`simulate`](simulations.md), `draw --play` or `draw --step-ms N`. Count from zero. For an image, omit `--play` and `--slideshow-ms`. For a [timed drawing](drawing.md#timed-drawing), the snapshot keeps the common bounds of the full pass.

For [animated GIF and WebP](animation-encoding.md), use finite playback and omit `--snapshot`. Omit `--no-newline` and `--links` with explicit formats. Run `glyphbolt --export-formats` for output names and `glyphbolt image --formats` for image decoders.

## Choose a format

| Name | Result |
| --- | --- |
| `plain` | UTF-8 lines without styling. Add `--ascii` to restrict the artwork to ASCII. |
| `ansi` | Terminal text with foreground and background SGR sequences. Use `--colour 16`, `256` or `rgb` (default). |
| `html` | Complete UTF-8 document. Open directly in a browser. Text uses the local monospace font. |
| `svg` | Self-contained SVG with a fixed viewBox. Text stays selectable. Blocks, Braille and drawing lines use paths. |
| `png` | Lossless PNG. Supports a transparent or translucent canvas. |
| `tga` | TGA 2.0 with run-length compression, top-left origin and straight alpha. |
| `ps` | One PostScript page. ASCII uses Courier. Unsupported graphemes use one `?` at their original column. |
| `irc` | UTF-8 lines with the nearest of 16 IRC colours. A missing channel uses code 99. This produces text for a client. It does not send chat messages or split long lines. |
| `troff` | GNU troff source in no-fill mode. Use `groff -S -Tutf8` for a terminal. Typeset output uses Courier and RGB. Terminal colours and Unicode coverage depend on the output device. Use `--ascii` for output devices that lack block or line glyphs, including the standard PostScript fonts. |
| `bbcode` | Monospace text for forums with `font`, `color` and `bgcolor` tags. Brackets use numeric character references. Whitespace and entity support vary by forum. |

An explicit format uses RGB by default except for `plain`. Use `--colour 16` or `--colour 256` to reduce the palette before encoding. Use `--no-colour` for an unstyled grid. Choose `plain` instead of `ansi` in that case. [Image symbol defaults](images.md#converting-images) follow the selected colour mode. Without `--format`, redirected output stays plain unless you force colour.

## Raster fonts and backgrounds

PNG, TGA, GIF and WebP use the same 8 × 16 pixel cells. The built-in font covers printable ASCII, middle dots and bullets. Block elements, diagram connectors and arrowheads, Braille, sextants and octants use cell geometry. HTML, SVG and PostScript use the same shapes. PostScript also draws middle dots and bullets. HTML and SVG keep these two marks as text.

- `--raster-font FILE` draws text with a TrueType face. Use a regular file up to 16 MiB. Glyphbolt checks the face before reading piped artwork. It accepts `glyf` outlines and uses the first face of a collection. It ignores hinting.
- Glyphs share a baseline. The renderer centres each advance in 8 pixels or 16 for a wide character. It keeps the font proportions unless the advance is too wide to fit. It then compresses the glyph horizontally. It clips overhangs at the cell edges. Use a monospace face for the most even fit.
- A render can use up to 512 distinct pairs of base character and cell width. The outlines must use fewer than 131,072 line segments, with 16 per quadratic curve. Missing characters fall back to the built-in font, then `?`. The renderer combines accents when the sequence has a direct Unicode composition, such as `e` plus an acute accent. For more complex sequences it draws the base character and reserves the entire advance. It does not shape ligatures or emoji sequences.
- `--raster-bg VALUE` sets the canvas behind the artwork. Choose `'#RRGGBB'`, `'#RRGGBBAA'` or `transparent`. Quote hex values to protect the `#` from the shell. The default is opaque black. Default ink is white on a dark or transparent background and black on a light one. Explicit foreground and background colours take priority, including on wide characters and painted spaces.
- Use `--font` to build a banner or [match image shapes](images.md#shape-matching-and-repeated-text). Use `--raster-font` to paint the resulting grid. For images, `--matte` acts on the input before sampling. `--raster-bg` fills unpainted cells after sampling.

## Dimensions and files

- **Canvas.** An explicit format ignores terminal dimensions. Text and banners wrap at 80 columns by default. Graphical exports trim unused right padding for automatic width and top-left alignment. An explicit width or viewport keeps the canvas. Use `--filter crop` on text or banners to trim all four margins. Coloured exports preserve painted spaces, even at line ends. Plain and ANSI retain their usual trimming rules.
- **Graphics.** HTML, SVG and PostScript use a black canvas. Their default ink is white on dark backgrounds and black on light ones. One display cell occupies 8 × 16 units, in pixels for the browser and points for PostScript. A wide grapheme occupies two columns. The 80 × 20 Ridge example produces a 640 × 320 SVG. Image dimensions and `--stretch` apply [before export](images.md#converting-images).
- **Limits.** The canvas including leading viewport space must fit the [grid limits](cli.md). Graphics need at least one cell and allow 16,384 units per side and 16,777,216 square units. PNG, TGA, GIF and WebP allow up to 4,194,304 pixels (32,768 cells) to bound the RGBA buffer to 16 MiB. An explicit export can contain up to 16 MiB. Reduce the dimensions if the encoded file is too large.
- **Saving.** Output goes to stdout unless you use `--output FILE`. Use a file or redirect stdout for PNG, TGA, GIF and WebP. The CLI rejects binary output to a terminal. Choose the format explicitly regardless of filename. Existing files are protected. Use `--overwrite` only for a different regular file. Glyphbolt rejects symlink destinations and aliases of the input, path list, any batch member, control file or either font. Shell redirection can truncate a file before the program starts. An encoding error leaves the destination untouched. See [exit codes and structured errors](cli.md).
