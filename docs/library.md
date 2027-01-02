# Blood library

[Build Glyphbolt](../README.md#get-started) first. Run the examples from the repository root.

Use `glyphbolt.decode_text(bytes, .Utf8, rules)?` before layout to apply a control file. For repeated calls, compile it once with `glyphbolt.TextDecoder.new(.Utf8, rules)?`. Each `decoder.decode(bytes)?` starts with a fresh shift state. Use the renderer to filter terminal sequences before display. Set `paragraphs: true` or `blank_lines: .Trim` or `.Squeeze` in the render options.

The [library](../lib) has no host capabilities. Call `glyphbolt.render` to get text or `glyphbolt.layout` to inspect the grid. Coordinates start at zero. The two columns of a wide glyph refer to the same cell. Out-of-bounds lookups return `None`.

```blood
let art = glyphbolt.render("Glyphbolt", font: .Banner, width: 80)?
let grid = glyphbolt.layout("界", width: 2)?
assert grid.width() == 2
assert grid.cell(2, 0).is_none()
```

Use `font: .Banner` for five-row lettering with [Unicode keycaps](banners.md#unicode-banners). Set `banner_rtl: true` to reverse whole letters on each wrapped line of the built-in banner. External fonts use `FigOptions.rtl`. Set `ascii: true` for ASCII-only artwork.

[Animate a grid](animation.md#blood-library) with `grid.animate_effect(.Wipe, 7, frames: 30)?`. Use `effect.setting()` and `effect.configure` to [tune a built-in effect](animation.md#blood-library). Iterate or sample owned frames without a terminal. For custom motion, set waypoints and scene keys on a sprite. Use [`Recorder` and `Recording`](recordings.md#blood-library) to save and replay completed frames with their timing.

[Save GIF or lossless WebP](animation-encoding.md#blood-library) with `glyphbolt.AnimationEncoder`. It accepts borrowed RGBA pixels. Use `glyphbolt.Rasterizer` to paint a series of grids with a shared font cache.

[Simulate fire or dripping letters](simulations.md#blood-library) with `glyphbolt.Simulation.new(.Fire, 80, 24, seed: 7)?` or `.Drip`. Call `advance()` once per tick and `frame()` to sample the current grid.

Use `glyphbolt.parse_figfont(source)?` for an in-memory font. Pass the result to `glyphbolt.render_figfont(text, font, options)?` or `glyphbolt.layout_figfont(text, font, options)?`. An optional `FigOptions` argument controls spacing, direction and hardblanks. `glyphbolt.read_font_zip(bytes)?` checks and expands a pack into names and UTF-8 source strings. Parse each source before use. For name discovery alone, call `glyphbolt.list_font_zip(bytes)?`.

Transform a grid with `grid.filtered([.Crop, .Rotate(2), .Rainbow, .Border(false)])?`. This consumes the grid and returns a new one. The [filter API](../lib/filters.blood) counts clockwise eighth-turns. Use `.Border(true)` for ASCII. Call `grid.fit_width()` first to discard unused right padding while keeping indentation and blank rows. Filters preserve viewport offsets. Call `grid.in_viewport(80, 24, .Centre)?` after filtering to recalculate them.

Use [`Canvas.new()`](../lib/canvas.blood) to draw directly or [`Drawing.new()`](../lib/drawing.blood) to execute one instruction at a time. `execute` returns an optional inspection record. Pass `true` to `grid` for ASCII. The snapshot starts at the top-left of the current bounds.

```blood
let drawing = glyphbolt.Drawing.new()
let _ = drawing.execute("rect 0 0 9 3")?
let _ = drawing.execute("text 2 1 e Hello")?
assert drawing.grid(true)?.to_text(.Plain) == "+-------+\n| Hello |\n+-------+\n"
```

## Timed drawings

Use [`animate_drawing`](../lib/drawing_sequence.blood) to prepare a [drawing script](drawing.md#timed-drawing) without a terminal or clock. The callback receives each inspection record once in source order. A `DrawError` carries its one-based `line`, `kind` and safe `message()`.

```blood
let script = "text 0 0 e A\nrefresh 250\ntext 1 0 e B\nrefresh 500"
let opts = glyphbolt.DrawOptions { loops: 2, frames: 3 }
let seq = glyphbolt.animate_drawing(script, opts) { _ => }?
assert seq.frame_count() == 3 && seq.bounds().width == 2
assert seq.frame(1) is .Some(b) && b.text == "AB\n" && b.duration_us == 500_000
assert seq.frame(2) is .Some(a) && a.text == "A\n" && a.time_us == 750_000
assert seq.frame(3).is_none()
```

`DrawOptions` defaults to `timing: .Refresh`, one pass, Unicode and plain output. Set `timing: .Step(150)` for a 150 ms delay per operation. Set `ascii: true` or `colour: .Truecolour` before preparing frames. A zero `frames` field means all frames within the playback limits.

`DrawingSequence` stores at most one encoded pass. Each `DrawingFrame` has a zero-based `index`, source `line`, absolute start `time_us`, `duration_us` and newline-terminated `text` borrowed from the sequence. Use `text.to_owned()` to keep it longer. For a still export, use `snapshot_drawing(script, opts, index) { _ => }?`. It validates the complete script and replays the selected prefix into one grid on the common bounds. An out-of-range index returns `None`. For live input, call `Drawing.execute_event` to distinguish `Skip`, `Pen`, `Paint`, `Inspect` and `Refresh` as each line runs.

## Image conversion

Decode image bytes with [`decode_image`](../lib/image_decode.blood) or use `decode_tga` for a known footerless TGA. Use `decode_image(bytes, false)` to ignore JPEG orientation. Pass [static SVG](images.md#static-svg) as UTF-8 bytes to rasterise it at the document size. For small icons, call `decode_image(bytes, true, 160)` to request at least 160 pixels on the longer side within the work limits. You can also supply a `PixelImage` with width and height in pixels and a row-major vector of straight RGBA8 bytes. The [sampler](../lib/image_grid.blood) checks the buffer before use and returns a grid. The library defaults to 80 columns, an ASCII ramp and no colour. Set the palette before generating a coloured grid.

```blood
let pixels = glyphbolt.decode_image(bytes)?
let plain = pixels.to_grid(width: 80)?.to_text(.Plain)
let colour = pixels.to_grid(width: 80, symbols: .Half, palette: .Rgb)?.to_text(.Indexed)
let tinted = pixels.to_grid(width: 64, symbols: .Half, palette: .Sepia, cell_colour: .Median)?
let indexed = tinted.to_text(.Indexed, .Din99d)
let fixed = pixels.to_grid(width: 64, palette: .Fixed(.Indexed(14)))?.to_text(.Ansi)
let edges = pixels.to_grid(width: 72, symbols: .Braille, outline: .Hysteresis { low: 12, high: 32 })?.to_text(.Plain)
let preview = pixels.to_grid(width: 40, palette: .Rgb, effort: .Balanced, preprocess: true)?.to_text(.Truecolour)
let dots = pixels.to_grid(width: 80, dither: .Noise(42), auto_contrast: true)?.to_text(.Plain)
let shapes = glyphbolt.ImageShapes.from_classes([.Ascii, .Lines], [.Digits])?
shapes.fill = " .#"
let matched = pixels.to_grid(width: 72, symbols: .Match(move shapes))?.to_text(.Plain)
let words = pixels.to_grid(width: 72, symbols: .Repeat("Glyphbolt"), threshold: 96)?.to_text(.Plain)
```

For animated input, [open an animation](image-animation.md) and use `select` or `next` to borrow a composited frame. For repeated renders prepare an `ImageRenderer` once to reuse the validated ramp. Pass a `PixelView` to `renderer.render`. Use `image.pixels()` to borrow the pixels of a `PixelImage`.

Use `renderer.render_parallel(frame.pixels, 4)?` or `sheet.add_parallel(pixels, 4, "first")?` to request up to four [row workers](images.md#image-threads). Both take `std.tasks.Tasks` from the caller. Provide `std.tasks.PoolTasks` in a host with the scheduler capability. Values above eight use at most eight workers. Zero and one use the serial path. The ordinary `render` and `add` methods need no scheduler.

For [preview quality](images.md#preview-quality), set `ImageOptions.effort` to `.Fast` or `.Balanced`. The defaults are `.Exact` and `preprocess: false`.

To [position an image](images.md#image-viewport) after sampling, set `viewport_width`, `viewport_height` and `canvas_anchor` on `ImageOptions`. These fields position a sheet as one unit. Set `width` and `height` separately to control sampling. `grid.width()` and `grid.height()` describe the canvas. `grid.display_size()`, `renderer.size` and `sheet.slide_size()` include leading space.

Choose [image colours](images.md#choosing-colours) before sampling. Then encode the same grid with `.Ansi` (16 colours), `.Indexed` (256), `.Truecolour` or `.Plain`. The optional second argument to `to_text` defaults to `.Rgb`. It affects only 16- and 256-colour output.

Prepare [shapes](../lib/image_shapes.blood) once for repeated conversions. For a parsed FIGlet or TOIlet font, call `glyphbolt.ImageShapes.from_font(font, "ABCD")?`. For [TrueType outlines](images.md#shape-matching-and-repeated-text), pass the font bytes to `glyphbolt.ImageShapes.from_truetype(bytes, " .AILORT")?`. It reports `ShapeFontError` for invalid data, unsupported outlines, resource limits or an unusable glyph selection. The set owns its masks. You can release the font before rendering.

## Image sheets

Create an [`ImageSheet`](../lib/image_sheet.blood) with the image count, sampling options and layout. A positive `columns` fits the entire grid in one box. Zero stacks separate renders with a blank line between them. The box includes frames, labels, gaps and margins.

```blood
let opts = glyphbolt.ImageOptions { width: 80, height: 24 }
let sheet = glyphbolt.ImageSheet.new(2, opts, columns: 2, frame: true, labels: true)?
let a = sheet.decode(first)?
sheet.add(a, "first.png")?
let b = sheet.decode(second)?
sheet.add(b, "second.png")?
let pair = sheet.to_text(.Plain)?
let grid = sheet.into_grid()?
let svg = grid.export(.Svg)?
```

Add 1–64 images in row order. Each call borrows the pixels and stores a sampled grid. Use `sheet.decode(bytes)?` to sample small SVGs for the tile size and check the remaining pixel and SVG work budgets before allocating a raster. The decoder charges SVG drawing work when it runs. `sheet.add` counts the pixels against the 67,108,864-pixel total. For a known footerless TGA, call `decode_tga(bytes, sheet.pixels_left())?`. The per-image limits still apply. The complete result must fit 4,096 columns, 16,384 rows and 1,048,576 cells.

Use `sheet.into_grid()?` to consume a complete sheet for [export](#exporting-a-grid) or filtering. This keeps the tile layout and labels. Terminal links appear only in styled `sheet.to_text` output.

Use `sheet.size()?` before decoding the next image to check the minimum display size of the grid or stack, including leading space. The size is exact after the last image. For a slideshow, prepare a stack with zero columns. After adding the final image, call `sheet.slide_size()?` for the common width and height in cells. Use `sheet.slide(index, .Truecolour)?` to render one slide, numbered from zero.

Use `centre_x` and `centre_y` to centre within a tile. Set `margin_x` and `margin_y` in cells per side. The layout's `ascii` setting affects frames and labels. Choose ASCII image symbols separately. A third argument to `add` can supply an absolute local path for an OSC 8 label link. Supply it only for a terminal that accepts links. The renderer escapes the label and encodes the path. Neither string can exceed 4,096 UTF-8 bytes. Plain output always omits links.

## Terminal graphics

Call [`PixelImage.to_graphics`](../lib/graphics.blood) to encode a validated raster without a terminal. The result is the entire protocol stream with no newline. The caller chooses where to write it. The source stays available for another render.

```blood
let pixels = glyphbolt.decode_image(bytes)?
let direct = pixels.to_graphics(.Kitty)?
let wrapped = pixels.to_graphics(.ITerm2, passthrough: .Screen)?
let literal = pixels.to_graphics(.Sixel, passthrough: .Tmux, compress: false)?
let grid = pixels.to_grid(width: 80, symbols: .Half, palette: .Rgb)?
let repeated = grid.to_text(.Indexed, .Rgb, true)
```

For a partial write on a terminal, `GraphicsProtocol.cancel_bytes` returns recovery bytes for the selected passthrough mode. Only send them on interruption. A normal write needs no extra bytes.

`GraphicsOptions` defaults to `.None` for passthrough and `true` for optional Kitty and Sixel compression. iTerm2 always uses PNG. The third argument to `Grid.to_text` enables ANSI REP and defaults to `false`. Plain text never uses REP.

Catch `GraphicsError` for an invalid raster, pixel limit, output limit, tmux packet limit or PNG encoding failure. The [protocol limits and alpha rules](images.md#terminal-graphics) apply before any stream is returned. Automatic detection and character fallback belong to the CLI.

## Mermaid diagrams

Call [`detect_diagram(source)?`](../lib/diagram.blood) to identify a graph or flowchart, sequence diagram or entity relationship header. Detection stops at the header. Use `glyphbolt.parse_diagram(source)?` to validate the body and get `.Flowchart(chart)`, `.Sequence(chart)` or `.EntityRelationship(chart)`. For a known family, parse once to reuse the [diagram](diagrams.md). For a single render use `glyphbolt.render_flowchart(source, options)?`, `glyphbolt.render_sequence(source, options)?` or `glyphbolt.render_entity_diagram(source, options)?`.

Each chart's `title()` returns a borrowed string with the decoded [frontmatter title](diagrams.md#diagram-titles), or an empty string if absent. Literal and folded blocks use LF between rows. The final LF follows the block's `+` or `-` setting. For example, `title: >-` followed by the indented lines `Build` and `report` gives `"Build report"`. Detection and parsing both check the title limits.

```blood
let source = "graph LR; A-->B"
let chart = glyphbolt.parse_flowchart(source)?
let small = chart.render(.{ padding: 0, width: 7, ascii: true })?
assert small.compacted && small.warnings.is_empty()
assert small.grid.width() == 7
let vertical = chart.render(.{ direction: .Some(.TB) })?
let art = vertical.grid.to_text(.Plain)

let timeline = glyphbolt.parse_sequence("sequenceDiagram; A->>B: hi")?
assert timeline.participant_count() == 2 && timeline.message_count() == 1
let output = timeline.render(.{ width: 40, ascii: true })?
assert output.warnings.is_empty()

let schema = glyphbolt.parse_entity_diagram("erDiagram; A ||--o{ B : has")?
assert schema.entity_count() == 2 && schema.relationship_count() == 1
assert schema.attribute_count() == 0
let pair = schema.render(.{ width: 19, padding: 0 })?
assert pair.grid.width() == 19 && pair.warnings.is_empty()
```

[`FlowOptions`](../lib/flowchart.blood), [`SequenceOptions`](../lib/sequence.blood) and [`EntityOptions`](../lib/entity.blood) use display cells. Read `DiagramOutput.grid` and check `warnings` for `.Width { actual, target }` if the result must fit. Catch `DiagramError` for a one-based source `line`, a typed `kind` and a safe `message()`. The library never writes diagnostics.

`parse_flowchart` retains [compound node shapes](diagrams.md#compound-node-shapes) when you reuse a node ID. Each `render` call sizes the outlines for the requested padding and routes the edges to their visible sides. For example, `glyphbolt.render_flowchart("graph LR; A[[Go]]-->B[(DB)]", .{ padding: 0, width: 13 })?` produces a 13-column compact diagram in either encoding.

In a Blood string, `"graph LR\nA[Read\norder] --> B"` uses physical line breaks. The [multiline label](diagrams.md#multiline-node-labels) displays the same two rows as `"graph LR; A[Read\\norder] --> B"`. A missing target after the arrow gives `.Edge` on line 3 of the first source and line 1 of the second.

The [shape and label attributes](diagrams.md#shape-and-label-attributes) in `graph LR; A@{shape: subproc, label: Go} --> B@{shape: db, label: DB}` produce that same layout. Set only `shape` to preserve earlier text or only `label` to preserve the outline. Unknown shapes and repeated fields return `.Node`. Malformed labels can return `.Label`.

Links to [named subgraphs](diagrams.md#links-to-named-subgraphs) resolve during parsing, including forward references. For `graph LR; In --> G --> Out; subgraph G [Jobs]; X; end`, `node_count()` returns 3, `subgraph_count()` returns 1 and `edge_count()` returns 2. Conflicting frame and node IDs produce `.FrameNode`.

In `glyphbolt.parse_sequence("sequenceDiagram\\ncreate actor W\\nNote over A: wait\\nA->>W: start")?`, the escaped header selects `\n` as a statement separator. The [sequence](diagrams.md#sequence-diagrams) has two participants and one message. Creation takes effect at the message. A missing or unrelated message returns `.Lifetime` on the directive's physical source line. With a physical line or semicolon after the header, `\n` inside a label remains a line break.

## Exporting a grid

Call [`Grid.export`](../lib/export.blood) with a finished grid. It returns an owned `Vec<u8>` and needs no host capabilities. See [formats and limits](exports.md). The method borrows the grid, so you can reuse it for several formats.

```blood
let grid = glyphbolt.layout("Bolt", font: .Banner, width: 40, keep_painted_spaces: true)?
let title = grid.filtered([.Crop, .Rainbow])?
let svg = title.export(.Svg)?
let png = title.export(.Png, raster_background: .Some(0))?
let tga = title.export(.Tga, raster_background: .Some(0x253544ff))?
let html = title.export(.Html, colour: .Indexed)?
let ansi = title.export(.Ansi, colour: .Ansi, quantisation: .Din99d)?
```

The other formats are `.Plain`, `.Irc`, `.PostScript`, `.Troff` and `.BBCode`. Set `keep_painted_spaces` when laying out text to retain trailing backgrounds. It defaults to false. The export colour mode defaults to `.Truecolour` and the quantisation metric to `.Rgb`. Image grids need a palette when sampling. A later export cannot recover discarded colours.

For PNG and TGA, `raster_background` takes a straight `0xRRGGBBAA` value. The default is opaque black. A raster can have up to `MAX_RASTER_PIXELS` pixels. Each encoded file is limited to `MAX_EXPORT_BYTES` bytes.

To reuse a TrueType face, pass a byte slice to [`RasterFont.from_bytes`](../lib/image_font.blood). Keep the source bytes alive while using the font. Each export samples the required outlines with fresh scratch space.

```blood
let face = glyphbolt.RasterFont.from_bytes(bytes)?
let raster = glyphbolt.ExportOptions { raster_font: .Some(face), raster_background: .Some(0) }
let label = glyphbolt.layout("TAILOR", width: 6)?
let transparent_png = label.export(.Png, raster)?
let transparent_tga = label.export(.Tga, raster)?
```

Handle `ExportError.Empty` after cropping away all artwork, `.Limit` for excessive dimensions or bytes, and `.InvalidOptions` for conflicting settings. A malformed or unsupported raster font gives `.InvalidFont`. Excessive font size, glyph count or outline complexity gives `.FontLimit`.

## Reusing fonts and rendering asynchronously

Keep a `FontCache` in a long-running program. Pass the result of `read_font_zip` to `preload`, or supply named strings. This example assumes `source` contains the [Keycaps font](../examples/keycaps.tlf). The caller grants `.Scheduler` for the worker pool.

```blood
let cache = glyphbolt.FontCache.new()
cache.preload([glyphbolt.ArchivedFont { name: "keycaps", source }])?
if cache.get("keycaps") is .Some(font) {
    let opts = glyphbolt.Options { width: 40 }
    let direct = glyphbolt.render_figfont("Bolt", font, opts)?
    provide { std.tasks.PoolTasks } {
        glyphbolt.render_figfont_async("Bolt", font, opts, .{}) { move task =>
            // Other work can run here before joining.
            assert task.join()? == direct
        }
    }
}
assert cache.evict("keycaps")
cache.clear()
```

Keys are case-sensitive and use 1–255 bytes. A cache holds at most 32 fonts, 4 MiB of source data by input size and 262,144 decoded glyph and comment rows. It retains parsed fonts only. Decoded fonts can use more memory than their source. A failed batch leaves existing entries intact. Errors identify the zero-based input index and distinguish the font, source and row limits. Evict a key before reusing it. Lookups borrow the font for the render.

`render_async` has the same task interface for normal text and the built-in banner. Join the task or call `std.tasks.Task.cancel(move task)` inside the callback. A join returns the synchronous result or error. The task cannot escape its scope. Cancellation can still wait for CPU work to finish. A single short banner typically costs less to render synchronously. The CLI stays synchronous and does not create a cache or worker pool.
