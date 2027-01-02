# Terminal frame recordings

A Glyphbolt recording stores the glyphs, colours, positions and duration of
every frame on a fixed terminal grid. Replay needs only the recording.
The source images, fonts, plugins, seed and effect implementations can change.
Try the [18-frame example](../examples/bolt.gbr) after
[building Glyphbolt](../README.md#get-started). The [MIT-licensed](../LICENSE)
example captures two original text effects. Its [build command](../benchmarks/README.md#terminal-recording-v1) also checks the result.

```sh
./gbolt replay examples/bolt.gbr
./gbolt replay examples/bolt.gbr --snapshot 13 --colour rgb
```

## Save a run

Use `--record FILE` with [animate](animation.md), [image playback or a
slideshow](images.md#playback-and-snapshots), a [timed drawing](drawing.md#timed-drawing)
or a [simulation](simulations.md). This renders a finite run
without displaying it or waiting between frames. The file uses the GBR1
format regardless of extension. Give it a lowercase `.gbr` suffix to include
it in a shuffle.

```sh
tmp=$(mktemp -d)
./gbolt animate Glyphbolt --width 32 --height 7 --text-anchor s \
    --effect waves,beams --seed 7 --frames 18 --fps 24 --record "$tmp/title.gbr"
./gbolt image examples/flight.png --play --width 32 --frames 8 --record "$tmp/flight.gbr"
./gbolt image examples/ridge.png examples/beacon.svg --width 32 \
    --slideshow-ms 900 --frame --centre-x --record "$tmp/slides.gbr"
./gbolt replay "$tmp/title.gbr" --snapshot 22 --format png --output "$tmp/frame.png"
./gbolt replay --shuffle "$tmp" --seed 7 --frames 46
```

Set the dimensions you want to play back. Recording ignores terminal size
and defaults to the same layout as a pipe, with an 80-column fallback.
Automatic colour records RGB. Use `--colour 16`, `256` or `none` to reduce the
palette before saving. This affects automatic image symbol selection.
Recording saves the terminal rendering, including any visible slide labels.
As with live text playback, the input layout can trim trailing spaces.
A fresh graphic export of the source may retain extra painted spaces.

The CLI publishes the file only after every requested frame succeeds.
It uses the [same file protections](cli.md) as `--output`. Use `--overwrite`
only to replace a different regular file. Omit `--output`, `--snapshot`,
`--format`, `--picker`, `--no-newline`, `--continuous`, `--alternate-screen`
and `--hold-ms` when recording. Omit interactive controls, watch mode,
screen positioning and image links. To save a script use `draw --play` or
`draw --step-ms N`. These commands save two examples.

```sh
./gbolt draw --play --input examples/radio.draw --record radio.gbr
./gbolt simulate fire --seed 7 --frames 60 --record fire.gbr
```

## Replay and shuffle

- `replay FILE` plays once. On an ANSI terminal the recorded dimensions must
  fit. Use `--fps 1..1000` to override the saved delays. Use
  `--alternate-screen` to restore the previous screen or `--hold-ms 0..60000`
  to extend the final frame. Resizing too small stops playback.
- `replay --shuffle DIR` reads one level. Every entry ending in `.gbr`
  must be a regular file. The CLI sorts names by UTF-8 bytes, then applies
  a seeded Fisher–Yates shuffle to whole files. Frames within each file stay
  in order. The default seed is zero. Use `--seed N` with an unsigned 64-bit
  integer to repeat an order for the same filenames.
- `--frames N` limits playback to the first 1–65,536 frames across files.
  `--snapshot N` selects one frame in that same order, starting at zero.
  Use it without timing options or `--frames`. Add `--output FILE` or a
  [still export format](exports.md) to save it.
- Pipes and `TERM=dumb` get consecutive rows without pacing, cursor movement
  or file separators. Each frame ends with a newline. `--no-newline`
  removes only the last one. Replay defaults to plain text when redirected.
  Force `--colour rgb` to keep saved colours in a pipe. Colour reduction on
  replay preserves the recorded glyphs. It cannot recover discarded colours
  or replace half blocks with a different symbol set.

## Limits and errors

Use a local file or directory path of 1–4,096 bytes, with trusted parent
directories. Final symlinks, special files and stdin are refused. Directory
scans allow at most 256 entries, including unrelated files, and 1–64 matching
recordings. Matching names must be valid UTF-8 of at most 255 bytes without
terminal controls or path separators. No filename is printed on error.

One recording or a complete shuffle is limited to 16 MiB, 65,536 frames and
134,217,728 display cells summed over all frames. Each frame allows 4,096
columns, 16,384 rows, 1,048,576 cells and 65,536 styled runs. Original
animation, image decoding and [export limits](exports.md) still apply.

The CLI validates every selected recording before output, even when
requesting a shorter run or a single snapshot. With [`--json-errors`](cli.md),
malformed data gives `invalid_recording`. Excess recording or directory work
gives `recording_limit`. Unsuitable file types, unsafe member names and empty
selections give `invalid_input`. These errors exit with 2. A missing or
unreadable path gives `input_error` and exit 1. A closed pipe ends quietly.

## GBR1 format

All numbers are unsigned 32-bit little-endian integers. Fields follow each
other without padding. Positions start at zero. Every frame stands alone.

| Record | Fields in order |
| --- | --- |
| File | Four ASCII bytes `GBR1`, columns, rows, frame count, then that many frames |
| Frame | Duration in microseconds (1,000–60,000,000), stored row count, then those rows |
| Row | Row index, first column, positive run count, then those runs |
| Run | Foreground, background, positive byte length, then exactly that many UTF-8 bytes |

Dimensions and frame count are positive. Stored rows are strictly increasing.
Missing rows and unstored columns are blank. Runs are adjacent and must fit
within the row. A blank frame has zero stored rows. The file ends immediately
after the last frame.

Colour words are `0xffffffff` for the terminal default, `0x01000000` through
`0x010000ff` for palette indices 0–255 or `0x00RRGGBB` for RGB. Text contains
whole graphemes of one or two display columns and at most 256 bytes each.
A visible grapheme may be followed by one zero-width space (U+200B) in the
same run. This keeps adjacent glyphs such as regional indicators separate,
including when their colours differ. The separator occupies no columns.
The reader rejects malformed UTF-8, C0 and C1 controls, DEL, bidi controls
and Unicode line and paragraph separators. Only the renderer generates
terminal control sequences. No commands, hyperlinks or file references
are interpreted.

## Blood library

Use [Recorder and Recording](../lib/recording.blood) without host access.
This round trip includes a direct seek into a sequence.

```blood
let grid = glyphbolt.layout("Glyphbolt", width: 9, height: 3, text_anchor: .S)?
let movie = grid.animate_sequence([.Waves, .Beams], 7, 1, frames: 9, fps: 12)?
let recorder = glyphbolt.Recorder.new()
for i in 0..movie.frame_count() {
    let frame = movie.frame(i)?
    recorder.add(frame.grid, frame.duration_us)?
}
let bytes = recorder.finish()?
let clip = glyphbolt.Recording.open(move bytes)?
assert clip.frame_count() == 18 && clip.duration_us() == 1_500_000
assert clip.frame(13)?.grid.to_text(.Truecolour) == movie.frame(13)?.grid.to_text(.Truecolour)
```

`add` accepts optional colour mode and quantisation arguments. Use the same
display extent throughout. A failed append leaves previous frames intact.
`open` validates the bytes and builds an index. `extent()` includes viewport
offsets. `frame(i)` decodes only the requested grid and returns an owned
`AnimationFrame` with `time_us` and `duration_us`. Handle `RecordingError.Invalid`,
`.Limit` or `.InvalidFrame` in the caller.
