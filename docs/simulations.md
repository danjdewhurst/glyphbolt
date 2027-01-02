# Fire and the dripping BLOOD banner

[Build Glyphbolt](../README.md#get-started) first. Run these examples from the repository root. Both simulations generate their own artwork. They need no text, image or font file.

```sh
./gbolt simulate fire --seed 7 --intensity 70 --frames 180 --fps 30
./glyphbolt simulate drip --seed 7 --frames 120 --fps 24
```

## Reproduce a frame

Choose a width in columns, a height in rows and an unsigned 64-bit seed. The default seed is 0. Each simulation starts at frame 0. The default run has 30 frames at 30 fps. Changing the rate changes the time between frames, with the same picture at each index.

```sh
./gbolt simulate fire --width 80 --height 24 --seed 7 --snapshot 15 --colour rgb
./gbolt simulate drip --width 40 --height 12 --seed 7 --snapshot 15 --ascii --no-colour
```

Use `--frames N` for 1 to 1,000,000 frames and `--fps N` for 1 to 1,000 fps. A snapshot index must be smaller than the frame count. For example, to save frame 120, request at least 121 frames.

```sh
./gbolt simulate drip --seed 7 --width 80 --height 24 --frames 121 --snapshot 120 --output pool.txt
```

Use `--snapshot` with a [still export format](exports.md) to save the rendered frame. For example, `./gbolt simulate drip --snapshot 15 --width 60 --height 18 --format png --output drip.png` creates a 480 × 288 image.

Use `--output FILE` for a snapshot or a [GIF or WebP animation](animation-encoding.md). To save a full run, omit `--snapshot` and `--interactive`. Use `--format gif` or `--format webp`. Choose a new file or use `--overwrite` to replace a regular file. Without `--format`, saved and redirected artwork defaults to plain text. Use `--colour 16`, `--colour 256` or `--colour rgb` to retain ANSI colours. Add `--ascii` for ASCII drawing characters. See [CLI behaviour](cli.md) for colour detection, file protection and JSON errors.

Pipes and `TERM=dumb` get consecutive frames without cursor controls or delays. Each frame has exactly the requested number of rows. Trailing spaces are omitted. `--no-newline` removes the final line ending only. Compare a stream with a snapshot in a shell.

```sh
./gbolt simulate fire --width 40 --height 12 --seed 7 --frames 16 --ascii --no-colour |
    tail -n 12 | cmp - benchmarks/fire.txt
```

## How the pictures move

**Fire** starts with an established flame. Vents feed heat into the bottom row. A shifting draft moves it up and sideways as it cools. Each temperature selects a character and a background glow. Sparks drift above the hot edges. The heat field uses up to 512 columns and 64 rows, with up to two vertical samples per terminal cell.

Use `--intensity N` to fix the fuel supply from 0 to 100. The default is 70. At 0 the initial field is cold. Cutting the fuel during playback lets existing heat and sparks die away.

**Drip** draws the fixed word BLOOD. A double pulse lifts and brightens the lettering every 30 ticks. Beads stretch, detach and accelerate downwards. Each impact sends two ripples across the surface. The pool rises as drops land. Once it fills, excess liquid flows out of view. Small canvases use a single row of letters and one drop source per letter. Try at least 40 columns and 12 rows for more detail.

## Terminal playback

To save a [terminal recording](recordings.md), use `--record FILE` with a finite run. Omit `--interactive`.

An ANSI terminal plays inline by default. Use `--alternate-screen` to return to the previous screen on exit. Use `--hold-ms N` for up to 60,000 extra milliseconds on the final frame. To keep playing until Ctrl+C, use `--continuous` without `--frames` or `--hold-ms`.

```sh
./gbolt simulate fire --seed 7 --intensity 55 --interactive --continuous --alternate-screen
```

Only `simulate fire --interactive` reads stdin. It requires terminal input and ANSI terminal output. Up and Down change the intensity by 5 within the allowed range. Ctrl+C stops playback. On a shell with job control, Ctrl+Z suspends playback and `fg` resumes it. The player restores the input mode, cursor, colours and alternate screen on exit and suspension. It allows up to 60 seconds to write one frame. Blocked or disconnected output can prevent the terminal from receiving the screen restoration commands.

In interactive mode, typed Ctrl+C and Ctrl+Z signal only Glyphbolt. Run it directly from a job-control shell or use `exec` in a wrapper. A wrapper that waits for Glyphbolt can keep waiting after Ctrl+Z or continue to another command after Ctrl+C.

Unset dimensions follow the output terminal at the next frame after a resize. Each explicit dimension stays fixed. With `--ignore-terminal`, redirected output or a saved file, unset dimensions default to 80 columns and 24 rows. After a resize, inline playback starts below the old picture because the terminal may have rewrapped it. The alternate screen can redraw in place. For reproducible snapshots, specify both dimensions and omit `--interactive`.

## Limits

Allow 1–4,096 columns and 1–16,384 rows, with at most 131,072 cells per frame. Drip needs at least 5 columns and 4 rows. A finite run allows 134,217,728 cells in total. A snapshot counts all steps through its index because the fire evolves one tick at a time. The CLI checks the budget before writing and rechecks the remaining frames after a resize. Playback stops if an explicit dimension no longer fits or the new canvas exceeds a limit.

## Blood library

The caller controls the clock. No file, terminal or timer is required.

```blood
let fire = glyphbolt.Simulation.new(.Fire, 80, 24, seed: 7, fps: 30, intensity: .Some(70))?
for _ in 0..15 { fire.advance() }
let frame = fire.frame()
assert frame.index == 15 && frame.time_us == 500_000
let text = frame.grid.to_text(.Truecolour)
fire.set_intensity(40)?
fire.resize(40, 12)?
fire.advance()

let drip = glyphbolt.Simulation.new(.Drip, 40, 12, seed: 7, ascii: true)?
let plain = drip.frame().grid.to_text(.Plain)
```

`frame()` returns an owned [animation frame](animation.md#blood-library) with a grid, index, timestamp and duration in microseconds. Repeated reads leave the simulation unchanged. `advance()` moves one tick. `resize` preserves the tick and reprojects the current field or redraws the lettering. Rejected changes return a `SimulationError` and leave the previous state intact. The simulation retains no earlier frames. See the [benchmarks](../benchmarks/README.md#simulations-v1) for first-frame and sustained rendering measurements.
