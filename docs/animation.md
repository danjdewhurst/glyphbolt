# Animating text

[Build Glyphbolt](../README.md#get-started) first. Run the examples from the repository root.

```sh
./gbolt animate Glyphbolt --width 9 --gradient '#00cfff,#ff8040'
./gbolt banner Glyphbolt --width 39 | ./glyphbolt animate --effect slide --frames 36 --fps 24 --seed 7
```

Use one text argument, a pipe or `--input FILE`. Pass `--` before a literal starting with a dash. The [text options](cli.md) control wrapping, tabs, anchors, filters, input colours and ASCII output. A wide glyph moves as a unit and disappears if it crosses an edge.

To adjust one of the 37 built-in effects, see [built-in effect settings](#built-in-effect-settings). To define your own motion and colours, use a [local effect plugin](#local-effect-plugins). To browse previews, try the [interactive picker](#interactive-picker) with `./gbolt animate --picker`.

## Choosing an effect

Run `./gbolt animate --list-effects` on its own for one name per line on stdout. It never reads stdin. Pass a name or an ordered list to `--effect`. Every effect starts blank and finishes on the original layout. With `--frames 1` you get the finished text immediately. The table describes the defaults.

| Name | Motion | What the seed changes |
| --- | --- | --- |
| `wipe` (default) | Reveal text from left to right. | Character timing |
| `slide` | Move whole rows in from either side. | Row direction and delay |
| `expand` | Spread characters from the centre of the text to their final positions. | Fixed geometry |
| `middleout` | Open a line from the centre, then fan the rows apart. A single row opens in place. | Fixed geometry |
| `scattered` | Bring characters home from across the canvas. | Starting positions and delays |
| `rain` | Drop vertical strokes down each column. Turn them into letters as they land. | Column timing |
| `pour` | Send characters along arcs from one point above the text. Fill rows from the bottom up, reversing direction at each turn. | Starting point and direction |
| `randomsequence` | Reveal characters in place in shuffled order. | Reveal order |
| `colorshift` | Open diagonal bands of letters and cycle their colours through a rainbow. | Starting hue |
| `highlight` | Pass a narrow gold glint over dimmed lettering. | Direction |
| `sweep` | Trace the text with a blue band of plus signs. Follow it with a warm band that reveals the letters. | Direction |
| `waves` | Raise a blue waterline with moving turquoise crests. | Direction of travel |
| `beams` | Cross the text with cyan and amber beams. Leave glowing letters behind them. | Starting edges |
| `laseretch` | Trace letters in reading order with a red laser and a bright tip. | Angle of the beam above the text |
| `spotlights` | Move two pools of light across the text and widen them until they meet. | Which side the warm light starts on |
| `synthgrid` | Draw a neon grid, light up tiles and retract the grid. | Tile colours and timing |
| `binarypath` | Send strings of warm binary digits back and forth over the rows. Reveal letters behind each string. | Starting edge, bits and timing |
| `decrypt` | Change violet punctuation to blue hex digits, then restore letters one by one. | Symbols and reveal order |
| `errorcorrect` | Tint one glyph red in each group of three. On single-column letters, change `?` to `!`, then a green `+` and the original letter. | Error positions |
| `matrix` | Drop green trails of hex digits down the columns and leave the text behind. | Symbols, timing and trail lengths |
| `print` | Type each line at a warm amber cursor. Feed the paper up for the next line. | Typing speed |
| `unstable` | Shake the letters, scatter them in a flash of orange and pull them back into place. | Vibration, directions and sparks |
| `vhstape` | Roll two bands of static down the picture. Shift the affected rows sideways and tint them cyan or pink. | Offset, direction and static |
| `blackhole` | Spiral the letters into a single bright point, then throw them back into place. | Angle, direction and timing |
| `bouncyballs` | Drop coloured balls and let them rebound twice, losing height with each bounce. | Colour and launch time |
| `bubbles` | Float groups of letters up in blue bubbles. Pop the bubbles and send the letters home. | Sway, rotation and timing |
| `crumble` | Break up the text from one edge. Let the fragments fall into a pile, then rebuild the text from the opposite edge. | Edge, drift and timing |
| `orbittingvolley` | Fire letters in groups of up to four from launchers that circle the text. | Starting angle and direction |
| `rings` | Arrange letters on up to three rings. Spin adjacent rings in opposite directions and release the inner letters first. | Starting angles and directions |
| `swarm` | Follow groups of blinking fireflies around a figure eight. Let them peel off one by one to form the text. | Paths and flashes |
| `overflow` | Feed rows in from the bottom and scroll them past the top until the text stops in place. | Number of passes |
| `slice` | Cut the text diagonally. Bring the halves together from opposite edges along a bright seam. | Slope and which side moves first |
| `spray` | Spray droplets from a single nozzle. They fan out along curves and turn into letters. | Nozzle, paths, colours and launch times |
| `burn` | Send tongues of gold and orange flame up the text. Reveal the letters as the embers cool. | Ignition times and direction on a single line |
| `fireworks` | Launch groups of up to twelve letters. Burst into coloured stars and fall into place. | Timing, positions, colours and angles |
| `smoke` | Lift the letters into curling grey wisps and let them settle again. | Wind, lift and timing |
| `thunderstorm` | Drive rain across the canvas. Flash forked lightning over the emerging text. | Wind, rain, strikes and reveal order |

Give falling characters room to move with `--height` and `--text-anchor s`.
In `rain`, columns joined by a wide character fall together. A coloured space
keeps its background and stays blank as it falls.

Use `--colour rgb` for a colour preview in a pipe. In plain text, `colorshift`
shows the opening bands and holds the text while the colours change.
The other lighting effects use moving edges, patches of letters or ASCII
marks. These marks never replace painted spaces or two-column glyphs.
Lighting changes foregrounds temporarily and keeps painted backgrounds.

`beams`, `laseretch` and `synthgrid` can draw in the gaps between letters.
The canvas clips the grid border. On a single row, only the vertical beam
crosses the text. Give the laser room above the letters with `--height` and
`--text-anchor s`. With no room above, the bright tip still moves.

```sh
./gbolt animate Glyphbolt --width 9 --effect highlight --frames 31 --snapshot 15 --colour rgb
./gbolt animate --input benchmarks/banner.txt --width 40 --effect colorshift,sweep,waves \
    --frames 45 --fps 24 --seed 7 --colour rgb
./gbolt animate --input benchmarks/banner.txt --width 40 --height 9 --text-anchor s \
    --effect beams,laseretch,spotlights,synthgrid --frames 45 --snapshot 67 --seed 7 --colour rgb
```

The last command captures frame 22 of `laseretch`. Omit `--snapshot 67` to
play all four effects. To [save the full sequence](animation-encoding.md),
replace `--snapshot 67` with `--format webp --output lights.webp`.

`binarypath` turns at the outermost letters. Each group of up to three rows
has its own path. Give `matrix` room to fall above the letters. Both can
draw through gaps. The code effects use printable ASCII marks and keep
two-column glyphs and painted spaces intact. They are visual treatments
only. `decrypt` and `errorcorrect` leave the input data unchanged.
If `errorcorrect` selects a wide glyph, the colour changes but the glyph
stays intact. A selected space has no visible error mark.

```sh
./gbolt animate --input benchmarks/banner.txt --width 40 --height 10 --text-anchor s \
    --effect binarypath,matrix --frames 45 --seed 7 --colour rgb
./gbolt animate Glyphbolt --width 9 --effect decrypt,errorcorrect --frames 31 --seed 7 --snapshot 43 --no-colour
```

The second command shows frame 12 of `errorcorrect`. Short runs can skip
some of the symbols between the blank and finished frames.

`print` starts at the bottom line of the text and keeps empty lines when
the paper moves. `unstable` reflects letters at the canvas edges. Letters
can overlap until they settle. In `vhstape`, shifted rows can run off the
edges. On one line the static travels across the text. All three effects
keep wide glyphs whole and move painted backgrounds with the letters.

```sh
printf 'Glyph\nbolt' | ./gbolt animate --effect print --frames 31 --seed 7 --width 5 --no-colour
./gbolt animate --input benchmarks/banner.txt --width 40 --height 9 --text-anchor c \
    --effect unstable,vhstape --frames 31 --seed 7 --snapshot 37 --colour rgb
```

The second command captures frame 6 of `vhstape`. Omit `--snapshot 37`
to watch the letters scatter before the static starts.

Give `bouncyballs` and `bubbles` room above the text. On a single row,
the balls bounce sideways and the bubbles sway along the line. Give
`crumble` room below the text. In `blackhole`, letters can cover one
another as the spiral closes. A wide glyph always moves as one unit.
Use at least 30 frames to see the individual impacts and turns. At the
default 30 frames, the spiral meets at the centre on frame 18.

```sh
./gbolt animate Glyphbolt --width 15 --height 7 --text-anchor s --effect bouncyballs,bubbles \
    --seed 7 --frames 45 --colour rgb
./gbolt animate --input benchmarks/banner.txt --width 40 --height 9 --text-anchor c \
    --effect blackhole,crumble --seed 7 --frames 31 --snapshot 15 --no-colour
```

The second command shows the middle of the spiral. Change the snapshot
to 46 for the same point in `crumble`.

Use a centred banner to see the paths in `orbittingvolley`, `rings` and
`swarm`. On a single row the movement flattens to a line. Letters can
cover one another in flight. The launchers, ring leaders and fireflies
use ASCII marks on single-column letters.

```sh
./gbolt animate --input benchmarks/banner.txt --width 40 --height 9 --text-anchor c \
    --effect orbittingvolley,rings,swarm --frames 31 --seed 7 --snapshot 46 --colour rgb
```

This captures the rings at frame 15. Use `--snapshot 15` for the volley
or `--snapshot 77` for the swarm. Omit `--snapshot` to play all three.

Use several rows to see `overflow` roll the text upwards. On a single
row the letters wrap from left to right as the line scrolls left. A wide
glyph that straddles an edge disappears until both columns fit. In
`slice`, a single column enters from the top and bottom. In `spray`,
letters can briefly cover one another near the nozzle.

```sh
printf 'Glyph\nbolt' | ./gbolt animate --width 9 --height 5 --text-anchor s \
    --effect overflow --frames 45 --seed 7 --no-colour
./gbolt animate --input benchmarks/banner.txt --width 40 --height 9 --text-anchor c \
    --effect slice,spray --frames 31 --seed 7 --snapshot 46 --colour rgb
```

The second command captures frame 15 of `spray`. Use `--snapshot 15`
to see the two halves of `slice` before they meet.

Give `fireworks`, `smoke` and `thunderstorm` room above the text.
On a single row, rockets and smoke move sideways and lightning appears
as a plus sign. The storm draws rain through gaps near the letters.
Rain can cross an unrevealed column without exposing its text or background.
A lightning flash can light the text ahead of its reveal. There are three
brief flashes. The rain thins over very large areas.
`burn` colours and marks the letters themselves. On one line it burns
like a fuse.

```sh
./gbolt animate --input benchmarks/banner.txt --effect burn,fireworks,smoke \
    --width 40 --height 9 --text-anchor s --seed 7 --frames 45 --colour rgb
./gbolt animate 'Storm front' --effect thunderstorm --width 24 --height 8 \
    --text-anchor s --seed 7 --frames 31 --snapshot 15 --no-colour
```

The second command shows a single lightning strike. Omit `--snapshot 15`
to play the whole storm.

This loop previews the middle frame of each effect on the same banner.

```sh
./gbolt animate --list-effects | while read -r effect; do
    printf '%s\n' "$effect"
    ./gbolt animate --input benchmarks/banner.txt --effect "$effect" \
        --width 40 --height 9 --text-anchor s --frames 31 --snapshot 15 --seed 7 --no-colour
done
```

Use `--effect random` to choose one effect for the entire run. The seed controls the choice and any randomness in that effect. `--include` starts from a subset of the catalogue (default all). `--exclude` then removes names (default none). Use comma-separated names without spaces, up to 512 bytes per list. Order and duplicates have no effect. Unknown names, empty entries or an empty result give exit 2 and `invalid_arguments` with `--json-errors`.

```sh
./gbolt animate Glyphbolt --width 24 --height 6 --text-anchor s --effect random --include rain,pour --seed 7 --frames 31 --snapshot 15 --no-colour
```

This selects `rain`. A fixed inclusion list keeps the same candidates when the catalogue grows. A seed alone or an exclusion list alone can then select a different effect. Use the explicit name to reproduce a choice. `randomsequence` is a named effect. `random` is a selector and cannot appear in either list.

## Built-in effect settings

Choose **one explicit name** and add `--help` to see its generated flag,
range, default and example. Help needs no text or terminal. Bash and Zsh
[completions](cli.md) offer the flag after you select the effect.

```sh
./gbolt animate --effect waves --help
./glyphbolt animate --input benchmarks/banner.txt --width 40 --height 9 --text-anchor s \
    --effect waves --fx-cycles 4 --frames 31 --snapshot 12 --seed 7 --colour rgb
./gbolt animate Glyphbolt --fx-trail 2 --effect matrix --width 9 --height 5 \
    --text-anchor s --frames 25 --seed 7 --colour rgb
```

The second command doubles the usual two wave cycles. The third plays
short trails of two digits. A setting can come before or after `--effect`.
Use one to five decimal digits. A setting applies on every pass through
`--loops` and to [recorded frames](recordings.md).

Omit `--fx-` flags with the implicit default, `--picker`, `random` and effect
lists. To change the default wipe, specify `--effect wipe` explicitly.
A [plugin](#local-effect-plugins) defines its own flags instead. An
unknown flag, a repeated flag or a value outside the built-in range
gives exit 2 and `invalid_arguments` with `--json-errors`.

| Effect | Flag | Range | Default | What it changes |
| --- | --- | ---: | ---: | --- |
| `wipe` | `--fx-fade` | 1–100 | 25 | Percent of the run spent fading in each column. |
| `slide` | `--fx-stagger` | 0–95 | 20 | Maximum delay per row as a percent of the run. |
| `expand`, `middleout` | `--fx-origin` | 0–100 | 50 | Horizontal origin in percent from the left of the text. |
| `scattered` | `--fx-stagger` | 0–95 | 25 | Maximum delay per glyph as a percent of the run. |
| `rain`, `pour` | `--fx-fall` | 0–100 | 0 | Percent of the run spent falling. 0 uses automatic timing. |
| `randomsequence` | `--fx-batch` | 1–64 | 1 | Shuffled glyphs to reveal together. |
| `colorshift` | `--fx-band` | 0–128 | 0 | Columns per rainbow cycle. 0 fits the text. |
| `highlight` | `--fx-width` | 1–30 | 6 | Half-width of the bright core in percent of its path. |
| `sweep` | `--fx-trace` | 4–60 | 24 | Percent of the run spent tracing each glyph. |
| `waves` | `--fx-cycles` | 1–12 | 2 | Wave cycles during the rise. |
| `beams` | `--fx-crossing` | 10–100 | 80 | Percent of the run the beams take to cross the text. |
| `laseretch` | `--fx-slope` | 0–8 | 1 | Laser offset in columns per row above the tip. |
| `spotlights` | `--fx-radius` | 1–80 | 16 | Initial radius in percent of text size, at least 1.3 columns. |
| `synthgrid` | `--fx-divisions` | 0–32 | 0 | Target tiles across the text. 0 fits the text. |
| `binarypath`, `matrix` | `--fx-trail` | 0–32 | 0 | Digits per moving trail. 0 sets the length automatically. |
| `decrypt` | `--fx-interval` | 1–256 | 32 | Thousandths of the run between symbol changes. |
| `errorcorrect` | `--fx-group` | 1–64 | 3 | Glyphs per group with one error. |
| `print` | `--fx-typing` | 0–100 | 0 | Percent of the run spent typing. 0 uses seeded timing. |
| `unstable` | `--fx-burst` | 0–300 | 100 | Burst radius as a percent of the normal radius. |
| `vhstape` | `--fx-rolls` | 1–8 | 2 | Passes of the static band. |
| `blackhole` | `--fx-arms` | 1–12 | 3 | Spiral arms drawing glyphs into the centre. |
| `bouncyballs` | `--fx-rebound` | 0–180 | 100 | Bounce heights as a percent of the normal heights. |
| `bubbles` | `--fx-group` | 1–16 | 6 | Maximum glyphs per bubble. |
| `crumble` | `--fx-drift` | 0–32 | 3 | Maximum sideways drift in columns. |
| `orbittingvolley` | `--fx-launchers` | 1–4 | 4 | Orbiting launchers firing together. |
| `rings` | `--fx-rings` | 1–3 | 3 | Maximum number of counter-rotating rings. |
| `swarm` | `--fx-wingbeats` | 1–32 | 6 | Wing beats per full run while in flight. |
| `overflow` | `--fx-laps` | 0–12 | 0 | Full scrolls before settling. 0 uses a seeded count. |
| `slice` | `--fx-delay` | 0–16 | 11 | Delay between halves as a percent of the run. |
| `spray` | `--fx-side` | 0–4 | 0 | Nozzle edge. 0 seeded, 1 left, 2 right, 3 top, 4 bottom. |
| `burn` | `--fx-spread` | 1–47 | 47 | Percent of the run for the flame front to cross the text. |
| `fireworks` | `--fx-stars` | 1–48 | 12 | Maximum stars in each shell. |
| `smoke` | `--fx-wind` | 0–48 | 4 | Crosswind displacement in columns before curling. |
| `thunderstorm` | `--fx-spacing` | 4–128 | 14 | Minimum cells between raindrops along a diagonal. |

Short runs can skip intermediate states. Percentages use whole frame
intervals for motion tracks. A fall lasts at least two intervals when
available. The laser needs space above the text, and the grid leaves at
least three columns per tile. Small layouts can hide differences. With
one or two frames only the shared endpoints are visible.

## Sequences and loops

Give `--effect` a comma-separated list of up to 512 bytes. Each effect starts
from the same text, layout, gradient and seed. Repeated names play again.
Use `--loops N` for N complete passes through the list, including the first.
The default is one pass. `--effect random` makes one choice for the entire run,
including repeats. Use it on its own, outside a sequence.

```sh
./gbolt animate --input benchmarks/banner.txt --width 40 --height 9 --text-anchor s \
    --effect rain,pour --frames 31 --loops 2 --fps 16 --seed 7
```

This plays 124 frames on one canvas. Add `--snapshot 108` to select frame
15 of the second pour. Every effect uses 31 frames. The second pass begins
at frame 62. A hold or a suppressed newline applies only at the end.

## Local effect plugins

Pass `--plugin FILE` to select one custom effect. Use `--help` with the
file to list its generated flags, defaults and valid ranges. This checks
the file without reading the text or starting playback.

```sh
./gbolt animate --plugin examples/arc.effect --help
./glyphbolt animate Glyphbolt --plugin examples/arc.effect \
    --fx-drift 4 --fx-rise 6 --fx-glow '#38dbe0' --width 17 --height 6 \
    --text-anchor s --frames 31 --seed 7 --snapshot 15 --colour rgb
```

The [example](../examples/arc.effect) lifts each letter along a curve.
The rightmost letter starts first. Change `--fx-spread` to `0` to move
the word as a unit. Remove `--snapshot 15` for the full animation.

```text
effect arc
number drift 8 0 40
number rise 9 0 24
number spread 48 0 95
colour glow #ffac42
offset -$drift 0
bend 0 -$rise
stagger reverse $spread
ease smooth
tint $glow
```

Write one instruction per line. Start with `effect NAME`. Pick a name
other than `random` or a built-in effect. Effect and setting names start
with a lowercase ASCII letter. Use up to 24 lowercase letters or digits
with optional single hyphens between words.

- Declare up to eight settings before use. Each `number NAME DEFAULT MIN MAX`
  or `colour NAME #RRGGBB` generates a `--fx-NAME VALUE` flag. Use each
  declared name at least once as `$NAME` in place of a number or colour.
  You can reuse a setting. Its entire range must fit every use.
- Use unsigned decimal numbers of up to five digits from 0 to 16384.
  For `offset` and `bend` you can prefix a number or reference with `-`.
  Quote hex colours in the shell.
- Choose at least one of the following instructions besides `ease`.
  Each instruction can appear once. Coordinates use display columns and
  rows relative to the glyph’s final position. Positive Y points down.

| Instruction | Behaviour | Default |
| --- | --- | --- |
| `offset X Y` | Start X columns and Y rows from the destination. | `0 0` |
| `scatter X Y` | Add a seeded displacement of up to X columns and Y rows in either direction per glyph. | `0 0` |
| `bend X Y` | Use a quadratic Bézier curve with this control point. | Straight line |
| `stagger ORDER N` | Delay starts by up to N percent of a pass (0–95). Use `columns` from the left, `reverse` from the right, `rows` from the top or seeded `random`. | Start together |
| `ease NAME` | Choose `linear`, `in-quad`, `out-quad`, `in-out-quad` or `smooth` for motion. | `linear` |
| `tint #RRGGBB` | Fade the foreground linearly from this colour to the original style or gradient. Backgrounds stay attached. | No tint |

Stagger uses the leading column or row of each glyph within the text bounds.
A delayed glyph stays hidden until its start. All glyphs finish together.
Give them room to travel with `--width`, `--height` and `--text-anchor`.
Plain output shows movement and stagger. Use colour to see the tint.
Only `scatter` and `stagger random` use the seed.

For a seeded effect on a single row, try [skitter](../examples/skitter.effect).
Change `--seed` to vary the order and starting positions.

```sh
./gbolt animate Glyphbolt --plugin examples/skitter.effect --fx-reach 5 \
    --width 19 --height 1 --text-anchor n --seed 7 --frames 31 --snapshot 12 --colour rgb
```

Use a regular local file up to 8192 bytes. The path accepts up to 4096
bytes without controls. The last path component cannot be a symbolic link. Use printable ASCII, spaces between
words, LF or CRLF line endings and up to 160 bytes per line. Blank lines
and lines starting with `#` after optional spaces are ignored. Glyphbolt
reads only the file you name. It never searches for plugins or executes
code from them. Shell completions suggest file paths. Use the file’s help
to discover its settings.

Plugins support `--loops`, snapshots, [exports](exports.md), [GIF and WebP](animation-encoding.md),
streams and terminal playback. The picker, lists and random selection use the built-in
catalogue. Omit `--effect`, `--picker`, `--list-effects`, `--include` and
`--exclude` with `--plugin`. A run uses one plugin file.

With `--json-errors`, invalid plugin data or undeclared settings give
`invalid_plugin` and exit 2. The `line` field counts from one. Zero means
the error has no source line. Invalid option combinations and duplicate
flags give `invalid_arguments` and exit 2. File access errors give
`plugin_error` and exit 1.

## Interactive picker

Run the first command in a POSIX terminal that supports ANSI controls.
The second command prints the same starting frame without a terminal.

```sh
./gbolt animate --picker --input benchmarks/banner.txt --effect thunderstorm \
    --width 40 --height 9 --text-anchor s --frames 31 --seed 7 --colour rgb
./glyphbolt animate --input benchmarks/banner.txt --effect thunderstorm \
    --width 40 --height 9 --text-anchor s --frames 31 --seed 7 --colour rgb --snapshot 15
```

Only `--picker` reads keys. It requires a terminal on **both** stdin and
stdout. Use a literal argument or `--input FILE` for the artwork. With
neither, the sample is `Glyphbolt`. Start with one named effect (default
`wipe`). The picker opens on the middle frame, counting from zero.
For an even frame count it chooses the later of the two middle frames.

| Key | Action |
| --- | --- |
| Up / Down | Browse effects in catalogue order. The ends wrap around. |
| Left / Right | Pause and step one frame. Stop at either end. |
| Home / End | Jump to the first or last frame. |
| Space | Play to the end at `--fps` or pause. From the last frame, replay from the start. |
| E | Edit a single line. Enter applies it. Esc discards the edit. |
| Enter | Leave the alternate screen and print the selected frame on stdout. |
| Q / Esc | Quit without printing a frame. Ctrl+C also cancels during an edit. |

The editor accepts up to 1024 bytes of plain UTF-8. Use Left, Right,
Home and End to move, Backspace or Delete to remove a whole grapheme
and Ctrl+U to clear the line. A bracketed paste must also fit on one line.
For longer, multiline or ANSI input, E opens an empty replacement line.
The original stays visible until you apply a valid edit. The file is never
changed. Input encoding and control tables apply only when loading text.

Allow at least 40 columns and 8 rows, including five rows for controls.
The example needs 14 rows. With automatic width and the default anchors,
the picker trims unused columns on the right. Give explicit dimensions,
colour mode and seed for repeatable snapshots. Resizing preserves the
canvas and pauses playback. If it no longer fits, enlarge the window or
quit. You can step through a large run even when its [playback limits](#limits)
prevent playing it all at once.

The picker uses raw keyboard input. If output is blocked, Ctrl+C interrupts
the process with SIGINT to restore keyboard input before the screen.
Ctrl+Z has no binding in this mode.
A suspend signal (`SIGTSTP`) restores the terminal. On `SIGCONT`, the
picker redraws the paused preview and any unfinished edit.

For a sequence, random choice, `--fx-` flag, `--loops`, `--continuous`, `--alternate-screen`,
`--hold-ms`, `--snapshot` or a file export, omit `--picker`. Scripts can
choose the text, effect, dimensions and frame directly as shown above.

## Snapshots and streams

To [save the whole animation](animation-encoding.md), run `./gbolt animate Bolt --width 8 --frames 12 --format gif --output bolt.gif`. Use `--format webp` for lossless colour and partial transparency. Add `--plays 0` for a file that loops forever.

To save [all frames and their timing](recordings.md), use `--record FILE` on a finite run. This works with built-in effects and plugins. Try `./gbolt replay examples/bolt.gbr --snapshot 13 --colour rgb` to inspect one saved frame.

To [export a single frame](exports.md), add `--format` to a snapshot command.
For example, `./gbolt animate Bolt --effect expand --snapshot 15 --width 8 --format svg` writes an SVG to stdout. Omit `--no-newline` with an explicit format.

Frame indices start at zero. The default is 30 frames per effect at 30 fps with seed 0. Choose 1–1,000,000 frames across all effects and passes, 1–1,000 fps and an unsigned 64-bit seed. This command prints `Glyph` and a newline, without waiting for the other frames.

```sh
./glyphbolt animate Glyphbolt --width 9 --frames 9 --seed 7 --snapshot 4 --no-colour
```

Redirected output and `TERM=dumb` get all requested frames without pacing or cursor movement. Each frame occupies the same number of rows. Colour defaults to plain text. Use `--no-newline` to omit only the last newline. Use `--output FILE` with `--snapshot` to [save a single frame safely](cli.md). To reproduce a stream, fix the dimensions, effect, frame count, seed and colour mode.

```sh
./gbolt animate --input benchmarks/banner.txt --width 40 --frames 12 --seed 7 --effect slide --no-colour | cmp - benchmarks/animation.txt
```

## Terminal playback

On an ANSI terminal, frames replace each other inline. Use `--alternate-screen` to return to the previous screen on exit. Use `--hold-ms 500` to keep the final frame for an extra half second. The maximum hold is 60,000 ms. Use `--continuous` to repeat the list until interrupted, with 30 frames per effect. Omit `--frames`, `--loops` and `--hold-ms` with `--continuous`. These playback controls require a terminal on stdout and cannot be combined with a snapshot.

Without `--picker`, the player uses a monotonic clock and never reads keys or changes input mode. Ctrl+C interrupts playback. In a shell with job control, Ctrl+Z pauses playback. Use `fg` to resume below the shell prompt.

The player allows up to 60 seconds to write each frame. After a long stall it resumes at the selected rate. If you paused output with Ctrl+S, press Ctrl+Q before interrupting. Glyphbolt restores the cursor, colours and screen on exit while the terminal accepts output. A disconnected terminal, a write timeout or an interruption while output is blocked can prevent restoration.

The layout stays fixed. If the canvas no longer fits after a resize, playback stops with a layout error. `--ignore-terminal` changes layout sizing. The player still checks that each frame fits.

## Colour

`--fade-background '#102030'` gives the colour beneath a fade. It defaults to black. Use `--fg` and `--bg` to paint the text itself. Without a foreground, fades assume white and return to the terminal default when complete.

`--gradient` replaces foregrounds with 2–64 evenly spaced, comma-separated `#RRGGBB` stops. Quote the list. Choose 2–65,536 levels with `--gradient-steps` (default 256). Set `--gradient-direction` to `horizontal` (default), `vertical`, `diagonal` or `reverse-diagonal`. The gradient spans the logical canvas. Each character keeps its colour as it moves.

## Limits

The [grid limits](cli.md) apply. Supply visible text. An animation holds at most 65,536 nonblank or styled glyphs of up to 256 bytes each. A finite run allows 134,217,728 cells including viewport margins and 134,217,728 decoded input bytes, each counted across all frames. Continuous playback applies these limits to one pass. A snapshot counts once. Use fewer frames or smaller dimensions if a run exceeds the budget. `--json-errors` reports an `animation_error` on stderr for invalid animation data or excess work.

## Blood library

Use `grid.animate_effect(.Slide, 7, frames: 36, fps: 24)?` for the same seeded effect without terminal I/O. Iterate `glyphbolt.TEXT_EFFECTS` and call `effect.name()` for the CLI names. `glyphbolt.TextEffect.random(7, [.Rain, .Pour], [.Pour])` returns `.Some(.Rain)`. The two lists are optional. An empty inclusion list permits all names. An empty result returns `.None`. Pass the selected effect and the same seed to `animate_effect` to match the CLI.

The effects from `.ColorShift` through `.Thunderstorm` sample the requested
frame directly. They create no scene keys or motion callbacks. For the
moving effects, `movie.position(id, frame)?` includes the movement even
when another glyph covers the sprite. Calling `movie.track` replaces
the effect on that sprite. Adding a sprite leaves the original groups
and their timing intact.

Update exhaustive matches on `TextEffect` for each new group. The
`TEXT_EFFECTS` array now has 37 entries. Use an explicit inclusion list
to keep the same seeded choices.

| Catalogue length | Cases added |
| --- | --- |
| 23 | `.BinaryPath`, `.Decrypt`, `.ErrorCorrect`, `.Matrix`, `.Print`, `.Unstable`, `.VhsTape` |
| 30 | `.BlackHole`, `.BouncyBalls`, `.Bubbles`, `.Crumble`, `.OrbittingVolley`, `.Rings`, `.Swarm` |
| 37 | `.Overflow`, `.Slice`, `.Spray`, `.Burn`, `.Fireworks`, `.Smoke`, `.Thunderstorm` |

To reuse one canvas, call `grid.animate_sequence([.Rain, .Pour], 7, 2, frames: 31, fps: 16)?`. The second argument is the seed and the third is the total number of passes. The result is a `TextSequence` with `frame_count()`, `sprite_count()` and `extent()`. Use `sequence.frame(108)?` to seek directly. This replaces motion tracks as needed. The result owns its grid and uses the clock of the full sequence.

Call `effect.setting()` to read a `BuiltinSetting` with `name`, `minimum`,
`maximum`, `initial` and `description`. Pass an `EffectOverride` without the
CLI prefix to `effect.configure`. It returns `.None` for an unknown name
or invalid value. The resulting `ConfiguredEffect` binds the value to that
effect. Pass it to `grid.animate_configured` for a seekable `TextSequence`.

```blood
let effect = glyphbolt.TextEffect.Waves
let .Some(waves) = effect.configure(.{ name: "cycles", value: "4" }) else { return }
let grid = glyphbolt.layout("Glyphbolt", width: 9)?
let seq = grid.animate_configured(waves, 7, 2, frames: 31)?
assert seq.frame(43)?.grid.to_text(.Truecolour) == seq.frame(12)?.grid.to_text(.Truecolour)
```

To run a [custom effect](#local-effect-plugins), pass the source text
directly to `EffectPlugin.parse`. The optional second argument supplies
overrides by name without the CLI prefix. Use `plugin.name()` and
`plugin.settings()` to inspect the validated declarations. Each setting
has a `name`, an `initial` value and a numeric `range` or `.None` for RGB.
A `PluginError` reports `kind` and `line`. The resulting `TextSequence`
can seek directly into any pass. Blood string literals use `$$` for one
dollar sign.

```blood
let source = "effect hop\nnumber rise 2 0 10\nbend 0 -$$rise"
let plugin = glyphbolt.EffectPlugin.parse(source, [.{ name: "rise", value: "4" }])?
let grid = glyphbolt.layout("A", width: 9, height: 4, text_anchor: .SW)?
let seq = grid.animate_plugin(plugin, 7, 2, frames: 5)?
assert seq.frame(7)?.grid.to_text(.Plain) == "\nA\n\n\n"
```

Call `grid.animate(frames: 36)?` to start from the original glyphs in reading order. You can also build a scene from scratch.

```blood
let movie = glyphbolt.Animation.new(12, 3, frames: 11, fps: 10)?
let id = movie.add(.{ at: .{ x: 0, y: 1 }, text: "*" })?
movie.track(id, .{
    path: [.{ frame: 10, to: .{ x: 10, y: 1 }, curve: .Quadratic(.{ x: 5, y: -1 }), ease: .Smooth }],
    scenes: [.{ frame: 0, text: ".", opacity: 0 }, .{ frame: 10, ease: .Linear }],
})?
movie.seek_us(500_000)
assert movie.cursor() == 5
assert movie.frame(5)?.grid.to_text(.Plain) == "     .\n\n\n"
```

- [Tracks](../lib/animation.blood) replace a sprite’s motion and appearance atomically. Use increasing frame indices within each list. Later sprites cover earlier ones. A collision with either column of a wide glyph removes the whole glyph.
- [Waypoints](../lib/animation_motion.blood) use absolute display columns and rows. Set a starting point and delay if needed. Each segment can be straight, quadratic or cubic. Easing options are `.Linear`, `.Hold`, `.InQuad`, `.OutQuad`, `.InOutQuad` and `.Smooth`.
- [Scene keys](../lib/animation_colour.blood) change the symbol at their frame. Easing applies to colour and opacity on approach. An omitted style or empty symbol restores the original. Opacity zero hides the glyph in every output mode.
- [Frames](../lib/animation_frames.blood) own their grids. Iterate with `movie.next()` or `for frame in movie`. Read the index, `time_us` and `duration_us` on each frame. `seek(index)?` and `seek_us(elapsed)` set the next frame. `frame(index)?` samples directly without moving the clock.
- Use `movie.next_with { event => events.push(event) }` to collect path starts, waypoint arrivals, path ends and scene starts and ends in sprite order. A scene ends on its last displayed frame. Skipped frames and direct snapshots never emit callbacks.

Motion and control points are limited to ±65,536. All tracks together can use 196,608 waypoints and scene keys. Sprite and scene text share 4 MiB.
