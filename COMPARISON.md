# Feature comparison

The tables describe the verified commands and library. See the [performance checks](benchmarks/README.md) for reproducible measurements.

[Banners and drawing](#banners-and-drawing) · [Images](#images) · [Animation](#animation) · [Diagrams](#diagrams) · [Sources](#sources)

✓ supported · ◐ limited · ✗ no built-in support found · ? unverified

The overview compares shared features. The tables below compare tools within each task. A tick can include a library API or an optional build dependency. Standard input means piped content for rendering. Auto width means the tool can read the terminal width. RGB means 24-bit terminal colour. Animation includes terminal playback and scripted redraws.

| Project | Main use | Standard input | Auto width | RGB | Animation | HTML export | Animated GIF export |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Glyphbolt** | Text, banners, drawings, images, diagrams and animation | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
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

## Banners and drawing

### Fonts

| Feature | Glyphbolt | FIGlet.js | pyfiglet | FIGlet | TOIlet | Charcoal |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Render arbitrary text as large banners | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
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

Glyphbolt draws five-row ASCII letters and preserves other visible graphemes in [outlined keycaps](docs/banners.md#unicode-banners). [External fonts](docs/banners.md#external-fonts) can supply artwork for Unicode codes, including directly composed accents. A keycap shows the original label at terminal size. Glyphbolt relies on the viewer's font and does not shape connected scripts.

FIGlet enables TLF by default. FIGlet.js parses uncompressed TLF data, but its loader looks for `.flf` files. TOIlet uses libcaca for spacing and needs zlib support in libcaca for ZIP fonts. The pyfiglet preview script ships in the source tree only.

### Text layout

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

Glyphbolt reads HZ, Shift-JIS and ISO 2022 through [control files](docs/banners.md#paragraphs-and-input-encodings). The supplied generator covers HZ, standard Shift-JIS and ISO-2022-JP.

### Filters and drawing

Use [`text --filter`](docs/banners.md#filtering-text-and-banners) for the normal-size lettering that TOIlet calls `term`. Glyphbolt reads the text directly. It needs no font file.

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
| Export IRC colour codes | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Export banners as SVG or TGA | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Export PostScript, troff or BBCode | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| List available export formats | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Script drawings on an expandable character canvas | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Print in multiple directions, including diagonals | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Draw rectangles and polygons | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Flood-fill regions with text | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Set a repeating background pattern | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Copy the canvas or overlap it with a reflection or rotation | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Transform glyph shapes during reflection | ✓ | ✗ | ✓ | ✗ | ✓ | ✓ |
| Inspect neighbouring cells in a script | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Animate a canvas with timed refresh loops | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Step through drawing operations with a timed delay | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Experiment in a drawing REPL | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ |

Glyphbolt [exports](docs/exports.md) text, banners, drawings and image grids with the same encoders.

Glyphbolt uses its own [drawing instructions](docs/drawing.md#drawing-on-a-canvas). Use `cell` with explicit coordinates to inspect neighbours. Reflections transform supported directional symbols and leave other glyphs unchanged.

Glyphbolt [plays finite scripts](docs/drawing.md#timed-drawing) with `draw --play --loops N` and `refresh [MS]` instructions. Use `draw --step-ms N` to see each canvas operation. Repeats reuse the prepared frames. Only ANSI terminals apply the delays.

TOIlet can crop all four margins and apply a border. The pyfiglet option strips blank rows. Charcoal scripts can trim right padding, crop to a specified size and draw a frame manually.

## Images

### Input and formats

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Raster images to ASCII | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Documented image conversion library API | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Multiple input files per invocation | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Fetch HTTP or HTTPS images | ✓ | ✗ | ✓ | ✓ | ✗ | ✗ |
| Read file lists with newline or NUL separators | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| PNG and JPEG input | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| GIF input | ✓ | ✓ | ◐ | ✓ | ✓ | ✓ |
| WebP and TIFF input | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| BMP input | ✓ | ◐ | ✓ | ✓ | ✓ | ✓ |
| QOI input | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ |
| PPM input | ✓ | ◐ | ✗ | ✓ | ✓ | ✓ |
| PGM input with 16-bit samples | ✓ | ◐ | ✗ | ✓ | ✗ | ✓ |
| SVG input | ◐ | ✓ | ✗ | ✗ | ◐ | ✗ |
| AVIF and HEIF input | ✗ | ✓ | ✗ | ✗ | ◐ | ✗ |
| JPEG XL input | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| X Window Dump input | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Apply JPEG EXIF orientation to local files | ✓ | ✓ | ✗ | ✓ | ✓ | ✗ |
| Live refresh when input file changes | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| TGA input | ✓ | ◐ | ✗ | ✓ | ◐ | ◐ |
| OpenEXR and Radiance HDR input | ◐ | ◐ | ✗ | ✓ | ✗ | ✗ |
| Farbfeld input | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| DDS and ICO input | ◐ | ◐ | ✗ | ✓ | ✗ | ✗ |

- Glyphbolt [fetches a single image](docs/images.md#http-and-https-input) with `--url` and the optional system curl (7.63.0 or later). The limits are 16 MiB, three redirects and twelve seconds.
- Glyphbolt [watches a local file](docs/images.md#watch-a-file) for content changes, including replacements at the same path.
- Glyphbolt combines the Blood 0.0.30 image and SVG packages with local decoders. The [static SVG profile](docs/images.md#static-svg) supports shapes, paths and linear gradients. Convert text to paths and flatten filters before use. See [formats and limits](docs/images.md#converting-images) and [supported image profiles](docs/images.md#supported-image-profiles).
- Glyphbolt accepts [up to 64 local images](docs/images.md#image-batches-and-layout). Use paths or read a UTF-8 list from a regular file or stdin.
- Chafa can use optional codecs. Its macOS ImageIO fallback accounts for the ◐ marks above. ImageIO decoded sample files for each of those formats on macOS 26.7.3, including 16-bit PGM. Other system versions may differ.
- Both Blood tools use a decoder that detects TGA 2.0 files with a footer. Bloodscii can also fall back to the browser for formats such as SVG and AVIF. HEIF support depends on the browser.
- GIF input can mean reading only the first frame. AIC needs `--only-save` to mix GIFs with stills or process several GIFs together.

### Characters and detail

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Match cell shapes to glyphs | ✓ | ✓ | ✗ | ✗ | ✓ | ✗ |
| Map brightness directly to a user-defined character ramp | ✓ | ✗ | ✓ | ✓ | ✗ | ✓ |
| Choose a custom set of characters | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Built-in character set presets | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Combine or subtract symbol classes | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Independent fill symbols for gradients | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Import glyph shapes from fonts at runtime | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Repeat supplied text across the image | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Braille dot rendering | ✓ | ✓ | ✓ | ✗ | ✓ | ✗ |
| Adjustable Braille dot threshold | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ |
| Block, sextant and octant symbol sets | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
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

Runtime shape import supports up to 64 characters from FIGlet, TOIlet and TrueType fonts. Glyphbolt reads `glyf` outlines from the first face, without CFF or CFF2 support. The terminal needs glyphs for the chosen [symbols](docs/images.md#shape-matching-and-repeated-text).

For custom character sets, bloodscii reduces text to printable ASCII. Bloodascii indexes bytes and AIC uses byte offsets, so use ASCII for reliable results in both.

Bloodscii uses ordered dithering for Braille. AIC offers Floyd–Steinberg dithering for Braille.

### Colour and layout

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| 256-colour terminal output | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Basic ANSI palette (8 or 16 colours) | ✓ | ✓ | ✗ | ✓ | ✓ | ✗ |
| Colour the cell background from the image | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Fixed foreground colour | ✓ | ◐ | ✓ | ✗ | ✗ | ✗ |
| Render without colour | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Greyscale RGB output | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ |
| Green, amber and sepia palettes | ✓ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Choose average or median cell colour | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| RGB or DIN99d quantisation | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Adjustable transparency threshold | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Set width or maximum output columns | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Set height and derive width from the aspect ratio | ✓ | ✓ | ✓ | ◐ | ✗ | ✗ |
| Set both width and height in cells | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Stretch without preserving aspect ratio | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Set character cell aspect ratio | ✓ | ✓ | ✗ | ✓ | ✗ | ✗ |
| Centre horizontally and vertically | ✓ | ✓ | ✗ | ✓ | ✗ | ✗ |
| Grid of images | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Filename labels with optional links | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Reserve terminal margins | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Decorative frame around image | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |

Glyphbolt uses [16 ANSI colours](docs/images.md#choosing-colours) for the basic palette. Use `--fg` for a single foreground. Use `--quantise` with explicit 16- or 256-colour output.

Glyphbolt fits [frames, labels, gaps and margins](docs/images.md#arranging-the-images) inside the requested box. Use `--labels --links` for local file links on colour terminals.

Chafa’s `--fg` describes the display palette in two-colour and uncoloured modes. It does not force the terminal foreground colour. Artem defaults to 80 columns. Its `--width` and `--height` options use terminal dimensions and require a detectable terminal size.

### Playback and files

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Play animated GIFs in the terminal | ✓ | ✓ | ◐ | ✗ | ✓ | ✗ |
| Animated PNG playback | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Animated AVIF playback | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Animated JPEG XL playback | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Animated WebP playback | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Choose still output for an animation | ✓ | ✓ | ✗ | ✗ | ✓ | ✗ |
| Playback speed or frame rate override | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Timed slideshow | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Save plain text without shell redirection | ✓ | ✗ | ✓ | ✓ | ◐ | ✗ |
| Export ANSI file without shell redirection | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Export SVG | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Export PNG | ✓ | ✗ | ✓ | ✗ | ◐ | ✗ |
| Choose font and background colour for raster exports | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ |

Glyphbolt [plays local animations](docs/images.md#playback-and-snapshots) with `--play`. Use `--snapshot` for a zero-based frame or `--slideshow-ms` for a series of stills. Infinite files play once by default. GIF [background disposal](docs/image-animation.md) can restore a palette colour where Chrome shows transparency.

Glyphbolt supports [TrueType fonts and background alpha](docs/exports.md#raster-fonts-and-backgrounds) for PNG, TGA, animated GIF and WebP. GIF has binary transparency. AIC supports background alpha for PNG and RGB backgrounds for GIF. When stdout is redirected, Artem may need `CLICOLOR_FORCE=1` to retain colour in ANSI and SVG files.

### Terminal protocols and performance

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Stream images via Kitty graphics protocol | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Stream images via iTerm2 graphics protocol | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Sixel output | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Graphics passthrough for tmux and screen | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Probe terminal capabilities interactively | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Control escape sequence compression | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Set CPU thread limit | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Set conversion effort or quality budget | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Use relative cursor positioning | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Limit disruptive escape sequences in polite mode | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Clear the screen before each file | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Set viewport dimensions separately from image dimensions | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Toggle image preprocessing | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Provide shell completion scripts | ✓ | ✓ | ✗ | ✓ | ✗ | ✗ |

Glyphbolt can [align rows at the cursor, clear the screen or stream finite frames quietly](docs/images.md#screen-controls). Cursor and screen changes require a terminal and character output.

Glyphbolt can [limit image conversion](docs/images.md#image-threads) to 1–8 concurrent row workers. Decoding and output stay serial.

Glyphbolt uses exact area sampling by default. [Preview quality](docs/images.md#preview-quality) limits samples per point and can stretch tones and boost saturation.

The [image viewport](docs/images.md#image-viewport) positions character output independently of its sampling size.

Glyphbolt sends [one decoded raster](docs/images.md#terminal-graphics) at its original size. Passthrough supports one explicit multiplexer. Compression controls ANSI cell repeats, Kitty zlib and Sixel repeats. Automatic selection checks the environment and output size without sending queries. A separate [interactive probe](docs/images.md#interactive-probe) waits up to 150 ms for replies on a direct terminal.

### Browser tools

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Local browser renderer using WebAssembly | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Paste or drop an image in the browser | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Live camera conversion in browser | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Record camera as animated ASCII GIF in browser | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Copy text to clipboard in browser | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |

## Animation

### Text and canvas controls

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
| Declare the terminal background colour for fades | ✓ | ✓ | ✗ | ✗ | ✗ |
| Choose gradient stops, step counts and direction | ✓ | ✓ | ✗ | ✗ | ✗ |

Glyphbolt supports layout and input colours for static text, banners and [text animation](docs/animation.md). Fades and gradients apply to animation. Input colour support covers standard, bright, indexed and RGB foreground and background SGR with semicolon or colon separators.

### Playback and effects

| Feature | Glyphbolt | TTE | Mermaid | Drip | bloodflame |
| --- | :---: | :---: | :---: | :---: | :---: |
| Change frame rate via CLI | ✓ | ✓ | ✗ | ✓ | ✗ |
| Choose a random seed via CLI | ✓ | ✓ | ✗ | ✓ | ✗ |
| Run continuously | ✓ | ✓ | ✗ | ✓ | ✓ |
| Limit frame count via CLI | ✓ | ✗ | ✗ | ✓ | ✗ |
| Render one mid-animation snapshot via the CLI | ✓ | ✗ | ✗ | ✓ | ✗ |
| Animate inline without switching screens | ✓ | ✓ | ✗ | ✗ | ✗ |
| Animate in the alternate screen | ✓ | ✓ | ✗ | ✓ | ✓ |
| Select a random effect from an inclusion or exclusion list | ✓ | ✓ | ✗ | ✗ | ✗ |
| Repeat effects a set number of times | ✓ | ✓ | ✗ | ✗ | ✗ |
| Reuse the canvas for successive effects | ✓ | ✓ | ✗ | ✗ | ✗ |
| Hold the final frame | ✓ | ✓ | ✗ | ✗ | ✗ |
| Suppress the final newline | ✓ | ✓ | ✗ | ✗ | ✗ |
| Use an interactive effect picker | ✓ | ✓ | ✗ | ✗ | ✗ |
| Edit text and step through frames interactively | ✓ | ✓ | ✗ | ✗ | ✗ |
| Generate shell completions | ✓ | ✓ | ✓ | ✗ | ✗ |
| Load custom effect plugins | ✓ | ✓ | ✗ | ✗ | ✗ |
| Configure effects through generated CLI flags | ✓ | ✓ | ✗ | ✗ | ✗ |
| Iterate rendered frames from a library | ✓ | ✓ | ✗ | ✗ | ✗ |
| Animate characters along waypoints and curves | ✓ | ✓ | ✗ | ✗ | ✗ |
| Set movement easing | ✓ | ✓ | ✗ | ✗ | ✗ |
| Sequence symbol and colour changes in scenes | ✓ | ✓ | ✗ | ✗ | ✗ |
| Trigger callbacks on path and scene events | ✓ | ✓ | ✗ | ✗ | ✗ |
| Save and replay terminal frame recordings | ✓ | ✓ | ✗ | ✗ | ✗ |
| Shuffle a directory of recordings | ✓ | ✓ | ✗ | ✗ | ✗ |
| Export animated WebP | ✓ | ✓ | ✗ | ✗ | ✗ |
| Animate arbitrary input text | ✓ | ✓ | ✗ | ✗ | ✗ |

Glyphbolt plays [thirty-seven text effects](docs/animation.md#choosing-an-effect) inline or on the alternate screen. Use `animate --list-effects` to list them. Use `--effect random` with optional `--include` and `--exclude` lists to select one by seed. Use `--effect slide,rain --loops 2` for two complete passes on one canvas. Continuous playback and timed holds require an ANSI terminal. Redirected frames are finite and unpaced. The [Blood API](docs/animation.md#blood-library) exposes custom motion, scene keys and callbacks.

Glyphbolt [exports finite playback](docs/animation-encoding.md) as GIF or lossless WebP. Each file can contain up to 2,046 frames. GIF stores delays in 10 ms ticks and WebP in 1 ms ticks. The encoder rounds cumulative frame times.

Glyphbolt saves [GBR1 recordings](docs/recordings.md) of rendered text effects, simulations, timed drawings, animated images and slideshows. `replay --shuffle DIR --seed 7` plays each local `.gbr` file once in a repeatable order. A run accepts up to 64 files, 16 MiB and 65,536 frames in total. The format is specific to Glyphbolt.

Glyphbolt’s [interactive picker](docs/animation.md#interactive-picker) browses the catalogue, previews playback and steps through individual frames. It needs ANSI terminal input and output. The editor accepts one plain UTF-8 line up to 1024 bytes. Use `--effect` and `--snapshot` for scripts.

Glyphbolt generates [one numeric flag per built-in effect](docs/animation.md#built-in-effect-settings) and numeric or RGB flags for a [declarative plugin](docs/animation.md#local-effect-plugins) loaded from an explicit local file. Run `animate --effect waves --help` or `animate --plugin examples/arc.effect --help` to see names, defaults and bounds. Built-in flags require one explicit name. The picker, random selection and lists use defaults.

Drip renders inline only for a single snapshot. Its banner text is fixed. Bloodflame seeds its simulation internally.

### Simulations

| Feature | Glyphbolt | TTE | Mermaid | Drip | bloodflame |
| --- | :---: | :---: | :---: | :---: | :---: |
| Pulse a fixed BLOOD banner with a heartbeat | ✓ | ✗ | ✗ | ✓ | ✗ |
| Simulate stretching drips and falling droplets | ✓ | ✗ | ✗ | ✓ | ✗ |
| Animate splash ripples and a filling blood pool | ✓ | ✗ | ✗ | ✓ | ✗ |
| Simulate rising fire with heat diffusion and cooling | ✓ | ✗ | ✗ | ✗ | ✓ |
| Map heat to characters and background glow | ✓ | ✗ | ✗ | ✗ | ✓ |
| Animate drifting sparks above the fire | ✓ | ✗ | ✗ | ✗ | ✓ |
| Adjust fire intensity with arrow keys | ✓ | ✗ | ✗ | ✗ | ✓ |
| Resize the active simulation with the terminal | ✓ | ✗ | ✗ | ✗ | ✓ |

Glyphbolt [simulates fire and a dripping BLOOD banner](docs/simulations.md) from a fixed seed. Use `simulate fire --intensity 70` for fixed fuel or add `--interactive` for Up and Down on a terminal. Both modes follow terminal resizes on axes without an explicit size. Drip switches to single-row lettering on small canvases and needs at least 5×4 cells.

<details>
<summary>Individual text effects (37)</summary>

### Effect names

| Feature | Glyphbolt | TTE | Mermaid | Drip | bloodflame |
| --- | :---: | :---: | :---: | :---: | :---: |
| beams | ✓ | ✓ | ✗ | ✗ | ✗ |
| binarypath | ✓ | ✓ | ✗ | ✗ | ✗ |
| blackhole | ✓ | ✓ | ✗ | ✗ | ✗ |
| bouncyballs | ✓ | ✓ | ✗ | ✗ | ✗ |
| bubbles | ✓ | ✓ | ✗ | ✗ | ✗ |
| burn | ✓ | ✓ | ✗ | ✗ | ✗ |
| colorshift | ✓ | ✓ | ✗ | ✗ | ✗ |
| crumble | ✓ | ✓ | ✗ | ✗ | ✗ |
| decrypt | ✓ | ✓ | ✗ | ✗ | ✗ |
| errorcorrect | ✓ | ✓ | ✗ | ✗ | ✗ |
| expand | ✓ | ✓ | ✗ | ✗ | ✗ |
| fireworks | ✓ | ✓ | ✗ | ✗ | ✗ |
| highlight | ✓ | ✓ | ✗ | ✗ | ✗ |
| laseretch | ✓ | ✓ | ✗ | ✗ | ✗ |
| matrix | ✓ | ✓ | ✗ | ✗ | ✗ |
| middleout | ✓ | ✓ | ✗ | ✗ | ✗ |
| orbittingvolley | ✓ | ✓ | ✗ | ✗ | ✗ |
| overflow | ✓ | ✓ | ✗ | ✗ | ✗ |
| pour | ✓ | ✓ | ✗ | ✗ | ✗ |
| print | ✓ | ✓ | ✗ | ✗ | ✗ |
| rain | ✓ | ✓ | ✗ | ✗ | ✗ |
| randomsequence | ✓ | ✓ | ✗ | ✗ | ✗ |
| rings | ✓ | ✓ | ✗ | ✗ | ✗ |
| scattered | ✓ | ✓ | ✗ | ✗ | ✗ |
| slice | ✓ | ✓ | ✗ | ✗ | ✗ |
| slide | ✓ | ✓ | ✗ | ✗ | ✗ |
| smoke | ✓ | ✓ | ✗ | ✗ | ✗ |
| spotlights | ✓ | ✓ | ✗ | ✗ | ✗ |
| spray | ✓ | ✓ | ✗ | ✗ | ✗ |
| swarm | ✓ | ✓ | ✗ | ✗ | ✗ |
| sweep | ✓ | ✓ | ✗ | ✗ | ✗ |
| synthgrid | ✓ | ✓ | ✗ | ✗ | ✗ |
| thunderstorm | ✓ | ✓ | ✗ | ✗ | ✗ |
| unstable | ✓ | ✓ | ✗ | ✗ | ✗ |
| vhstape | ✓ | ✓ | ✗ | ✗ | ✗ |
| waves | ✓ | ✓ | ✗ | ✗ | ✗ |
| wipe | ✓ | ✓ | ✗ | ✗ | ✗ |

</details>

## Diagrams

### Web interface and flowcharts

| Feature | Glyphbolt | Mermaid |
| --- | :---: | :---: |
| Host a browser-based diagram renderer | ✗ | ✓ |
| Render diagrams over HTTP with result caching | ✗ | ✓ |
| Detect Mermaid diagram type | ✓ | ✓ |
| Print a diagram title from YAML frontmatter | ✓ | ✓ |
| Render Mermaid graphs and flowcharts | ✓ | ✓ |
| Choose left-to-right or top-down layout | ✓ | ✓ |
| Set horizontal and vertical node spacing | ✓ | ✓ |
| Set padding inside node borders | ✓ | ✓ |
| Compact graph spacing to a width target and warn on overflow | ✓ | ✓ |
| Show graph coordinates | ✓ | ✓ |
| Route labelled edges around nodes | ✓ | ✓ |
| Draw dotted, thick, open, circle-ended and cross-ended edges | ✓ | ✓ |
| Parse chained edges and grouped endpoints | ✓ | ✓ |
| Colour graph node labels with Mermaid classes | ✓ | ✓ |
| Draw framed subgraphs including isolated nodes | ✓ | ✓ |

Glyphbolt detects graph, flowchart, sequence and entity relationship headers. All four accept a [frontmatter title](docs/diagrams.md#diagram-titles) as a plain or quoted line or a literal or folded block. The reader supports a subset of YAML. It skips configuration and does not expand aliases or tags.

The [local flowchart renderer](docs/diagrams.md#flowcharts) draws 14 node outlines using delimiters or [shape and label attributes](docs/diagrams.md#shape-and-label-attributes). Edges can connect nodes across frames or [link named subgraphs](docs/diagrams.md#links-to-named-subgraphs) by unique ID, including before their declaration. A blocked route reports the source line.

Square-bracketed nodes accept [physical line breaks](docs/diagrams.md#multiline-node-labels). Both `graph` and `flowchart` also accept `\n` between statements. Glyphbolt rendered 142 of the 145 [pinned graph fixtures](https://github.com/AlexanderGrooff/mermaid-ascii/tree/17ba896e3b5b646680fce752a0adebde4d4fe3e6/pkg/graph/testdata) with the fixture settings supplied as options. One fixture refers to an undefined class and two contain unmatched delimiters. Glyphbolt reports these as errors.

The check covers local graph rendering. Syntax and layout can differ from the [reference parser](https://github.com/AlexanderGrooff/mermaid-ascii/blob/17ba896e3b5b646680fce752a0adebde4d4fe3e6/pkg/graph/parse.go). For example, Glyphbolt groups `A&B` like `A & B`. Use `A["R&D"]` for a literal ampersand. Glyphbolt also reverses the layout for `RL` and `BT` and draws empty frames that the reference can omit.

### Sequence diagrams

| Feature | Glyphbolt | Mermaid |
| --- | :---: | :---: |
| Render Mermaid sequence diagrams | ✓ | ✓ |
| Declare actors and participant aliases | ✓ | ✓ |
| Group participants in labelled boxes | ✓ | ✓ |
| Create and destroy participants during a sequence | ✓ | ✓ |
| Highlight active lifelines, including nested activations | ✓ | ✓ |
| Draw solid, dotted, crossed, asynchronous and bidirectional messages | ✓ | ✓ |
| Draw central connections and self-messages | ✓ | ✓ |
| Number messages automatically | ✓ | ✓ |
| Place notes beside or across lifelines | ✓ | ✓ |
| Nest loop and optional fragments | ✓ | ✓ |
| Draw alternative and parallel branches | ✓ | ✓ |
| Draw critical, option, break and rectangle fragments | ✓ | ✓ |

The [local sequence renderer](docs/diagrams.md#sequence-diagrams) handled 94 of the 96 pinned [Unicode](https://github.com/AlexanderGrooff/mermaid-ascii/tree/17ba896e3b5b646680fce752a0adebde4d4fe3e6/cmd/testdata/sequence) and [ASCII](https://github.com/AlexanderGrooff/mermaid-ascii/tree/17ba896e3b5b646680fce752a0adebde4d4fe3e6/cmd/testdata/sequence-ascii) fixtures. Both remaining files contain the same literal control byte. Glyphbolt rejects it. The 59 distinct safe inputs also rendered identically with semicolons or an escaped `\n` after the header and between statements.

Creation and destruction bind to the next message across notes, declarations and fragments. Late declarations keep the original lane order. A late box repeats its frame around each run of adjacent members, leaving skipped lanes outside. Only notes interpret `wrap:` and `nowrap:`. A fragment widens to contain its labels, notes, self-messages and nested frames.

The check covers local syntax and rendering. Layout differs from the [reference renderer](https://github.com/AlexanderGrooff/mermaid-ascii/blob/17ba896e3b5b646680fce752a0adebde4d4fe3e6/pkg/sequence/renderer.go). Glyphbolt draws actors, repeats surviving names in a footer, keeps explicit label breaks and substitutes non-ASCII glyphs in strict ASCII mode. Like the pinned renderer, Glyphbolt uses one heavy line for nested activations. Frame borders ignore alpha and HSL fills. Sequence labels decode decimal codes, HTML 4 names and `#apos;`. Use `#59;` for a literal semicolon. IDs stay literal.

### Entity relationship diagrams

| Feature | Glyphbolt | Mermaid |
| --- | :---: | :---: |
| Render Mermaid entity relationship diagrams | ✓ | ✓ |
| Parse crow’s-foot, numeric and word cardinalities | ✓ | ✓ |
| Distinguish identifying and non-identifying relationships | ✓ | ✓ |
| Separate relationship labels into routing lanes | ✓ | ✓ |
| Draw attribute tables with types, key markers and comments | ✓ | ✓ |
| Render entity aliases and self-relationships | ✓ | ✓ |

Glyphbolt draws [local entity tables](docs/diagrams.md#entity-relationship-diagrams) in first-use order. It keeps attribute values and relationship labels on one line. Style and direction directives do not control the layout. The renderer can stack tables and reuse lanes for disjoint links.

## Sources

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
