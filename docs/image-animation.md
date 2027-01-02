# Reading image animations in Blood

Use `glyphbolt.open_animation` with a GIF, APNG or animated WebP byte slice.
The reader decodes one pass. The caller controls timing, repetition and
output. The library needs no terminal, file access or clock.

## Select a frame

`select` counts from zero. It composites the intervening rectangles in
order and returns the complete canvas. Going backwards restarts the pass.
An out-of-range index returns `.None` without changing the position.

```blood
fn snapshot(data: [u8], index: u64) -> Option<glyphbolt.Grid>
    fails { glyphbolt.ImageError, glyphbolt.ImageRenderError } {
    let reader = glyphbolt.open_animation(data)?
    let .Some(frame) = reader.select(index)? else { return .None }
    let grid = frame.pixels.to_grid(glyphbolt.ImageOptions { width: 60 })?
    .Some(move grid)
}
```

`ImageAnimationFrame.pixels` is a `PixelView` with pixel dimensions
`width` and `height`. Its `rgba` slice holds four straight RGBA8 bytes
per pixel in row order. The view borrows the decoder's canvas until you
change the reader. Use `frame.pixels.to_owned()` to keep a `PixelImage`
copy. The reader itself borrows the original bytes. Keep them alive and
unchanged while reading.

## Read one pass

```blood
fn duration_ns(data: [u8]) -> u64 fails { glyphbolt.ImageError } {
    let reader = glyphbolt.open_animation(data)?
    let total = 0u64
    while reader.next()? is .Some(frame) {
        total += frame.delay_ns
    }
    total
}
```

After `select(i)`, `next()` reads frame `i + 1`. At the end it returns
`.None`. Use `reader.rewind()?` to reset the cursor and canvas. A frame
has a zero-based `index`, `delay_ns` rounded to the nearest nanosecond and
`delay_ms` rounded to the nearest millisecond. Zero delays stay zero.
APNG uses a denominator of 100 when the stored denominator is zero.

`reader.info()` returns an `AnimationInfo` with `format`, `width`, `height`,
`frame_count` and the raw `loop_count`. Use `info.plays()` for the total
number of passes, including the first. Zero means repeat forever.
For a conservative pixel budget, use `info.pixels_per_frame()`. It returns
the larger of the canvas area and the largest encoded GIF rectangle.

| Format | Raw loop count | Canvas |
| --- | --- | --- |
| `.Gif` | Extra repeats. A missing extension gives `.None` and one pass. | The first frame must fit the logical screen. Later updates are clipped. The full rectangle counts towards the work limit. The last recognised loop extension wins. A single image is one frame. |
| `.Apng` | Total plays. | Starts transparent. A separate default PNG image is excluded. Supports source, over, background and previous. |
| `.Webp` | Total plays. | Reads VP8, VP8 with an alpha plane, and VP8L. Uses transparent black for the initial canvas and background disposal, as in libwebp. The optional background colour is a display hint. |

The Blood GIF decoder follows Pillow for background disposal. The first
frame decides whether the canvas supports transparency. If the first
frame is opaque, clearing a later rectangle can restore an opaque palette
colour where a browser such as Chrome would show transparency. A frame
without a transparent index can also restore the background colour.

For a still, `glyphbolt.decode_image` keeps its existing behaviour. It
returns the first GIF or WebP image and the default PNG image. In APNG a
separate poster can differ from animation frame zero.

## Reuse the renderer

For repeated calls, prepare the symbols and validate a custom ramp once.
Use `size` to check the fitted columns and rows before rendering. It takes
the width and height in pixels. `render` borrows the current canvas and
checks the buffer length each time.

```blood
fn render_pass(data: [u8]) -> u64
    fails { glyphbolt.ImageError, glyphbolt.ImageRenderError } {
    let reader = glyphbolt.open_animation(data)?
    let info = reader.info()
    let renderer = glyphbolt.ImageRenderer.new(glyphbolt.ImageOptions { width: 64 })?
    let (columns, rows) = renderer.size(info.width, info.height)?
    if columns * rows * info.frame_count > glyphbolt.MAX_CELLS { return 0 }
    let bytes = 0u64
    while reader.next()? is .Some(frame) {
        let grid = renderer.render(frame.pixels)?
        bytes += grid.to_text(.Plain).len()
    }
    bytes
}
```

The [CLI](images.md#playback-and-snapshots) also limits total cells,
pixels and repeated file decoding across passes.

## Limits and failures

The reader checks the container, dimensions and frame bounds on open.
It keeps a bounded index of frame metadata for APNG and WebP. It reuses
canvas and scratch storage, saving a previous rectangle when needed.
It never retains a list of decoded canvases.

Allow up to 16 MiB of input, 16,384 pixels per side and 16,777,216 pixels
per canvas. The limit is 4,096 chunks or GIF blocks, including nested WebP
chunks. The frame rectangles in a pass can total up to
`glyphbolt.MAX_ANIMATION_PIXELS` (536,870,912 pixels).

- `ImageError.Unsupported` includes ordinary PNG, static WebP and other unsupported formats or encodings.
- `ImageError.Limit` reports size or work limits.
- `ImageError.Invalid` reports malformed, truncated or overly complex data.

Compressed pixels are checked on demand. An error in a later frame can
surface during `next()` or `select()`. After a decode error, rewind before
reading again.
