# Performance checks

Every PR runs the required **Blood checks** job. Compare the proposed merge with the first parent of the tested merge on the same Ubuntu x86-64 runner. Both builds use release mode. Look in the Actions summary for the comparison and download the `performance` artifact for raw samples, commit IDs and compiler details. Main builds record standalone results. Artifacts expire after 90 days or earlier under repository policy.

When a GitHub release is published, a separate job attaches `performance.json` to that release for longer-term history. It runs without checking out code. Release publication must trigger Actions and permit adding assets. Published reports are write-once. A rerun cannot overwrite an existing asset. Compare records only for matching workloads and platforms. Runner hardware and load vary across runs.

## Startup v2

Measure a new CLI process from spawn through exit with closed input from the null device and output redirected to temporary files. Verify each checkout’s own `benchmarks/startup.txt`, successful exit and empty stderr every time. Exclude setup and verification from timing. After five warm-ups per binary, alternate order across three rounds of 50 pairs. The summary combines all 150 samples per binary.

A metric fails when its round median increases by **more than both** limits in at least two rounds. Binary size and P95 are informational. Explain intentional growth in the PR. These initial limits allow for shared runner noise. Revisit them using repeated measurements on unchanged code.

| Metric | Relative | Absolute |
| --- | ---: | ---: |
| Median elapsed time | 25% | 0.15 ms |
| Median process peak RSS | 25% | 512 KiB |

A positive delta means a higher cost. On Linux each timed launch is followed by an untimed GNU time run for peak RSS. This avoids inheriting Python’s memory footprint in the measurement. A small launcher floor and kernel accounting granularity remain. On macOS the timed child reports RSS via wait4. The initial [Mac baseline](https://github.com/danjdewhurst/glyphbolt/commit/c321d9822f2c53b193eb43abd655cc08a2d987a0) measured 1.141 ms median over 300 warm pipe launches on an M4 Pro. Its destination and OS differ from CI. Never use it as a Linux threshold.

## Reproduce locally

Use Python 3.10+ on macOS or Linux (with GNU time) and the pinned Blood compiler. Build each trusted revision in its own checkout root next to its benchmarks directory. From the candidate root run the following, replacing the base path.

```sh
blood build cli.main --release -o ./glyphbolt
python3 -m unittest discover -s benchmarks
python3 benchmarks/compare.py ./glyphbolt --base /path/to/base/glyphbolt
```

Omit `--base` for a standalone measurement. The command overwrites `performance.json`. Keep it outside version control. For a regression, reproduce with the same builds and inspect individual rounds before changing code. The gate covers startup only. Measure builds, rendering, sustained memory use and throughput separately when relevant. When the CLI contract changes, update the candidate fixture, keep the base fixture unchanged and version any incompatible series.

## Sheet v1

`glyphbolt image examples/ridge.png examples/beacon.svg --grid 2 --width 79 --frame --labels --centre-x --ascii --no-colour`
decodes the PNG and SVG, samples each at its tile size and lays out one
labelled row. Each run must reproduce [sheet.txt](sheet.txt). Compare builds
only when both ship the same images and expected output. The first result
is a standalone baseline.

## Banner v1

Run `glyphbolt banner --width 80 --no-colour Glyphbolt` with the same launch,
output and sampling protocol as startup. Check each render against
[`banner.txt`](banner.txt). Only compare builds that ship this fixture. The
first result is a standalone baseline. These timings include process startup
and file output. They are informational and do not change the startup gate.
Use `blood bench` to measure the library alone.

## Unicode banner v1

Run `glyphbolt banner --width 40 --no-colour 'Go Ω界é👩🏽‍💻'`. The sample
includes a decomposed acute accent and a joined emoji with a skin tone.
Check the [five rows](unicode-banner.txt) byte for byte. This informational
workload uses the same launch and sampling protocol as Banner v1. The first
build with the fixture establishes a standalone baseline.

## Keycaps v1

Run `glyphbolt banner --width 80 --no-colour --font examples/keycaps.tlf Glyphbolt`
with the same protocol. Compare the builds only when the [font](../examples/keycaps.tlf)
is identical in both checkouts. A font change starts a new standalone baseline.
Verify each build against its own [keycaps.txt](keycaps.txt).
This workload includes file access, TOIlet parsing, layout and UTF-8 output.
Like Banner v1, this is informational.

## Library font cache

Run `blood bench --samples 31`. Both [cache workloads](../lib/bench.blood)
render `Glyphbolt` at 80 columns with the same one-row FIGlet font. The
`bench_parse_and_render` workload parses the source on each iteration.
`bench_cached_render` preloads the font once and includes the lookup in every
timed iteration. Neither workload starts a process or writes to a terminal.
The [cache tests](../lib/font_cache_tests.blood) compare the resulting bytes.

## Paragraph input

Run `blood bench -k bench_paragraphs --samples 31`. Each iteration parses a
FIGlet uppercase rule, decodes Latin-1 text, joins two pairs of lines, renders
an 80-column ASCII banner and reduces the gap to one row. This includes rule
compilation but excludes process startup and file access.

## Filter chain

Run `blood bench -k bench_filtered_banner --samples 31`. The test lays out
the same 80-column banner as `bench_banner`, crops it, applies rainbow and
metallic colour, adds a Unicode border and serializes the result to RGB ANSI.
This measures all four filters and encoding without terminal I/O. Compare
with the same filter benchmark across builds. A plain banner omits the
filters and colour bytes.

Run `blood bench -k bench_rotate_mirror --samples 31` for reversed row
traversal and a quarter turn. Its six-column box contains a wide glyph,
so the centre row needs two columns after rotation.

## Drawing v1

The CLI comparison runs `glyphbolt draw --input examples/bolt.draw --ascii --no-colour`.
It includes reading and parsing the [script](../examples/bolt.draw), drawing a
polygon and frame, flood filling the interior and writing the [38×11 ASCII
result](drawing.txt). Only compare builds with identical scripts. This
workload is informational and uses the startup sampling protocol.

Run `blood bench -k bench_canvas --samples 31` for an 80×24 drawing with a
tile fill, a diagonal, a reflected copy and text. It includes plain output
encoding and excludes script parsing, process startup and terminal I/O.

## Drawing playback v1

The CLI comparison plays one pass of the [radio mast](../examples/radio.draw)
and checks all four 25×9 frames against [radio.txt](radio.txt). This includes
startup, input, validation, drawing, ASCII encoding and file output. Redirection
skips the delays. The first measurement is a standalone baseline. Compare
builds only when the script is identical.

```sh
./gbolt draw --play --input examples/radio.draw --ascii --no-colour | cmp - benchmarks/radio.txt
```

To check memory over repeated passes on Linux, compare the peak RSS in KiB
with `--loops 1` and `--loops 9000`. Both runs prepare the same four frames.

```sh
/usr/bin/time -f '%M' ./gbolt draw --play --loops 9000 --input examples/radio.draw --ascii --no-colour > /dev/null
```

## Image v1

Run `glyphbolt image examples/ridge.png --width 80 --ascii --no-colour` to
convert a 320×160 [PNG](../examples/ridge.png) to the [80×20 result](image.txt).
The CLI comparison includes startup, file access, decoding, area sampling
and plain output. It follows the startup sampling protocol. Compare builds
with identical PNG files. The second PNG workload uses the same input and
dimensions with `--auto-contrast --ramp ' @' --dither diffusion` and checks
the [two-symbol result](diffusion.txt). Both workloads are informational.

For a separate [row worker comparison](threads.py), run
`python3 -B benchmarks/threads.py` after building the release CLI.
The script compares limits of 1, 2, 4 and 8 on a 2048 × 2048 generated PGM.
It verifies 128 × 64 plain ASCII cells against the stripe pattern on every
launch. It alternates the order, warms up twice, then measures 31 runs
per limit with the same time and peak RSS method as the CLI comparison.
The Blood task pool can use fewer workers. Record CPU availability and
`BLOOD_THREADS` when comparing runs.

The [preview workload](preview.txt) samples the ridge at 24 columns with
`--effort balanced --preprocess on --ascii --no-colour`. It measures both options together.
A base revision without the fixture has no time for this workload.

Compare `bench_image_ascii`, `bench_image_preview` and `bench_image_fast`
to isolate exact, balanced and fast sampling. They use the same 640 × 360
source and 80-column plain output with no decoding or preprocessing.
`bench_image_preview_median` uses balanced sampling, RGB median ink and
tone preprocessing at the same dimensions.

The [watch workload](watch.txt) measures the first picture only. Run
`glyphbolt image examples/ridge.png --watch --frames 1 --width 24 --ascii --no-colour`.
The frame limit exits before the first polling delay. The output matches
a still conversion with the same dimensions.

Run `blood bench -k bench_image --samples 31` for the library. These cases
sample a 640×360 RGBA gradient with hard edges and partial transparency.
The ASCII case writes 80 columns of plain text. The Braille case writes
160 columns with 256-colour ANSI. Each includes encoding and excludes source
generation, file decoding and terminal I/O. Compare each case across builds.

The diffusion and outline cases use the same source and 160-column indexed
Braille output. Diffusion spreads quantisation error to adjacent dots. The
outline case stretches the histogram and uses 12 and 32 as the low and high
thresholds. Compare output size as well as time. Dithering can fill areas
that would otherwise be blank, adding both glyphs and colour changes.

The octant case shares the Braille input, dimensions and encoding. Shape
matching adds diagonal strokes to half the source to exercise both paths,
matching silhouettes and filling smooth areas. It prepares the 128 built-in
shapes before the timer starts. Compare each case with the same workload
in another build.

The **TrueType v1** CLI workload runs the image guide's
[test font example](../docs/images.md#shape-matching-and-repeated-text)
with `--no-colour` for a [64×16 result](truetype.txt). It includes parsing
the 1,008-byte font, rasterising the selected outlines and matching shapes.
Compare builds only when both the font and PNG match. For a library client
that reuses the masks, measure `ImageShapes.from_truetype` separately from
`PixelImage.to_grid`.

The **SVG v1** CLI workload runs
`glyphbolt image examples/beacon.svg --width 72 --ascii --no-colour`.
It scans the [lighthouse](../examples/beacon.svg), rasterises paths,
translucent shapes, a linear gradient and three local references at 360×180,
then checks the [72×18 result](svg.txt). Compare builds with identical SVG
input. This workload uses the startup protocol and is informational.

Three additional cases use the Braille source and size. `bench_image_median`
changes only the sampling method. `bench_image_din99d` changes only the
distance metric for indexed output. `bench_image_ansi_amber` applies an
amber tint and uses 16-colour ANSI. Compare both time and encoded bytes
as the number and length of colour changes can differ.

Run `blood bench -k bench_image_sheet --samples 31` to fit four copies of
the gradient into an 80×30 box. This includes sampling half blocks, centring
the images in two columns, drawing frames, measuring Unicode labels and
encoding 256-colour ANSI. It excludes decoding, file access and terminal I/O.

Run `blood bench -k bench_exif --samples 31` for the [JPEG decoder](../lib/image_decode_bench.blood).
The stored and rotated cases decode the same 1280×720 JPEG with an EXIF
quarter turn. The square case exercises in-place rotation at 1024×1024.
Each measures decoding from memory, including any rotation. Image generation,
encoding, terminal sampling and output are outside the timer.

Run `blood bench -k bench_scanlines --samples 31` for the 640×352 Radiance
RGBE and OpenEXR ZIP decoders. Both expand a uniform grey raster and convert
linear light to sRGB. The test checks that every output byte matches. The
inputs are highly compressible and exclude file I/O and terminal output.

## Viewport v1

Render [the ridge](../examples/ridge.png) at 32 columns in the lower right
of a 64 × 16 viewport. Check all bytes against [viewport.txt](viewport.txt),
including the eight blank lines and the 32 leading spaces on each image row.
Only compare builds that support image viewports and use the same fixture.

## Terminal graphics

The CLI comparison decodes the first frame of Flight and writes a
64 × 28 Sixel image. It checks every byte against [the fixture](sixel.b64)
before comparing runtimes. Base64 keeps terminal controls out of the
file. The first run is a standalone baseline.

```sh
./gbolt image examples/flight.png --graphics sixel | python3 -c 'import base64, sys; print(base64.b64encode(sys.stdin.buffer.read()).decode())' | cmp - benchmarks/sixel.b64
```

The CLI comparison redirects stdout and cannot exercise interactive
detection. On Linux or macOS, measure the delay to the first artwork byte
on a private pseudo-terminal with the [probe benchmark](terminal_probe.py).

```sh
python3 -B benchmarks/terminal_probe.py ./glyphbolt --runs 31
```

Each run renders Ridge at 80 × 24 cells with 640 × 384 reported pixels.
The benchmark simulates Kitty, iTerm2 and Sixel replies, plus a silent
terminal. It checks the entire result against an explicit render each time.
The median includes launching Glyphbolt, image decoding and the simulated
round trip. A silent terminal adds the 150 ms reply budget. No real terminal
reads the query.

Run `blood bench -k bench_graphics --samples 11` for the
[library encoders](../lib/graphics_bench.blood). Each uses the image
gradient, sharp edges and partial alpha described above. Compare the
640×360 Kitty and Sixel cases with their `_raw` variants to isolate
optional compression. iTerm2 always sends a PNG. The `_hd` cases
use 1920×1080 pixels, just below the 2,097,152-pixel limit.
These measurements exclude input generation, decoding and terminal I/O.

Compare release output sizes without printing control sequences. Run
the [decoder tests](../tests/test_graphics.py) before interpreting
the results. They check the recovered pixels, chunking, passthrough,
terminal selection, error paths and ANSI repeat expansion.

```sh
python3 -B -m unittest discover -s tests -p test_graphics.py
./gbolt image examples/ridge.png --graphics auto | cmp benchmarks/image.txt -
for mode in off on; do
  ./gbolt image examples/ridge.png --graphics kitty --escape-compression "$mode" | wc -c
  ./gbolt image examples/ridge.png --graphics sixel --escape-compression "$mode" | wc -c
  ./gbolt image examples/ridge.png --width 80 --symbols half --colour 256 --escape-compression "$mode" | wc -c
done
./gbolt image examples/ridge.png --graphics iterm2 | wc -c
```

## Flowchart v1

Run `glyphbolt diagram --input examples/publish.mmd --width 80 --ascii --no-colour`.
Compare only builds with the same [source](../examples/publish.mmd). Each build
must match its own [flowchart.txt](flowchart.txt). The informational workload
includes input, parsing, subgraph layout, labelled routing and file output.
Run `blood bench -k bench_flowchart --samples 31` for the Unicode library
render and plain encoding without process startup or file access.

## Labels v1

Run `glyphbolt diagram --input examples/labels.mmd --width 80 --padding 0 --ascii --no-colour`.
The [source](../examples/labels.mmd) continues three node labels across physical lines.
The CLI must match [labels.txt](labels.txt). The first build with this source records a
standalone measurement. Later comparisons require identical input.

Run `blood bench -k bench_multiline_flowchart --samples 31` to measure parsing,
layout, labelled routing and plain Unicode encoding without file access.

## Orders v1

Run `glyphbolt diagram --input examples/orders.mmd --width 80 --padding 0 --ascii --no-colour`.
Check [orders.txt](orders.txt) before comparing timings. CI records the first
measurement without a percentage when the base lacks the source or fixture.

Run `blood bench -k bench_compound_flowchart --samples 31` for the
[order example](../examples/orders.mmd) with zero padding and an 80-column
target. This measures a literal title, six compound nodes, two labelled
branches and plain Unicode encoding. Use it as a standalone baseline on
builds that support the title and shapes.

Use `blood bench -k bench_flowchart_escaped_quotes --samples 31` to measure
parsing alone. Its four lines repeat a box label starting with an escaped
quote 8,188 times in total. Reusing one node isolates the cost of telling
these labels apart from slanted nodes with quoted text.

## Order shapes v1

Run `glyphbolt diagram --input examples/order-shapes.mmd --width 80 --padding 0 --ascii --no-colour`.
The [attribute source](../examples/order-shapes.mmd) and the [bracketed source](../examples/orders.mmd)
must both match [orders.txt](orders.txt). The first build with the new input records a standalone
result. Later builds compare only identical input files.

Run `blood bench -k flowchart --samples 31` to compare `bench_attribute_flowchart` with
`bench_compound_flowchart`. Both render the same Unicode grid, including its title and routed labels.
The attribute version also resolves shape aliases, a forward reference and an earlier node label.

## Frames v1

Run `glyphbolt diagram --input examples/frames.mmd --width 80 --padding 0 --ascii --no-colour`.
Check [frames.txt](frames.txt) before comparing builds with the same
[source](../examples/frames.mmd). The first run on a build that supports
frame links is a standalone baseline.

Run `blood bench -k bench_frame_flowchart --samples 31` for the same graph
with Unicode borders. This measures parsing forward references, laying out
a vertical group inside a horizontal flowchart, routing a labelled link
between frames and encoding the result without process startup or file I/O.

## Sequence v1

Run `glyphbolt diagram --input examples/build.mmd --width 80 --ascii --no-colour`.
Use the same [source](../examples/build.mmd) for each build and check its
own [sequence.txt](sequence.txt). This informational workload includes
file I/O, message numbering, activation tracking, nested branches and a note.
Run `blood bench -k bench_sequence --samples 31` for the Unicode library
render and plain encoding without startup or file access.

## Worker handoff v1

Run `glyphbolt diagram --input examples/handoff.mmd --width 80 --padding 0 --ascii --no-colour`.
Check [handoff.txt](handoff.txt) against the [source](../examples/handoff.mmd).
The first build with this example records a standalone result. Later runs
compare the same input. This case includes a late box declaration, a note
between creation and its message, a partial frame and a final return.
Run `blood bench -k bench_sequence_handoff --samples 31` to measure the
Unicode library render and plain encoding without file or process overhead.

## Entity relationships v1

Run `glyphbolt diagram --input examples/catalogue.mmd --width 80 --ascii --no-colour`.
Compare builds with the same [catalogue](../examples/catalogue.mmd). Check each
build against its own [entity.txt](entity.txt). This workload includes file I/O,
attribute layout, composite keys, a self-link and two crossing relationships.
Use `blood bench -k bench_entity --samples 31` to time the Unicode library
render and plain encoding without file access or process startup.

## Animation v1

The CLI comparison reads the [ASCII banner](banner.txt) and streams 12
plain slide frames at 40×5 with seed 7. It verifies the complete
[frame stream](animation.txt). This informational workload includes process
startup, input, layout, motion, encoding and file output. Redirected frames
have no sleep or terminal controls. Compare only identical input banners.

Run `blood bench -k bench_animation --samples 31` for the [library](../lib/animation_bench.blood).
The first-frame case includes banner layout, seeded slide preparation and
encoding frame zero. The effects case prepares and encodes 30 plain frames
each for expand, middleout, scattered, rain, pour and randomsequence. It
reuses one centred 80×24 canvas with seed 7. The 60-frame case reuses a prepared
80×24 animation. It samples curved paths, fades a gradient and encodes
each frame in RGB. The sparse case encodes 64 plain slide frames with
two letters at opposite corners of a 4,096×256 canvas. The sparse matrix
case uses the same layout and encodes frame 32 in RGB, including the
falling trails in otherwise empty columns. The sparse storm case adds a sprite in the
opposite corner from a small storm. It encodes one plain frame at
index 500,000. Run all three with
`blood bench -k bench_animation_sparse --samples 31`. All cases exclude
terminal I/O and real-time pacing.

To check steady memory on Linux, vary `--frames` from 60 to 60,000 and
1,000,000. Compare peak RSS in KiB for the same release build.

```sh
/usr/bin/time -f '%M' ./gbolt animate Glyphbolt --width 9 --frames 60000 --fps 60 --seed 7 --effect slide --gradient '#00ccff,#ff3300' --colour rgb > /dev/null
```

## Text effects v1

Run two passes of `rain,pour` on the same [banner](banner.txt) with seed 7.
Each effect has six frames on a 40×9 canvas with the text anchored at the
bottom. This exercises track replacement, motion and output. Compare the
complete [24-frame stream](effects.txt) on every launch. The first result
is a standalone baseline.

## Text lighting v1

The CLI streams seven plain frames per effect at nine columns with seed 7.
Each launch must match [lighting.txt](lighting.txt). The first result is a
standalone baseline. The library benchmark uses the same effects and seed
with a centred 80×24 banner and 30 RGB frames per effect.

```sh
./gbolt animate Glyphbolt --width 9 --frames 7 --effect colorshift,highlight,sweep,waves --seed 7 --no-colour | cmp - benchmarks/lighting.txt
blood bench -k bench_animation_lighting --samples 31
```

## Projected text effects v1

This second batch adds two rows of headroom for lines above the letters.
Check [the complete CLI stream](projections.txt) with seven plain frames
per effect. The library uses the same 80×24 RGB setup as Text lighting v1.

```sh
./gbolt animate Glyphbolt --width 9 --height 3 --text-anchor s --frames 7 --seed 7 --no-colour \
    --effect beams,laseretch,spotlights,synthgrid | cmp - benchmarks/projections.txt
blood bench -k bench_animation_projections --samples 31
```

## Code streams and corrections v1

Two lines of text show where the bits turn and the falling digits stop.
Compare [all 20 plain frames](codes.txt) on every launch. The library
benchmark uses a centred 80×24 banner and 30 RGB frames per effect.

```sh
printf 'Glyph\nbolt' | ./gbolt animate --width 5 --height 4 --text-anchor s --frames 5 \
    --seed 7 --no-colour --effect binarypath,decrypt,errorcorrect,matrix | cmp - benchmarks/codes.txt
blood bench -k bench_animation_codes --samples 31
```

## Print, unstable and VHS tape v1

Watch the first line feed upwards, the letters scatter and the static
cross each row. Check [all 15 plain frames](signal.txt). The library
benchmark uses a centred 80×24 banner and 30 RGB frames per effect.

```sh
printf 'Glyph\nbolt' | ./gbolt animate --width 5 --height 4 --text-anchor s --frames 5 \
    --seed 7 --no-colour --effect print,unstable,vhstape | cmp - benchmarks/signal.txt
blood bench -k bench_animation_signal --samples 31
```

## Gravity effects v1

The two rows above the letters leave room for bounces and bubbles.
Check [all 28 plain frames](gravity.txt) against the CLI. The library
uses a centred 80×24 banner and 30 RGB frames per effect.

```sh
printf 'Glyph\nbolt' | ./gbolt animate --width 5 --height 4 --text-anchor s --frames 7 \
    --seed 7 --no-colour --effect blackhole,bouncyballs,bubbles,crumble | cmp - benchmarks/gravity.txt
blood bench -k bench_animation_gravity --samples 31
```

## Orbit and swarm effects v1

Check [the 21 plain frames](formations.txt) at 9×5. The CLI anchors the
text at the bottom of the canvas. The library benchmark uses a centred
80×24 banner and 30 RGB frames per effect.

```sh
./gbolt animate Glyphbolt --width 9 --height 5 --text-anchor s --frames 7 \
    --seed 7 --no-colour --effect orbittingvolley,rings,swarm | cmp - benchmarks/formations.txt
blood bench -k bench_animation_formations --samples 31
```

## Text arrivals v1

Scroll, slice and spray two lines of text on a 5×4 canvas. The CLI checks
[all 21 plain frames](arrivals.txt). The library prepares a centred 80×24
banner and encodes 30 RGB frames per effect.

```sh
printf 'Glyph\nbolt' | ./gbolt animate --width 5 --height 4 --text-anchor s --frames 7 \
    --seed 7 --no-colour --effect overflow,slice,spray | cmp - benchmarks/arrivals.txt
blood bench -k bench_animation_arrivals --samples 31
```

## Fire, smoke and weather v1

Use the same 5×4 canvas to check [28 plain frames](atmosphere.txt).
This covers flame fronts, radial bursts, curling letters and a storm
that draws into the gaps. The library encodes 30 RGB frames per effect
on a centred 80×24 banner.

```sh
printf 'Glyph\nbolt' | ./gbolt animate --width 5 --height 4 --text-anchor s --frames 7 \
    --seed 7 --no-colour --effect burn,fireworks,smoke,thunderstorm | cmp - benchmarks/atmosphere.txt
blood bench -k bench_animation_atmosphere --samples 31
```

## Configured matrix trails v1

Set the [generated control](../docs/animation.md#built-in-effect-settings)
for a trail of two digits. Compare all [nine plain frames](configured.txt)
on a 9×5 canvas when both builds ship the fixture. The first run gives a
standalone baseline. The library benchmark validates the same setting,
prepares an 80×24 banner and encodes RGB frame 400,000 of a million.

```sh
./gbolt animate Glyphbolt --width 9 --height 5 --text-anchor s --frames 9 --seed 7 \
    --no-colour --effect matrix --fx-trail 2 | cmp - benchmarks/configured.txt
blood bench -k bench_animation_configured --samples 31
```

## Local text effect v1

Load [arc.effect](../examples/arc.effect), override two settings and compare
all [nine plain frames](plugin.txt) on a 17×6 canvas. A baseline needs the
same file and fixture. The library benchmark parses a separate effect,
binds a setting, applies seeded scatter and samples frame 500,000 of a
million-frame animation. It includes RGB encoding on an 80×24 banner.

```sh
./gbolt animate Glyphbolt --width 17 --height 6 --text-anchor s --frames 9 --seed 7 \
    --no-colour --plugin examples/arc.effect --fx-rise 6 --fx-drift 4 | cmp - benchmarks/plugin.txt
blood bench -k bench_animation_plugin --samples 31
```

## Simulations v1

The CLI comparison samples frame 15 of each [simulation](../docs/simulations.md)
at 40×12 with seed 7. Check the complete [fire](fire.txt) and [drip](drip.txt)
snapshots. These informational workloads include startup, seeded setup,
the preceding ticks, ASCII encoding and file output.

```sh
./gbolt simulate fire --width 40 --height 12 --seed 7 --intensity 70 --snapshot 15 --ascii --no-colour | cmp - benchmarks/fire.txt
./gbolt simulate drip --width 40 --height 12 --seed 7 --snapshot 15 --ascii --no-colour | cmp - benchmarks/drip.txt
```

Run `blood bench -k bench_simulation --samples 31` for the
[library benchmarks](../lib/simulation_bench.blood). Each iteration creates
an 80×24 simulation with seed 7. The first-frame cases include setup and RGB
encoding. The 60-frame cases include the same setup and encode two seconds
at 30 fps without pacing or terminal I/O.

On Linux, vary `--frames` between 60, 6,000 and 60,000 for each mode.
Compare peak RSS in KiB with output sent to the same destination.

```sh
/usr/bin/time -f '%M' ./gbolt simulate fire --width 80 --height 24 --seed 7 --frames 60000 --colour rgb > /dev/null
/usr/bin/time -f '%M' ./gbolt simulate drip --width 80 --height 24 --seed 7 --frames 60000 --colour rgb > /dev/null
```

## Terminal recording v1

Play the [GBR1 fixture](../examples/bolt.gbr) once without terminal delays.
The comparison includes startup, file access, full validation, indexing,
decoding and plain output. Compare only identical recording inputs.
The fixture captures two original effects on a 9×3 canvas at 12 fps.
Reproduce both the saved data and the [18 printed frames](replay.txt).

```sh
tmp=$(mktemp -d)
./gbolt animate Glyphbolt --effect waves,beams --width 9 --height 3 --text-anchor s \
    --frames 9 --fps 12 --seed 7 --colour rgb --record "$tmp/bolt.gbr"
cmp "$tmp/bolt.gbr" examples/bolt.gbr
./gbolt replay examples/bolt.gbr --no-colour | cmp - benchmarks/replay.txt
blood bench -k bench_recording --samples 31
```

The [library benchmarks](../lib/recording_bench.blood) prepare the same
effects on an 80×24 banner before timing. The save case encodes all 18
grids. The open case copies and validates the buffer, builds the index and
renders frame zero. The seek case reads frame 13 of an already open
recording and encodes its RGB output. None of these includes host I/O.

## Animated image playback v1

Render the first eight frames of the original [Flight APNG](../examples/flight.png)
at 32 columns. Each frame has seven rows. The comparison checks every byte
against [the plain frame stream](flight.txt). The measurement includes startup,
input, animation parsing, compositing, resampling and writing to a file.
There are no terminal delays.

```sh
./gbolt image examples/flight.png --play --frames 8 --width 32 --ascii --no-colour | cmp - benchmarks/flight.txt
```

## Animated image reader

Run `blood bench -k bench_image_animation --samples 31` for the
[reader](../docs/image-animation.md). The [workload](../lib/image_animation_bench.blood)
generates one lossless WebP before timing. A 320×180 gradient is followed
by 23 translucent 32×32 updates. Every third update clears its rectangle
before the next frame.

- `bench_image_animation_still` decodes the first image with `decode_image`.
- `bench_image_animation_first` opens the animation and reads the first frame.
- `bench_image_animation_pass` rewinds an open reader and decodes all 24 frames.

The first two cases must give identical pixels. The pass includes blending
and disposal. All three exclude file I/O, grid conversion and display time.

## Animated exports

The CLI comparison verifies the complete [radio GIF](gif-export.gif)
and [Flight WebP](webp-export.webp) bytes on each launch. The first run
of each workload is a standalone baseline.

```sh
./gbolt draw --play --input examples/radio.draw --format gif --plays 3 | cmp - benchmarks/gif-export.gif
./gbolt image examples/flight.png --play --width 8 --frames 2 --format webp | cmp - benchmarks/webp-export.webp
```

Run `blood bench -k bench_animation_encode --samples 31` for the four
[encoder workloads](../lib/animation_encode_bench.blood). Each writes
24 complete 320 × 180 frames. Compare GIF and WebP separately for the
flat and gradient inputs. The timer excludes frame construction,
file I/O and verification. The gradient test checks full WebP pixels,
GIF transparency and the mean difference in visible channels.

To include grid rendering and file output, run the [CLI examples](../docs/animation-encoding.md#command-line)
in a fresh directory for each build. Use the same dimensions, seed,
frame count and format. Check the dimensions, decoded pixels, frame
delays and play count before comparing time, peak memory and file size.

## Still exports

The **SVG export v1** CLI case converts the Ridge PNG to an 8 × 2 half-block grid
and checks the [complete document](svg-export.txt). It uses a small grid to keep
the expected output easy to inspect. The first run is a standalone baseline.
Only compare builds that use the same input PNG.

Run `blood bench -k bench_export --samples 31` to measure [grid encoding](../lib/export_bench.blood)
without file I/O. Each case reuses an 80 × 23 RGB half-block grid sampled
from the image benchmarks' 640 × 360 gradient. Compare each format across
builds. The result includes the full HTML or SVG document, or rasterisation
and compression of the PNG or TGA.
