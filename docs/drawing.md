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
