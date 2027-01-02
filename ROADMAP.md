# Glyphbolt roadmap

Build a useful command first. The first release candidate should let a person or an AI agent pipe text into Glyphbolt, generate an 80-column ASCII banner and save it in a README without a terminal or manual cleanup.

The long-term target is the union of the capabilities in the [feature comparison](COMPARISON.md). Checked steps are complete. Check off a step only when the corresponding behaviour passes its acceptance checks. The feature comparison records what actually ships.

## Implementation order

Start with milestones 1 and 2. Then the drawing, image and diagram work can proceed independently. Build the animation engine before adding timed drawing, animated image playback or effects. Add browser and network interfaces after the local renderers work.

The numbers in brackets refer to the **265 detail rows** of the [baseline comparison](https://github.com/danjdewhurst/glyphbolt/blob/fdf490be9b0ceca5fc48c97696f208f9d75b97d6/README.md#fonts), counted from “Render arbitrary text in large banners” through “Render entity aliases and self-relationships”. Each row has one owner below. The six overview capabilities are tracked separately at the end.

## 1. Establish the Blood library and CLI

- [x] Pin the Blood toolchain. Create the library and the `glyphbolt` command. Add build, type, lint and test checks for a clean checkout.
- [x] Add the `gbolt` shorthand and verify identical behaviour under both names.
- [x] Define a character grid with display widths, styles and explicit bounds. Read files and stdin, expand tabs, wrap text and position text and canvas independently. Support automatic terminal sizing, explicit dimensions and ignoring terminal size. [149–155]
- [x] Separate terminal detection from rendering. Support plain ASCII, no colour, forced 256 colours and safe parsing of input colours. Keep other terminal controls out of user content. [156–159]
- [x] Document current options, defaults, short examples and exit codes in built-in help. Offer structured errors on stderr.
- [x] Send artwork to stdout. Offer non-interactive rendering options and generated shell completions. [176]

**Exit check.** Run both command names with a terminal, a pipe and closed stdin. Compare output bytes for fixed inputs. Verify invalid input exits promptly, a closed pipe stops work and redirected output contains no unsolicited controls.

## 2. Ship the first banner workflow

- [x] Bundle a redistributable font. Render plain ASCII banners with a column limit and word or character wrapping. Save output directly without overwriting an existing file unless explicitly requested. [21–22]
- [x] Render arbitrary text in large banners. Preserve visible graphemes in [outlined keycaps](docs/banners.md#unicode-banners) when the font lacks matching artwork. [1]

**First release candidate.** The [agent example](docs/agents.md) and [release CLI tests](tests/test_render.py) exercise this workflow. Pipe text into both commands without a terminal. Verify that each saved banner matches stdout, fits within 80 columns and contains no escape codes. Check that a second run protects the original file. The remaining font work can ship later.

### Distribute the first release

- [ ] Target macOS and Linux on ARM64 and x86-64. Document and test the minimum CPU, OS and runtime requirements for each target. Verify a build on an Intel Mac before listing it as supported.
- [ ] Use GitHub Actions to build and test binaries on each version tag. Include the licence and applicable third-party notices in each archive. Upload all supported archives and SHA-256 checksums before publishing the GitHub release. Verify that the [performance report](benchmarks/README.md) is attached after publication.
- [ ] Document a one-line shell installer in the README. Detect the OS and architecture. Explain any incompatibility and stop before installation. Verify the archive checksum and install `glyphbolt` and `gbolt` in `~/.local/bin` without sudo. Show how to add that directory to `PATH` if needed.
- [ ] Default to the latest stable release. Support installing a specific version and upgrading an existing installation.

**Install check.** On a clean machine for each target, run the one-liner without a compiler or interactive prompts. Aim to render the first banner in under 30 seconds, including the download. Record the network conditions. Verify that both command names produce identical output. Check that `--version` matches the release tag after a pinned install and again after an upgrade. Confirm that a checksum failure leaves the working installation intact.

**After the first release.** Add a Homebrew formula and test installation and upgrades with both command names.

### Complete font support

- [x] Parse external FIGlet and TOIlet fonts, including ZIP files. List, inspect, preview, validate and install fonts and packs. Bound decompression and reject unsafe paths. [2–9]
- [x] Parse in-memory fonts. [10]
- [x] Support cache preload and eviction, and synchronous and asynchronous rendering. [11, 13]
- [x] Implement horizontal and vertical fitting, kerning, smushing rules and bitmasks, hardblanks, direction and alignment. [14–20]
- [x] Handle paragraph joining, control files, legacy encodings and blank lines. [23–26]
- [x] Set named or RGB colours. [27–28]

**Exit check.** Compare fixed-font output with reference banners at narrow, exact-fit and wide widths. Cover right-to-left text, malformed fonts, pack installation, cache resets, control files and legacy encodings. Generate the README banner unattended. Record startup time and peak memory for the release build.

## 3. Add filters and programmable drawing

- [x] Chain rainbow and metallic filters on banners or normal text. Mirror, flip, rotate in 45° increments, crop and frame the result. [29–38]
- [x] Add an expandable canvas with directional printing, shapes, flood fill, repeating backgrounds, copying, overlapping transformations, reflected glyphs and cell inspection. Bound canvas growth and script work. [43–50]
- [x] Expose the same drawing operations in a REPL. [53]
- [x] [Play timed refresh loops and step through drawing operations](docs/drawing.md#timed-drawing). Bound playback by passes and frames. [51–52]

**Exit check.** Compare a scripted drawing with its REPL equivalent. Check diagonal lines, reflected corners, overlapping copies and flood fills at the boundary. Replay timed operations with a controlled clock.

## 4. Convert still images

- [x] Publish a still image-to-ASCII library API and convert local PNG and JPEG files. Bound input bytes, pixel counts and decoded dimensions. [54–55, 59]
- [x] Apply JPEG EXIF orientation before sizing, with an option to keep the stored orientation. [70]
- [x] Convert multiple local files and read newline or NUL lists from a file or pipe. [56, 58]
- [x] [Refresh an image](docs/images.md#watch-a-file) when a local file changes or an editor replaces it. [71]
- [x] Fetch [one HTTP or HTTPS image](docs/images.md#http-and-https-input) with `--url`. Limit download size, time and redirects. [57]
- [x] Decode still GIF, WebP, TIFF, BMP, QOI, PPM and both TGA variants. Report available codecs with `image --formats`. [60–64, 72]
- [x] Decode 16-bit PGM, XWD and Farbfeld. [65, 69, 74]
- [ ] Extend [OpenEXR and DDS coverage](docs/images.md#supported-image-profiles). Radiance HDR, common OpenEXR scanlines, single DDS textures through BC3 and ICO already work. [73, 75]
- [ ] Extend [static SVG input](docs/images.md#static-svg) beyond shapes, paths and linear gradients to include clipping, masks and text. [66]
- [ ] Add still decoding for AVIF, HEIF and JPEG XL. [67–68]
- [x] Map brightness to presets or custom characters. Render Braille with a configurable threshold. [77–79, 84–85]
- [x] Add glyph shape matching, symbol classes, fill symbols and repeated text. Extend block symbols with sextant and octant shapes. [76, 80–81, 83, 86]
- [x] Import runtime glyph shapes from FIGlet, TOIlet and TrueType outline fonts. [82]
- [x] Adjust brightness and contrast independently, reverse the ramp and flip images. [93, 95–96]
- [x] Add ordered, error diffusion and noise dithering with grain and intensity controls. Implement outlines, hysteresis and histogram stretching. [87–92, 94]
- [x] Support indexed and RGB output, sampled cell backgrounds, plain text, greyscale and adjustable transparency. [97, 99, 101–102, 106]
- [x] Add 16-colour ANSI, fixed foregrounds, green, amber and sepia palettes, median sampling and RGB or DIN99d quantisation. [98, 100, 103–105]
- [x] Size by width, height or both. Support stretching and cell aspect ratios. [107–111]
- [x] Add centring, grids, linked labels, margins and frames. [112–116]
- [x] Reuse the banner file writer to save converted images directly as plain text or ANSI. [125–126]

**Exit check.** Compare both saved formats with the corresponding output streams. Verify a watched file refreshes after replacement. Test a valid and a truncated sample per codec on a supported build and a clear error when that codec is unavailable. Keep a format open until a supported build passes. Compare library and CLI output for a gradient, a transparent logo and a rotated photograph. Inspect edges and proportions at 40, 80 and 160 columns. Measure conversion time and peak memory at equal output dimensions.

## 5. Support terminal graphics and file exports

- [x] Send [Kitty, iTerm2 and Sixel graphics](docs/images.md#terminal-graphics) directly or through tmux and screen. Control escape compression. Fall back to characters when automatic selection cannot confirm a suitable output terminal. [130–133, 135]
- [x] [Query the terminal](docs/images.md#interactive-probe) for Kitty, iTerm2 and Sixel support on request. Bound both the time and the input size. [134]
- [x] Set [image viewport dimensions and canvas position](docs/images.md#image-viewport) independently of the sampling size. [141]
- [x] Control [cursor movement, polite mode and clearing](docs/images.md#screen-controls) for character output. [138–140]
- [x] Set [conversion effort and preprocessing](docs/images.md#preview-quality). [137, 142]
- [x] Set the [row worker limit for image conversion](docs/images.md#image-threads). [136]
- [x] Ship completion scripts for image options using milestone 1’s generator. [143]
- [x] List export formats. Add HTML, IRC colours, banner SVG and TGA, PostScript, troff and BBCode. Reuse SVG output for images. Add PNG and configurable raster fonts and backgrounds. [39–42, 127–129]

**Exit check.** Test supported terminals directly and through tmux and screen. Capture fallback output without a TTY. Open exported files in independent readers and check dimensions, colours, transparency and escaping. Compare output byte counts before and after compression.

## 6. Build deterministic animation and playback

- [x] Use a controllable clock and a library frame iterator. Add waypoints, curves, easing, scenes, symbol and colour changes, callbacks, fade backgrounds and configurable gradients. [160–161, 179–183]
- [x] [Animate arbitrary text](docs/animation.md). Set frame rate, seed, continuous or bounded playback, snapshots, inline or alternate screen, final hold and trailing newline behaviour. Default unattended playback to a finite run. [162–168, 172–173, 187]
- [x] [Play GIF, APNG and WebP](docs/images.md#playback-and-snapshots). Composite partial frames, honour disposal and loop metadata, select still frames, override speed and run slideshows. [117–118, 121–124]
- [ ] Play animated AVIF and JPEG XL. [119–120]
- [x] [Record, replay and shuffle terminal frames](docs/recordings.md). [184–185]
- [x] [Export animated GIF and WebP](docs/animation-encoding.md) with consistent timing. [186]

**Exit check.** Compare selected frames byte for byte at a fixed seed and clock. Check loop boundaries, disposal and timing in an independent decoder. Interrupt playback and verify cursor, colours and screen restoration. Track time to first frame and memory over a long loop.

## 7. Deliver the effect catalogue and simulations

- [x] Implement the first two named effects, wipe and slide, with deterministic previews. [221, 232]
- [x] Add deterministic previews for expand, middleout, scattered, rain, pour and randomsequence. [206, 211, 214, 216–217, 219]
- [x] Add deterministic previews for colorshift, highlight, sweep and waves. [202, 208, 226, 231]
- [x] Add deterministic previews for beams, laseretch, spotlights and synthgrid. [196, 209, 223, 227]
- [x] Add deterministic previews for binarypath, decrypt, errorcorrect and matrix. [197, 204–205, 210]
- [x] Add deterministic previews for print, unstable and vhstape. [215, 229–230]
- [x] Add deterministic previews for blackhole, bouncyballs, bubbles and crumble. [198–200, 203]
- [x] Add deterministic previews for orbittingvolley, rings and swarm. [212, 218, 225]
- [x] Add deterministic previews for overflow, slice and spray. [213, 220, 224]
- [x] Complete the catalogue of [named effects](COMPARISON.md#effect-names) with deterministic previews for burn, fireworks, smoke and thunderstorm. [201, 207, 222, 228]
- [x] [List effects and select one by seed](docs/animation.md#choosing-an-effect) with inclusion and exclusion lists. [169]
- [x] [Repeat an ordered sequence of effects](docs/animation.md#sequences-and-loops) on one canvas. [170–171]
- [x] [Browse effects, edit a line and step through frames](docs/animation.md#interactive-picker) on request. Keep text and frame selection available without entering the picker. [174–175]
- [x] Load a [local effect plugin](docs/animation.md#local-effect-plugins) on request. [177]
- [x] Configure each of the [37 built-in effects](docs/animation.md#built-in-effect-settings) and local plugins through generated CLI flags. Discover names, defaults and bounds with `--help`. [178]
- [x] [Simulate a pulsing BLOOD banner and fire](docs/simulations.md). Stretch drips into falling droplets and send splash ripples across a filling pool. Add heat diffusion, cooling, glow, drifting sparks, keyboard controls and live resizing. [188–195]

**Exit check.** Compare the registered names with the full baseline list. Run each effect headlessly with a frame limit and inspect first, middle and final frames. Check filtered selection, repeat counts and canvas reuse. Test resize, cancellation and invalid plugin configuration.

## 8. Render Mermaid diagrams locally

- [x] Detect flowchart, sequence and entity relationship headers. [235]
- [x] Render plain, quoted, literal and folded [frontmatter titles](docs/diagrams.md#diagram-titles) across all local diagram families. [236]
- [x] Render [local graphs and flowcharts](docs/diagrams.md#flowcharts) with [multiline node labels](docs/diagrams.md#multiline-node-labels), [shape and label attributes](docs/diagrams.md#shape-and-label-attributes), [compound outlines](docs/diagrams.md#compound-node-shapes) and [links to named subgraphs](docs/diagrams.md#links-to-named-subgraphs). [237]
- [x] Support layout direction, spacing, padding, width warnings, coordinates, routed labels, edge styles, grouped endpoints, class colours and subgraphs. [238–247]
- [x] Render [local sequence diagrams](docs/diagrams.md#sequence-diagrams) with inline or multiline input, directives that bind to the next message and frames around the lanes they use. [248]
- [x] Preserve lane order for late groups and decode entity codes in [sequence labels](docs/diagrams.md#sequence-diagrams). [248]
- [x] Add actors, aliases, boxes, creation and destruction, nested activation highlighting, message variants, numbering, notes and nested control fragments. [249–259]
- [x] Add [entity relationships](docs/diagrams.md#entity-relationship-diagrams) with all cardinality forms, relationship types, routed labels, attributes, keys, comments, aliases and self-links. [260–265]

**Exit check.** Render one small and one crowded example per diagram family in ASCII and Unicode. Check label collisions, edge endpoints, lifeline state and width warnings. Return useful locations for syntax errors.

## 9. Bring rendering to the browser

- [ ] Compile the shared renderer to WebAssembly. Load browser fonts, accept pasted or dropped images, copy text and preview a camera stream with explicit permission. Record an animated ASCII GIF locally. [12, 144–148]
- [ ] Host the diagram interface and expose an opt-in HTTP renderer. Bound requests, cache size and lifetime. Include input and rendering options in cache keys. Keep local files and network fetching unavailable to untrusted diagrams. [233–234]

**Exit check.** Compare browser and native results for identical inputs. Verify camera denial and shutdown, clipboard failure and local processing without uploads. Exercise HTTP cache hits, option changes, eviction and failed renders.

## Completion criteria

| Shared capability | Milestone | Evidence |
| --- | --- | --- |
| Standard input | 1 | A pipe works without a controlling terminal |
| Automatic width | 1 | Output follows terminal columns unless explicitly overridden |
| RGB | 2 | Known foreground and background colours survive rendering |
| Animation | 6 | A finite sequence ends cleanly and restores the terminal |
| HTML export | 5 | An independent browser renders escaped text and colours |
| Animated GIF export | 6 | A decoder confirms frame order, delays and looping |

For every milestone, run the [project checks](AGENTS.md#verifying-changes), publish a reproducible example and update the comparison with verified support and limits. A partial mark stays open. Track new comparison rows here as the comparison grows.

Before claiming parity, recheck each row against the pinned references. Before claiming a speed or memory improvement, compare equivalent release builds on the same machine with the same inputs, dimensions, colour mode and output destination. Report median time, run count, peak memory and visual differences. Keep performance claims specific to the measured workload.
