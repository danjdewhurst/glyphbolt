---
name: glyphbolt
description: Use Glyphbolt to turn text, logos and images into ASCII banners, Braille line art or colour block artwork for READMEs and terminals. Also use it to render Mermaid flowcharts, sequence diagrams and entity relationships, animate text, play GIF, APNG and WebP, draw text badges and refine terminal art for a specific width.
---

# Glyphbolt

Run `glyphbolt --help` and check the relevant command's `--help` for the installed options. The shorthand is `gbolt`. In a trusted source checkout, use the local build (`./glyphbolt`). If neither is available, see the [build instructions](https://github.com/danjdewhurst/glyphbolt#get-started). The skill contains no executable.

## Choose a starting point

Use the requested width in terminal columns. If the destination is unknown, start at 80 columns with plain output. Substitute the user's text or local image for the examples below. Quote text and paths for the shell. Keep the `--` before a banner title so a leading dash stays literal. For arbitrary text, omit the title argument and pipe the text to stdin.

**README heading.** Keep the title on one line of banner text. With wrapping disabled, overflow produces an error you can act on. If the text won't fit, try a narrower font or use plain text. The built-in font puts non-ASCII graphemes in outlined keycaps. Use `--ascii` only when a `?` for each such grapheme is acceptable. Check the spelling before accepting the result.

```sh
glyphbolt banner --width 80 --wrap none --no-colour -- 'Glyphbolt'
```

**Portable image.** For a plain text file or Markdown code block, start with an ASCII brightness ramp. Supply just the width to preserve proportions. Add a height limit to fit a box.

```sh
glyphbolt image ridge.png --width 80 --ascii --no-colour
```

**Fine line art.** When Unicode is acceptable, try Braille for thin strokes. The two outline thresholds retain faint edges connected to stronger ones. For a solid logo, compare against the same render without the outline.

```sh
glyphbolt image ridge.png --width 40 --symbols braille --outline 12:32 --no-colour
```

**Colour terminal.** Half blocks show two colours per cell. Use RGB for a truecolour terminal or `--colour 256` for an indexed terminal. Both emit ANSI escapes even when redirected.

```sh
glyphbolt image ridge.png --width 80 --symbols half --colour rgb
```

**Remote image.** For a trusted HTTP or HTTPS image, use `glyphbolt image --url "$url" --width 80 --no-colour`. This needs `/usr/bin/curl` 7.63.0 or later and follows up to three redirects. Omit credentials and secret query parameters. Paths and lists stay local.

**Contact sheet.** Place up to 64 local files in reading order. The width includes borders, gaps and labels. Use `--files-from - --null` for a piped list of NUL-separated paths.

```sh
glyphbolt image ridge.png beacon.svg --grid 2 --width 79 --frame --labels --centre-x --ascii --no-colour
```

**Terminal graphics.** For a single still, `glyphbolt image FILE --graphics auto` tries Kitty or iTerm2 and keeps a character fallback. Reserve `--graphics probe` for interactive use on a direct terminal. It briefly reads replies from stdin. Choose `--graphics kitty`, `iterm2` or `sixel` only for a known target. An explicit protocol emits terminal controls even in a pipe. For unattended checks pipe to `wc -c` or use a decoder. Omit `--format`, `--output` and character settings.

**Animated images.** Start with a zero-based `--snapshot` of one GIF, APNG or animated WebP. For a bounded stream, replace it with `--play --frames 12`. The CLI uses stored timing on a terminal and in animated exports. Use `--slideshow-ms 900` for a list of stills.

```sh
glyphbolt image flight.png --snapshot 7 --width 32 --ascii --no-colour
```

**Mermaid diagrams.** Pipe the source or pass a local file. Check stderr even on success. If a `diagram_width` warning reports more columns than the target, try `--padding 0` and inspect the labels and arrows again. Flowcharts also accept `--direction`.

```sh
glyphbolt diagram --input publish.mmd --width 80 --ascii --no-colour
```

For a sequence diagram, check that each message reaches the intended lifeline.

```sh
glyphbolt diagram --input build.mmd --width 80 --ascii --no-colour
```

For entity relationships, read the markers beside their tables. Check that the keys and comments are visible. Follow each line straight through a crossing.

```sh
glyphbolt diagram --input catalogue.mmd --width 80 --ascii --no-colour
```

**Text animation.** Run `glyphbolt animate --list-effects` for one name per line. Choose a name with `--effect` or use `--effect random --include rain,pour` for a seeded choice. For a sequence, use `--effect slide,rain` and set the pass count with `--loops`. Choose `--frames` per effect and check one frame with a fixed seed. Frame numbers start at zero and span every pass. Omit `--snapshot` to play on a terminal or pipe all frames without delays.

```sh
glyphbolt animate Glyphbolt --width 9 --effect wipe --seed 7 --frames 9 --snapshot 4 --no-colour
```

For one built-in effect, run `glyphbolt animate --effect waves --help` with the chosen name to find its flag, range and default. For example, `--effect waves --fx-cycles 4` sets four wave cycles. Omit generated flags with the picker, random selection and lists.

**Simulations.** Use `glyphbolt simulate fire --intensity 70` or `glyphbolt simulate drip` for the BLOOD banner. Set `--width 80 --height 24 --seed 7 --snapshot 15` for a repeatable preview. Use a finite `--frames` count for playback. Omit `--interactive` and `--continuous` in unattended runs.

For a badge with exact text and borders, use `glyphbolt draw --help` and pass a script with `--input FILE`. Coordinates increase right and down from (0,0) and can be negative. Omit `--repl` for unattended work.

Use `draw --play` for scripted `refresh` instructions or `draw --step-ms 150` for one frame per drawing operation. Use `--loops` for finite repetitions, `--frames` to cap the total and `--snapshot` to check one zero-based frame without waiting.

## Refine and deliver

Inspect the result in a monospaced view at the destination width. Compare a second render at the same size if detail is lost. Change one setting at a time.

- Plain output uses more ink for brighter pixels. Try `--invert` for a light page or dark lettering on a white or transparent background. Check holes in letters and the outer silhouette. For partially transparent edges, match the destination background with `--matte '#ffffff'` on white or `--matte '#000000'` on black.
- If tones merge, try `--auto-contrast`. For banding in an ASCII gradient, try `--dither diffusion`. Remove dithering if it breaks up small lettering.
- If a logo is only recognisable at a larger width, keep the requested limit and report which details were lost. Preserve important words as readable text alongside the art when appropriate.

For a still file, choose a name from `glyphbolt --export-formats` and pass `--format NAME`. Use `--snapshot N` for an animation frame. Check the saved dimensions and colours in an independent reader. Use `--raster-bg transparent` for a transparent PNG or TGA. A file extension alone does not select a format.

To save a finite animation, omit `--snapshot` and terminal controls. For example, `glyphbolt animate Bolt --width 8 --frames 12 --format gif --output bolt.gif`. Use `--format webp` for lossless RGBA. Keep each frame at least 10 ms for GIF or 1 ms for WebP. Use `--plays N` to set the file play count (default 1, zero for infinite). Check the frame count, delays and play count in an independent reader.

To keep the terminal cells and timing, use `glyphbolt animate Bolt --width 8 --frames 12 --record bolt.gbr`. Verify a frame with `glyphbolt replay bolt.gbr --snapshot 6 --colour rgb`. For a reproducible playlist use `glyphbolt replay --shuffle DIR --seed 7 --frames 12`. Use a directory containing only the intended `.gbr` recordings.

Check the exit status and keep stderr separate. For automation, add `--json-errors` and read the `code` field on failure. Use `--output FILE` for a new file. This sends the art to the file instead of stdout. Only use `--overwrite` when replacement is authorised.

Verify the final artifact. For strict ASCII, allow only printable ASCII and newlines. For Unicode, count display columns. For ANSI, measure visible cells after excluding styling. In Markdown, preserve leading spaces inside a fenced text block and keep ANSI escapes out. When editing an existing document, change only the requested section.
