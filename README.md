# Glyphbolt

Glyphbolt is a planned terminal art toolkit written in [Blood](https://github.com/anomalyco/blood). The intended command is `glyphbolt`, with `gbolt` as shorthand.

## Feature comparison

**Planning stage.** Glyphbolt has no implemented features yet. The first goal is to establish what existing tools can do. Speed, memory use and rendering quality still need benchmarks.

[Banners and drawing](#banners-and-drawing) · [Images](#images) · [Animation](#animation) · [Diagrams](#diagrams) · [Sources](#sources)

✓ supported · ◐ limited · ✗ no built-in support found · ? unverified

The overview compares shared features. The tables below compare tools within each task. A tick can include a library API or an optional build dependency. Standard input means piped content for rendering. Auto width means the tool can read the terminal width. RGB means 24-bit terminal colour. Animation includes terminal playback and scripted redraws.

| Project | Main use | Standard input | Auto width | RGB | Animation | HTML export | Animated GIF export |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Glyphbolt** | Planned toolkit | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| FIGlet.js | Text banners | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| pyfiglet | Text banners | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| FIGlet | Text banners | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| TOIlet | Banner filters | ✓ | ✓ | ✗ | ✗ | ✓ | ✗ |
| Charcoal | Scripted drawing | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Chafa | Terminal graphics | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| AIC | Image conversion | ✓ | ✓ | ✓ | ◐ | ✗ | ◐ |
| Artem | Image conversion | ✗ | ✓ | ✓ | ✗ | ✓ | ✗ |
| bloodscii | Image conversion | ✗ | ✓ | ✓ | ✓ | ◐ | ◐ |
| bloodascii | Image conversion | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ |
| TTE | Text animation | ✓ | ✓ | ✓ | ✓ | ✗ | ✓ |
| Mermaid | Diagrams | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Drip | Dripping banner | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| bloodflame | Fire simulation | ✗ | ✓ | ✓ | ✓ | ✗ | ✗ |

AIC = ascii-image-converter. TTE = TerminalTextEffects. Mermaid = mermaid-ascii. Drip = blood-lang-drip-demo.

AIC rejects GIFs that require partial-frame placement. Bloodscii exports files in the browser. TTE includes development features such as the interactive editor and GIF/WebP export. TTE image export needs extra dependencies.

### Banners and drawing

#### Fonts

| Feature | Glyphbolt | FIGlet.js | pyfiglet | FIGlet | TOIlet | Charcoal |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Render arbitrary text as large banners | ✗ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Load external FIGlet (.flf) fonts | ✗ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Load TOIlet (.tlf) fonts | ✗ | ✗ | ✓ | ◐ | ✓ | ✗ |
| Read ZIP-compressed font files directly | ✗ | ✗ | ✓ | ✓ | ? | ✗ |
| List available fonts | ✗ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Inspect font metadata or comments | ✗ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Preview a sample in every font | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Check font files for structural errors with a dedicated utility | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Install individual fonts or font packs from the CLI | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| Parse a font from an in-memory string | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Preload fonts and clear the font cache | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Load fonts in a browser | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Render banners synchronously or asynchronously | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |

FIGlet needs a build with TLF support. TOIlet delegates compressed font loading to libcaca, so ZIP support remains unverified.

#### Text layout

| Feature | Glyphbolt | FIGlet.js | pyfiglet | FIGlet | TOIlet | Charcoal |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Use font-defined horizontal kerning and smushing | ✗ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Override horizontal spacing and overlap modes | ✗ | ✓ | ✗ | ✓ | ✓ | ✗ |
| Choose individual smushing rules by bitmask | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Adjust vertical fitting and smushing between lines | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Show hardblank markers in rendered output | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Override left-to-right or right-to-left banner direction | ✗ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Align banners left, centre or right | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| Wrap banners to a specified column count | ✗ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Switch between word and character wrapping | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Reflow paragraph breaks before rendering | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Remap characters with .flc control files | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Strip or normalise blank lines around a banner | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| Set banner foreground and background with RGB values | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |

#### Filters and drawing

| Feature | Glyphbolt | FIGlet.js | pyfiglet | FIGlet | TOIlet | Charcoal |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Apply a rainbow colour filter | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Apply a metallic colour filter | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Chain named filters in a specified order | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Mirror output horizontally | ✗ | ✗ | ✓ | ✗ | ✓ | ✓ |
| Flip output vertically | ✗ | ✗ | ✓ | ✗ | ✓ | ✓ |
| Rotate output by a quarter turn | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ |
| Trim empty canvas margins | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ |
| Add a border to rendered output | ✗ | ✗ | ✗ | ✗ | ✓ | ◐ |
| Export IRC colour codes | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| List output encodings from libcaca | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Script drawings on an expandable character canvas | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Print in multiple directions, including diagonals | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Draw rectangles and polygons | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Flood-fill regions with text | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Set a repeating background pattern | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Copy, reflect or rotate regions with overlap | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Transform glyph shapes during reflection | ✗ | ✗ | ✓ | ✗ | ✓ | ✓ |
| Inspect neighbouring cells in a script | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Animate a canvas with timed refresh loops | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Step through drawings interactively | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Experiment in a drawing REPL | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |

Charcoal can draw a frame manually. TOIlet has a border filter.

### Images

#### Input and formats

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Raster images to ASCII | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Multiple input files per invocation | ✗ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Fetch HTTP or HTTPS images | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| Read file lists with newline or NUL separators | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| PNG and JPEG input | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ |
| GIF input | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ |
| WebP and TIFF input | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ |
| BMP input | ✗ | ? | ✓ | ✓ | ✓ | ✓ |
| QOI input | ✗ | ✓ | ✗ | ✓ | ✓ | ✓ |
| PPM input | ✗ | ✗ | ✗ | ✓ | ✓ | ✓ |
| PGM input with 16-bit samples | ✗ | ✗ | ✗ | ✓ | ✗ | ✓ |
| SVG input | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| AVIF and HEIF input | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| JPEG XL input | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| X Window Dump input | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Apply JPEG EXIF orientation to local files | ✗ | ✓ | ✗ | ✓ | ✓ | ✗ |
| Live refresh when input file changes | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| TGA input | ✗ | ✗ | ✗ | ✓ | ✓ | ✓ |
| OpenEXR, Radiance HDR and Farbfeld input | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| DDS and ICO input | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |

Format support depends on the decoder and build. Chafa’s optional macOS decoder may accept BMP. GIF input alone can mean reading just the first frame.

#### Characters and detail

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Match cell shapes to glyphs | ✗ | ✓ | ✗ | ✗ | ✓ | ✗ |
| Map brightness directly to a user-defined character ramp | ✗ | ✗ | ✓ | ✓ | ✗ | ✓ |
| Choose a custom set of characters | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Built-in character set presets | ✗ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Combine or subtract symbol classes | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Independent fill symbols for gradients | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Import glyph shapes from fonts at runtime | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Repeat supplied text across the image | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Braille dot rendering | ✗ | ✓ | ✓ | ✗ | ✓ | ✗ |
| Adjustable Braille dot threshold | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| Block, sextant and octant symbol sets | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Ordered dithering | ✗ | ✓ | ✗ | ✗ | ✓ | ✗ |
| Error diffusion dithering | ✗ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Noise dithering | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Dither grain size and intensity controls | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Outline extraction | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Hysteresis filter for outlines | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Adjust brightness and contrast independently | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Reverse brightness or adapt to a light background | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Flip horizontally or vertically | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |

Bloodscii uses ordered dithering for Braille. AIC offers Floyd–Steinberg dithering for Braille.

#### Colour and layout

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| 256-colour terminal output | ✗ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Basic ANSI palette (8 or 16 colours) | ✗ | ✓ | ✗ | ✓ | ✓ | ✗ |
| Colour the cell background from the image | ✗ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Fixed foreground colour | ✗ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Greyscale RGB output | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| Green, amber and sepia palettes | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Choose average or median cell colour | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| RGB or DIN99d quantisation | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Adjustable transparency threshold | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Set width or maximum output columns | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Set both width and height in cells | ✗ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Stretch without preserving aspect ratio | ✗ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Set character cell aspect ratio | ✗ | ✓ | ✗ | ✓ | ✗ | ✗ |
| Centre horizontally and vertically | ✗ | ✓ | ✗ | ✓ | ✗ | ✗ |
| Grid of images | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Filename labels with optional links | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Reserve terminal margins | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Decorative frame around image | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |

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
| Save plain text without shell redirection | ✗ | ✗ | ✓ | ✓ | ◐ | ✗ |
| Export ANSI file without shell redirection | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Export SVG | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| Export PNG | ✗ | ✗ | ✓ | ✗ | ◐ | ✗ |
| Choose font and RGBA background for raster exports | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |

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

#### Browser tools

| Feature | Glyphbolt | Chafa | AIC | Artem | bloodscii | bloodascii |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Local browser renderer using WebAssembly | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Live camera conversion in browser | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Record camera as animated ASCII GIF in browser | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Copy text to clipboard in browser | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |

### Animation

#### Text and canvas controls

| Feature | Glyphbolt | TTE | Mermaid | Drip | bloodflame |
| --- | :---: | :---: | :---: | :---: | :---: |
| Read text from a file | ✗ | ✓ | ✓ | ✗ | ✗ |
| Set canvas width or graph width target | ✗ | ✓ | ✓ | ✗ | ✗ |
| Set canvas height | ✗ | ✓ | ✗ | ✗ | ✗ |
| Set text and canvas anchors independently | ✗ | ✓ | ✗ | ✗ | ✗ |
| Wrap input text | ✗ | ✓ | ✗ | ✗ | ✗ |
| Set tab width | ✗ | ✓ | ✗ | ✗ | ✗ |
| Ignore terminal dimensions | ✗ | ✓ | ✗ | ✗ | ✗ |
| Disable colour via CLI flag | ✗ | ✓ | ✗ | ✓ | ✗ |
| Force ASCII drawing characters via CLI | ✗ | ✗ | ✓ | ✓ | ✗ |
| Force xterm 256-colour output | ✗ | ✓ | ✗ | ✗ | ✗ |
| Preserve ANSI colours from input | ✗ | ✓ | ✗ | ✗ | ✗ |
| Override terminal background colour | ✗ | ✓ | ✗ | ✗ | ✗ |
| Choose gradient stops, step counts and direction | ✗ | ✓ | ✗ | ✗ | ✗ |

#### Playback and effects

| Feature | Glyphbolt | TTE | Mermaid | Drip | bloodflame |
| --- | :---: | :---: | :---: | :---: | :---: |
| Change frame rate via CLI | ✗ | ✓ | ✗ | ✓ | ✗ |
| Choose a random seed via CLI | ✗ | ✓ | ✗ | ✓ | ✗ |
| Run continuously | ✗ | ✓ | ✗ | ✓ | ✓ |
| Limit frame count via CLI | ✗ | ✗ | ✗ | ✓ | ✗ |
| Render one mid-animation snapshot | ✗ | ✗ | ✗ | ✓ | ✗ |
| Animate inline without switching screens | ✗ | ✓ | ✗ | ✗ | ✗ |
| Select a random effect from an inclusion or exclusion list | ✗ | ✓ | ✗ | ✗ | ✗ |
| Repeat effects a set number of times | ✗ | ✓ | ✗ | ✗ | ✗ |
| Reuse the canvas for successive effects | ✗ | ✓ | ✗ | ✗ | ✗ |
| Hold the final frame | ✗ | ✓ | ✗ | ✗ | ✗ |
| Suppress the final newline | ✗ | ✓ | ✗ | ✗ | ✗ |
| Use an interactive effect picker | ✗ | ✓ | ✗ | ✗ | ✗ |
| Generate shell completions | ✗ | ✓ | ✗ | ✗ | ✗ |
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
| Animate splashes and pool ripples | ✗ | ✗ | ✗ | ✓ | ✗ |
| Simulate rising fire with heat diffusion and cooling | ✗ | ✗ | ✗ | ✗ | ✓ |
| Map heat to characters and background glow | ✗ | ✗ | ✗ | ✗ | ✓ |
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
| Render Mermaid graphs and flowcharts | ✗ | ✓ |
| Choose left-to-right or top-down layout | ✗ | ✓ |
| Set horizontal and vertical node spacing | ✗ | ✓ |
| Set padding inside node borders | ✗ | ✓ |
| Compact graph spacing to a width target and warn on overflow | ✗ | ✓ |
| Show graph coordinates | ✗ | ✓ |
| Route labelled edges around nodes | ✗ | ✓ |
| Parse chained edges and grouped endpoints | ✗ | ✓ |
| Colour graph nodes with Mermaid classes | ✗ | ✓ |
| Draw framed subgraphs including isolated nodes | ✗ | ✓ |

#### Sequence diagrams

| Feature | Glyphbolt | Mermaid |
| --- | :---: | :---: |
| Render Mermaid sequence diagrams | ✗ | ✓ |
| Declare actors and participant aliases | ✗ | ✓ |
| Group participants in labelled boxes | ✗ | ✓ |
| Create and destroy participants during a sequence | ✗ | ✓ |
| Render stacked activation bars | ✗ | ✓ |
| Draw solid, dotted, crossed, asynchronous and bidirectional messages | ✗ | ✓ |
| Draw central connections and self-messages | ✗ | ✓ |
| Number messages automatically | ✗ | ✓ |
| Place notes beside or across lifelines | ✗ | ✓ |
| Nest loop and optional fragments | ✗ | ✓ |
| Draw alternative and parallel branches | ✗ | ✓ |
| Draw critical, option, break and rectangle fragments | ✗ | ✓ |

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

Source and documentation review on 1 January 2027. Links point to the inspected default-branch commits. Released packages may differ. No upstream programs were run.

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
