# Glyphbolt roadmap

Build a useful command first. The first release candidate should let a person or an AI agent pipe text into Glyphbolt, generate an 80-column ASCII banner and save it in a README without a terminal or manual cleanup.

The long-term target is the union of the capabilities in the [feature comparison](README.md#feature-comparison). Checked steps are complete. Check off a step only when the corresponding behaviour passes its acceptance checks. The README records what actually ships.

## Implementation order

Start with milestones 1 and 2. Then the drawing, image and diagram work can proceed independently. Build the animation engine before adding timed drawing, animated image playback or effects. Add browser and network interfaces after the local renderers work.

The numbers in brackets refer to the **265 detail rows** of the [baseline comparison](https://github.com/danjdewhurst/glyphbolt/blob/fdf490be9b0ceca5fc48c97696f208f9d75b97d6/README.md#fonts), counted from “Render arbitrary text as large banners” through “Render entity aliases and self-relationships”. Each row has one owner below. The six overview capabilities are tracked separately at the end.

## 1. Establish the Blood library and CLI

- [x] Pin the Blood toolchain. Create the library and the `glyphbolt` command. Add build, type, lint and test checks for a clean checkout.
- [x] Add the `gbolt` shorthand and verify identical behaviour under both names.
- [x] Define a character grid with display widths, styles and explicit bounds. Read files and stdin, expand tabs, wrap text and position text and canvas independently. Support automatic terminal sizing, explicit dimensions and ignoring terminal size. [149–155]
- [x] Separate terminal detection from rendering. Support plain ASCII, no colour, forced 256 colours and safe parsing of input colours. Keep other terminal controls out of user content. [156–159]
- [x] Document current options, defaults, short examples and exit codes in built-in help. Offer structured errors on stderr.
- [x] Send artwork to stdout. Offer non-interactive rendering options and generated shell completions. [176]

**Exit check.** Run both command names with a terminal, a pipe and closed stdin. Compare output bytes for fixed inputs. Verify invalid input exits promptly, a closed pipe stops work and redirected output contains no unsolicited controls.

## 2. Ship the first banner workflow

- [x] Bundle a redistributable font. Render plain ASCII banners with a column limit and word or character wrapping. Save output directly without overwriting an existing file unless explicitly requested. [1, 21–22]

**First release candidate.** The [README example](README.md#designed-for-ai-agents) and [release CLI tests](tests/test_render.py) exercise this workflow. Pipe text into both commands without a terminal. Verify that each saved banner matches stdout, fits within 80 columns and contains no escape codes. Check that a second run protects the original file. The remaining font work can ship later.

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
- [ ] After milestone 6, add timed refresh and delayed stepping. [51–52]

**Exit check.** Compare a scripted drawing with its REPL equivalent. Check diagonal lines, reflected corners, overlapping copies and flood fills at the boundary. Replay timed operations with a controlled clock.

## 4. Convert still images

- [ ] Publish an image-to-ASCII library API. Start with local PNG and JPEG, then add batch input, newline and NUL lists, explicit HTTP(S) input, EXIF orientation and file watching. Limit download size, redirects and decoded dimensions. [54–59, 70–71]
- [ ] Add still decoding for GIF, WebP, TIFF, BMP, QOI, PPM, 16-bit PGM, SVG, AVIF, HEIF, JPEG XL, XWD, both TGA variants, OpenEXR, Radiance HDR, Farbfeld, DDS and ICO. Report which codecs are available on each build. [60–69, 72–75]
- [ ] Start with brightness ramps. Add glyph shape matching, custom sets, presets, symbol classes, fill symbols, runtime fonts, repeated text, Braille thresholds and block, sextant and octant shapes. [76–86]
- [ ] Add ordered, error diffusion and noise dithering with grain and intensity controls. Implement outlines, hysteresis, brightness and contrast, histogram stretching, inversion and flips. [87–96]
- [ ] Add plain, greyscale, ANSI, indexed and RGB output. Configure foregrounds, backgrounds, tinted palettes, cell sampling, quantisation and transparency. [97–106]
- [ ] Size by width, height or both. Support stretching, cell aspect ratios, centring, grids, linked labels, margins and frames. [107–116]
- [ ] Reuse the banner file writer to save converted images directly as plain text or ANSI. [125–126]

**Exit check.** Compare both saved formats with the corresponding output streams. Verify a watched file refreshes after replacement. Test a valid and a truncated sample per codec on a supported build and a clear error when that codec is unavailable. Keep a format open until a supported build passes. Compare library and CLI output for a gradient, a transparent logo and a rotated photograph. Inspect edges and proportions at 40, 80 and 160 columns. Measure conversion time and peak memory at equal output dimensions.

## 5. Support terminal graphics and file exports

- [ ] Add Kitty, iTerm2 and Sixel output, multiplexer passthrough, bounded capability probes and escape compression. Fall back to character output when graphics are unavailable. [130–135]
- [ ] Control CPU threads, effort, cursor movement, polite mode, clearing, viewport size and preprocessing. Ship completion scripts for image options using milestone 1’s generator. [136–143]
- [ ] List export formats. Add HTML, IRC colours, banner SVG and TGA, PostScript, troff and BBCode. Reuse SVG output for images. Add PNG and configurable raster fonts and backgrounds. [39–42, 127–129]

**Exit check.** Test supported terminals directly and through tmux and screen. Capture fallback output without a TTY. Open exported files in independent readers and check dimensions, colours, transparency and escaping. Compare output byte counts before and after compression.

## 6. Build deterministic animation and playback

- [ ] Use a controllable clock and a library frame iterator. Add waypoints, curves, easing, scenes, symbol and colour changes, callbacks, fade backgrounds and configurable gradients. [160–161, 179–183]
- [ ] Animate arbitrary text. Set frame rate, seed, continuous or bounded playback, snapshots, inline or alternate screen, final hold and trailing newline behaviour. Default unattended playback to a finite run. [162–168, 172–173, 187]
- [ ] Play GIF, APNG, AVIF, JPEG XL and WebP. Composite partial frames, honour disposal and loop metadata, select still frames, override speed and run slideshows. [117–124]
- [ ] Record, replay and shuffle frame recordings. Export animated GIF and WebP with consistent timing. [184–186]

**Exit check.** Compare selected frames byte for byte at a fixed seed and clock. Check loop boundaries, disposal and timing in an independent decoder. Interrupt playback and verify cursor, colours and screen restoration. Track time to first frame and memory over a long loop.

## 7. Deliver the effect catalogue and simulations

- [ ] Register wipe and slide first. Add random selection with inclusion and exclusion lists, repeat counts and canvas reuse. Add the interactive picker, text editing, frame stepping, opt-in plugins and generated effect flags. Let agents select and configure effects without entering the editor. [169–171, 174–175, 177–178]
- [ ] Build the pulsing BLOOD banner, stretching drips, droplets, splash ripples and filling pool. Simulate fire with diffusion, cooling, glow, drifting sparks, keyboard controls and live resizing. [188–195]
- [ ] Implement the [37 named effects](README.md#effect-names) in small batches. Include the initial wipe and slide effects in this count. Give each effect a deterministic preview. [196–232]

**Exit check.** Compare the registered names with the full baseline list. Run each effect headlessly with a frame limit and inspect first, middle and final frames. Check filtered selection, repeat counts and canvas reuse. Test resize, cancellation and invalid plugin configuration.

## 8. Render Mermaid diagrams locally

- [ ] Detect diagram types and print frontmatter titles. Build flowcharts with layout direction, spacing, padding, width limits, warnings, coordinates, routed labels, edge styles, grouped endpoints, class colours and subgraphs. [235–247]
- [ ] Add sequence diagrams with actors, aliases, boxes, creation and destruction, nested activation highlighting, message variants, numbering, notes and nested control fragments. [248–259]
- [ ] Add entity relationships with all cardinality forms, relationship types, routed labels, attributes, keys, comments, aliases and self-links. [260–265]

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

For every milestone, run the [project checks](AGENTS.md#verifying-changes), publish a reproducible example and update the comparison with verified support and limits. A partial mark stays open. Track new README rows here as the comparison grows.

Before claiming parity, recheck each row against the pinned references. Before claiming a speed or memory improvement, compare equivalent release builds on the same machine with the same inputs, dimensions, colour mode and output destination. Report median time, run count, peak memory and visual differences. Keep performance claims specific to the measured workload.
