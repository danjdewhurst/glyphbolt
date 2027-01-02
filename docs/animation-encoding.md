# Saving an animation

Use `--format gif` or `--format webp` to save a finite run. Glyphbolt
paints the same grid as a [PNG snapshot](exports.md). For images this
includes the chosen symbols, colours and labels. The result shows the
terminal artwork.

## Command line

[Build Glyphbolt](../README.md#get-started) first. Run these examples
from the repository root.

```sh
set -eu
tmp=$(mktemp -d)
./gbolt animate GLYPHBOLT --effect rain,pour --width 18 --height 4 --seed 7 --frames 12 --fps 24 --gradient '#ff4433,#ffca55' --format gif --plays 0 --output "$tmp/title.gif"
./gbolt draw --play --input examples/radio.draw --format gif --plays 3 --output "$tmp/radio.gif"
./gbolt simulate fire --width 43 --height 12 --seed 7 --frames 16 --format webp --output "$tmp/fire.webp"
./gbolt image examples/flight.png --play --width 56 --frames 8 --format webp --output "$tmp/flight.webp"
./gbolt image examples/ridge.png examples/beacon.svg --slideshow-ms 150 --width 40 --height 7 --frame --labels --centre-x --centre-y --format gif --output "$tmp/slides.gif"
```

- **Choose the frames.** Start with a finite [text effect](animation.md),
  [simulation](simulations.md), [timed drawing](drawing.md#timed-drawing),
  [animated image or slideshow](images.md#playback-and-snapshots). The
  usual source timing and frame limits apply. For drawings, use `--play`
  for explicit refreshes or `--step-ms N` to show each operation. Omit
  `--snapshot`, `--continuous`, terminal controls, `--interactive`,
  `--links` and `--no-newline`.
- **Repeat the result.** `--plays N` stores the total play count in the
  file. It defaults to one. Zero tells the viewer to loop forever.
  Where supported, `--loops N` renders extra passes into the file.
  The first example writes 24 frames covering one second. The radio
  writes four frames covering 760 ms and requests three plays. Use
  `image --play --loops 1` to write just one source pass regardless of
  the input file's play count.
- **Set the speed.** Allow at least 10 ms per frame for GIF (up to 100 fps)
  or 1 ms for WebP. If an input plays too fast, set `image --play --fps 25`.
  See [timing and colour](#timing-and-colour) for rounding and transparency.
- **Set the appearance.** Each cell uses 8 × 16 pixels. The default is
  RGB on opaque black. Use `--no-colour` for plain ink. The
  [raster settings](exports.md#raster-fonts-and-backgrounds) apply to
  all frames. For example, try `--raster-bg transparent` with WebP.
  An optional `--raster-font FILE` shares the budget of 512 character
  and width pairs and fewer than 131,072 outline segments across the file.
- **Bound the work.** Use up to 32,768 cells (4,194,304 pixels) per frame,
  16,384 pixels per side, 2,046 frames and 536,870,912 pixels in total.
  The encoded file must fit in 16 MiB. Reduce the frame count or dimensions
  on `export_limit`. Timed drawings have a [replay budget](drawing.md#timed-drawing)
  of 8,388,608 work units and 64 MiB of source input across passes.
  Prefer `--plays N` for repetition without redrawing.
- **Save safely.** Use a fresh `--output FILE` or redirect stdout. Binary
  output to a terminal is refused. The CLI encodes all frames before
  writing. If a later frame fails, no partial file reaches stdout or
  replaces the destination. [File protections](exports.md) and
  [structured diagnostics](cli.md#cli-behaviour) also apply here.

## Blood library

Use `glyphbolt.AnimationEncoder` for GIF or lossless animated WebP. It needs
no terminal, clock or file access. Supply one complete straight RGBA8
`PixelView` at a time, with four bytes per pixel and no row padding.

To paint a grid, call `glyphbolt.Rasterizer.new(options)` with the same
`ExportOptions` as a still export. Reuse the painter for the whole pass.
Each `painter.render(grid)?` returns an owned `PixelImage`. Pass
`pixels.pixels()` and the delay in nanoseconds to the writer.

- `sheet.slide_grid(index)?` returns an owned slide on the common canvas.
  Frames keep their margins and labels. Links are omitted.
- `glyphbolt.DrawingFrames.new(input, options, inspect)?` borrows the
  script and validates it once. Use `frame_count()` and `next()?` to get
  owned `AnimationFrame` values. Inspections run only during validation.
  Each new pass replays the script. The replay budget is 8,388,608 drawing
  work units and 64 MiB of script input across all passes. Discard the
  reader after an error.

### Encode a pass

This example passes borrowed frames from the [animation reader](image-animation.md)
to the encoder. It preserves the number of plays. The source delays must
fit the target format.

```blood
fn transcode(data: [u8], format: glyphbolt.AnimationFormat) -> Vec<u8>
    fails { glyphbolt.ImageError, glyphbolt.AnimationEncodeError } {
    let reader = glyphbolt.open_animation(data)?
    let writer = glyphbolt.AnimationEncoder.new(format, reader.info().plays())?
    while reader.next()? is .Some(frame) {
        writer.add(frame.pixels, frame.delay_ns)?
    }
    writer.finish()?
}
```

`AnimationEncoder.new(format, plays, max_bytes)` defaults to one play
and 16 MiB. Zero plays means repeat forever. The first successful `add`
sets the pixel dimensions. You can reuse the input buffer as soon as
`add` returns. Each call writes a separate frame, even for identical
pixels. `finish()` consumes the writer and returns the complete file bytes.

## Timing and colour

| Format | Tick | Frame delay | Maximum plays |
| --- | --- | --- | --- |
| `.Gif` | 10 ms | 10–655,350 ms | 65,536 |
| `.Webp` | 1 ms | 1–16,777,215 ms | 65,535 |

Pass delays in **nanoseconds**. For [text animation](animation.md#blood-library),
multiply each frame's `duration_us` by 1,000. The encoder rounds each
cumulative deadline to the nearest tick, rounding ties up. Two 15 ms
frames in GIF give 20 ms then 10 ms. Delays below one tick fail.
Some players extend very short frames. A WebP pass can last up to
2,147,483,647 ms to keep libwebp's signed timestamps in range.

- GIF treats alpha below 128 as transparent. All other pixels are opaque.
  Each frame can keep 255 visible colours exactly. Larger palettes use
  weighted averages of similar colours. The transparent slot lets a new
  frame clear previous artwork, even after an opaque first frame.
- WebP writes one lossless VP8L image per frame. It preserves all four
  channels, including RGB under zero alpha. The frame replaces the canvas.

## Limits and recovery

For raw pixel input, use up to 16,384 pixels per side, 16,777,216 pixels per frame,
536,870,912 pixels per pass and `glyphbolt.MAX_ENCODED_FRAMES` (2,046)
frames. Choose a byte limit from 1 through 16,777,216. It covers the
complete file. Allow additional temporary memory for one frame copy,
codec buffers and a compressed frame. The writer retains only encoded
bytes between calls.

Handle `AnimationEncodeError` or use `error.message()` for a diagnostic.
A failed `add` leaves the accepted frames and timing unchanged. Retry a
corrected frame or discard the writer. Call `finish()` after a failure
only if you want the successful prefix.

- `.UnsupportedFormat`, `.InvalidPlays` and `.InvalidDelay` reject unsupported settings.
- `.InvalidFrame` and `.SizeMismatch` reject malformed or mismatched canvases.
- `.PixelLimit`, `.FrameLimit`, `.ByteLimit` and `.DurationLimit` report the exceeded budget.
- `.Codec` reports a still encoder failure. `.Empty` means no frame was accepted.

## Measure encoding

Run `blood bench -k bench_animation_encode --samples 31` from the workspace
root. Each [workload](../lib/animation_encode_bench.blood) encodes 24
frames at 320×180. It alternates two positions of a flat pattern or
a translucent gradient. Input generation, file I/O and decoding are
outside the timer.
