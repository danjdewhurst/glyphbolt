# Drawing on a canvas

[Build Glyphbolt](../README.md#get-started) first. Run the examples from the repository root.

Use `gbolt draw` with one instruction per line. Run `gbolt draw --help` for the complete syntax. Try the [38×11 badge](../examples/bolt.draw) or pipe a script to the CLI.

```sh
./gbolt draw --input examples/bolt.draw --colour rgb
./glyphbolt draw --input examples/bolt.draw --ascii --no-colour | cmp - benchmarks/drawing.txt
printf 'rect 0 0 9 3\ntext 2 1 e Hello\n' | ./gbolt draw
printf 'rect 0 0 9 3\ntext 2 1 e Hello\nshow\nquit\n' | ./gbolt draw --repl
```

```text
┌───────┐
│ Hello │
└───────┘
```

- **Coordinates.** The canvas starts at (0,0) and grows in all directions. X increases to the right and Y downwards. Dimensions count display columns and rows. Use `grow X Y W H` to reserve blank space. Output trims unpainted right margins. The terminal width does not rescale the artwork.
- **Ink.** Use `text X Y DIR TEXT` with any of the eight compass directions, such as `ne` for northeast. `line`, `rect` and `polygon` join matching line segments automatically. Supply a brush to repeat single-column characters along an outline. `fg` and `bg` set colours for future marks. Use a JSON string to preserve spaces or include a row break (`\n`) in a tile. Lines starting with `#` are comments.
- **Fills.** `background TILE` repeats behind the ink from (0,0). `fill X Y TILE` starts the tile at the seed and follows matching ink and style up, down, left and right. Painted spaces differ from untouched cells. Fill stays inside the canvas. Wide characters block it.
- **Copies.** `copy X Y W H DX DY mirror` pastes a left-to-right reflection at (DX,DY). The source must contain whole glyphs and fit inside the current bounds. Copies use a snapshot, so overlap is safe. Unpainted cells leave the destination intact. Use `flip` for top-to-bottom or `rotate-90`, `rotate-180` or `rotate-270` for clockwise rotation. Omit the mode for an unchanged copy.
- **Inspection.** `bounds` and `cell X Y` each write one JSON object to stderr. Bounds include `x`, `y`, `width` and `height`. Cells include `x`, `y`, `text` and `width`. Both halves of a wide glyph report the same text. Outside the canvas, text is null and width is zero. Inspection reports the original characters even with `--ascii`. With `--json-errors`, a failing instruction writes an `invalid_drawing` record with a one-based `line` number. A failed script publishes no artwork.
- **Live input.** Start `gbolt draw --repl` to use the same instructions interactively. `show` prints the current canvas. `quit` or end of input prints any pending changes once. Changing pen colours alone does not repeat a snapshot. With a terminal on stdin and stderr, a prompt follows syntax and coordinate errors. A pipe or `--json-errors` disables prompts and stops at the first error. Use a script without `--repl` for file input or output.
- **Limits.** A session accepts 1 MiB and 65,536 lines. Each grapheme can use up to 256 bytes. The [grid limits](cli.md) apply. Drawing has a budget of 8,388,608 units, including input bytes, stroke lengths, copied areas and the full canvas area per flood fill. `clear` resets artwork and colours and keeps the budget already spent. Live display is limited separately to 8,388,608 cells and 64 MiB of output across all snapshots.

## Timed drawing

Save a [terminal recording](recordings.md) with `--record FILE` and either `--play` or `--step-ms N`. Replay keeps the original drawing dimensions and delays.

Choose one playback mode for a script. Use `--play` to choose when the canvas appears or `--step-ms N` to watch each drawing operation. Omit both for the final drawing alone. Neither mode accepts `--repl`.

```sh
./gbolt draw --play --loops 3 --input examples/radio.draw
./gbolt draw --step-ms 150 --input examples/bolt.draw
printf 'text 0 0 e A\nrefresh 250\ntext 1 0 e B\nrefresh 500\n' | ./gbolt draw --play --loops 2
```

The last example shows `A` for 250 ms and `AB` for 500 ms, twice. Redirect it to get four lines immediately.

```text
A
AB
A
AB
```

- **Refresh.** With `--play`, put `refresh [MS]` after a group of instructions. The delay is 1–60,000 ms and defaults to 100 ms. Two consecutive refreshes show the same canvas twice. A drawing operation after the last refresh adds a final frame of 100 ms. A script without any refresh shows its final drawing once per pass. Other modes validate refresh instructions and skip them.
- **Steps.** With `--step-ms N`, each `grow`, `text`, `line`, `rect`, `polygon`, `fill`, `background`, `copy` and `clear` produces one frame of 1–60,000 ms. Pen changes, inspections, comments and blank lines produce no steps. A script with no drawing operations still shows the initial blank canvas once per pass.
- **Repeats.** `--loops N` plays the prepared frames N times, including the first pass. The default is one. `--frames N` caps the total across all passes and can stop partway through a pass. It never adds frames. Both take 1–1,000,000. There is no continuous mode or loop instruction.
- **Bounds.** All frames share the smallest rectangle that contains every frame in a full pass, including frames beyond the cap. This keeps the origin fixed when the canvas grows left or up. A smaller canvas leaves blank rows and columns around it. Its background stays inside its own bounds. A step or refresh after `clear` erases earlier rows.
- **Output.** An ANSI terminal shows the frames in place. Use `--alternate-screen` to restore the previous screen and `--hold-ms N` to extend the last frame by 0–60,000 ms. Both require an ANSI terminal and exclude `--snapshot`. Pipes, files and `TERM=dumb` get consecutive, unpaced rows in plain text unless you request colour. Use `--no-newline` to omit the final newline from inline or redirected output.

### Checking and saving frames

Use `--snapshot N` with either playback mode to print one frame without timing or cursor movement. Count from zero across all passes. Use `--output FILE` with a snapshot or a still drawing. Both accept [still export formats](exports.md), including PNG and SVG. For [animated GIF or WebP](animation-encoding.md), omit `--snapshot` and use `--format gif` or `--format webp` with `--output FILE`. Redirect stdout to save a stream of text frames. The original [radio mast](../examples/radio.draw) takes 760 ms per pass. Each frame occupies nine rows.

```sh
./gbolt draw --play --input examples/radio.draw --ascii --no-colour | cmp - benchmarks/radio.txt
./gbolt draw --play --input examples/radio.draw --snapshot 2 --ascii --output radio.txt
./gbolt draw --step-ms 150 --input examples/bolt.draw --frames 3 --snapshot 2
./gbolt draw --play --input examples/radio.draw --snapshot 1 --format svg --output radio.svg
```

Glyphbolt validates the whole script, including instructions past the frame cap. For a still file export it replays only the selected prefix to preserve cell styles. Each `cell` or `bounds` query reports once on stderr. The first script error stops execution before any artwork or terminal controls. A saved file stays intact. With `--json-errors`, read each stderr line as JSON. A script error has code `invalid_drawing` and a one-based `line`. Invalid playback options and out-of-range snapshots use `invalid_arguments`.

The shared rectangle must fit the grid limits. The requested run, including repetitions, permits at most 1,000,000 frames, 8,388,608 cells and 64 MiB of encoded artwork. Each frame counts the entire rectangle. These limits also apply when selecting a snapshot. Reduce the drawing or set a smaller `--frames` cap.

GIF and WebP exports redraw the script for each pass. Before encoding, Glyphbolt checks the total of 8,388,608 drawing work units and 64 MiB of source input. Each pass started counts the whole input size. A partial pass counts only the operations needed for its frames. Use `--plays 3` instead of `--loops 3` to repeat the file without drawing it three times.

A terminal too small for the rectangle gives `layout_error` before playback. If it shrinks below that size, playback stops before the next redraw. Ctrl+C restores the cursor, colours and any alternate screen. A closed output pipe ends quietly with status 0. See [exit codes](cli.md) and the [Blood API](library.md#timed-drawings).
