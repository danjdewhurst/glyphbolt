# Converting images

[Build Glyphbolt](../README.md#get-started) first. Run the examples from the repository root.

Run `gbolt image FILE` or pipe an image to `gbolt image`. Try the original [Ridge landscape](../examples/ridge.png), distributed under the [MIT licence](../LICENSE).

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

- **Formats.** Read BMP, DDS, OpenEXR, Farbfeld, GIF, Radiance HDR, ICO, JPEG, PGM, PNG, PPM, QOI, static SVG, TGA, TIFF, WebP and XWD. The decoder uses file signatures. Footerless TGA 1.0 requires a `.tga` filename. Take the first frame of a GIF or WebP and the first page of a TIFF. Later frames and pages are not decoded.
- **Orientation.** JPEG input uses the primary EXIF orientation before sizing or flipping. Use `--no-orient` for the stored pixels. Missing or malformed orientation metadata leaves the pixels unchanged. Colour profiles are ignored.
- **Size.** Without dimensions, fit the output terminal and leave a row for the prompt. Redirected, saved and `--ignore-terminal` output defaults to 80 columns. Set `--width` or `--height` to derive the other dimension. Set both to fit inside a box. Add `--stretch` to fill it exactly. `--cell-aspect 1:2` means a cell twice as tall as it is wide. Trailing blanks are omitted.
- **Symbols.** Plain output defaults to the `ascii` ramp. Use `--symbols dense` for more levels, `blocks` for shades, `half` for two samples per row or `braille` for eight dots per cell. `--threshold` sets the inclusive dot or monochrome half-block threshold (0–255, default 128). A custom `--ramp` has 2–64 printable single-column glyphs from least to most ink. Each can contain up to 16 bytes, including combining accents. `--ascii` rejects non-ASCII symbol choices.
- **Colour.** With sampled colour enabled, the default `half` uses two colours per cell. `blocks` uses a solid block per sample. Force `--colour rgb`, `--colour 256` or `--colour 16` to save ANSI. `--invert` reverses brightness for character and dot selection. It preserves RGB colours. Use `--flip-x` and `--flip-y` to mirror the image.
- **Sampling.** By default, each sample averages its source area with alpha weighting, using the encoded channel values. Fully transparent pixels contribute no colour. `--alpha-threshold` skips samples below a specified opacity (0–255, default 1). Zero opacity always stays blank. `--matte '#RRGGBB'` sets the background for partial opacity. It defaults to black or white with `--invert`. Set `--contrast` from 0 to 400 percent around mid-grey (default 100), then add `--brightness` from −255 to 255 (default 0).
- **Limits.** Read up to 16 MiB of encoded data. Allow 16,384 pixels per side and 16,777,216 pixels in total. Off-spec, truncated and excessively complex files can fail. The [grid limits](cli.md) apply to the output. Use a smaller bounding box for an extreme aspect ratio. Run `gbolt image --help` for the full command.

## Choosing colours

```sh
./gbolt image examples/ridge.png --width 64 --colour 256 --quantise din99d
./gbolt image examples/ridge.png --width 64 --colour rgb --palette sepia --cell-colour median
./gbolt image examples/ridge.png --width 64 --colour 16 --fg bright-cyan --symbols braille
```

- **Sampled colour.** The default `--palette rgb` keeps the source colours. Choose `greyscale`, `green`, `amber` or `sepia` to map brightness to a tint. This colours both halves of a half block.
- **Fixed ink.** Use `--fg` with a [colour name or hex value](cli.md#cli-behaviour) for one foreground and no painted background. This selects the ASCII ramp by default. It also works with monochrome half blocks, shading and dithering. Omit `--palette` and `--cell-colour`. To keep colour when redirecting, specify a colour mode too.
- **Sampling.** Use `--cell-colour median` to reduce the influence of outliers. Each channel uses the median weighted by pixel overlap and opacity. An even split averages the two middle values. Dots and matched shapes take a second median over their selected samples, weighted by opacity. Brightness for symbol selection still uses the average. The default `--cell-colour average` is faster.
- **Terminal palette.** With explicit `--colour 16` or `--colour 256`, use `--quantise rgb` (default) for RGB distance or `--quantise din99d` for [perceptual distance](https://doi.org/10.1002/col.10066). DIN99d compares more candidates and costs more time. The 16-colour mode uses standard and bright ANSI codes. Their appearance depends on the terminal theme. The 256-colour mode maps RGB to the fixed xterm cube and grey ramp. Named colours keep their slots.

## Shape matching and repeated text

- Use `--symbols sextants` for 2×3 subcells or `--symbols octants` for 2×4. Both use the Braille threshold. Some fonts lack these symbols. Try `--symbols braille` or `--ascii` if the terminal shows boxes.
- Use `--repeat TEXT` in place of a ramp or preset. The 1–64 printable single-column glyphs repeat in row order. Transparent positions and samples below `--threshold` draw nothing but still advance the pattern. Use `--threshold 0` to keep every visible sample.
- Use `--symbols match` for lines and silhouettes. Glyphbolt compares a 4×8 sample of each cell with up to 128 shapes. A brightness range below 32 uses a separate `--fill` ramp, default `' .:-=+*#%@'`. Fully visible cells also use this ramp when the nearest shape misses a sparse highlight. Matching supports colour, manual adjustments and automatic contrast. Turn off outlines and dithering.
- Select shape classes with `--classes ascii,lines,blocks` (the default). The `ascii` class combines `letters`, `digits` and `punctuation`. Use `--exclude` to subtract classes. With `--ascii` the default is just `ascii`. All shape options imply `--symbols match`.
- To import silhouettes, replace the class options with `--font FILE --glyphs TEXT`. Supply 1–64 printable single-column characters, each a single Unicode scalar. Each non-space character must draw ink. The source font determines which character matches. The terminal font determines how that character looks.
- For a [FIGlet or TOIlet font](banners.md#external-fonts), choose a font in a ZIP with `--font-entry NAME`. For TrueType, pass the font file directly. Glyphbolt reads `glyf` outlines from the first face, up to 16 MiB. It uses the advance width and baseline, clips overhangs to the cell and skips hinting. The selected outlines must total fewer than 131,072 line segments, with 16 segments per quadratic curve. CFF, CFF2 and bitmap fonts are unsupported. TrueType is available for image matching only.

Try the [small test font](../tests/images/shapes.ttf) or substitute a local monospace font. The fixture contains original shapes under the [MIT licence](../LICENSE). It is for testing without installation.

```sh
./gbolt image examples/ridge.png --width 64 --font tests/images/shapes.ttf --glyphs ' .AILORT' --colour 256
```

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

Limit SVG to 2 MiB, 2,097,152 pixels, 8,192 elements and 64 nesting levels. Allow up to 256 attributes per element and 32,768 in total. Each reference also counts the work of its target. The pixel count times the number of shapes must fit within 536,870,912. At 1920×1080 this allows 258 shapes and up to 64 opacity layers, including at most eight at once. Long paths or repeated references can also cause `image_limit`. Simplify the source or reduce the document dimensions before retrying.
