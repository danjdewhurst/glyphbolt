<h1 align="center">Glyphbolt</h1>

<p align="center">A terminal art toolkit for people and AI agents.</p>

<p align="center">
  <a href="#get-started"><strong>Get started</strong></a> ·
  <a href="#examples">Examples</a> ·
  <a href="#documentation">Documentation</a> ·
  <a href="COMPARISON.md">Feature comparison</a> ·
  <a href="ROADMAP.md">Roadmap</a>
</p>

<p align="center">
  <img src=".github/readme/ridge.png" width="100%" alt="A pixelated sunset reflected in a mountain lake, rendered by Glyphbolt in 80 columns of terminal half blocks" />
</p>

The sunset above fits in 80 columns and 20 rows. Glyphbolt uses the foreground and background colours of each half block to draw two pixels per cell. [Try it with your own image](#turn-a-picture-into-terminal-art).

## What you get

- **Banners.** Combine five-row ASCII letters with [Unicode keycaps](docs/banners.md#unicode-banners) or load a FIGlet or TOIlet font.
- **Still images.** Pick ASCII for a plain text file, Braille for fine detail or colour blocks for a landscape.
- **Image animation.** Play a GIF, APNG or animated WebP. Select any frame or run a slideshow of local files.
- **Text animation.** Choose from [thirty-seven effects](docs/animation.md#choosing-an-effect) or define a [custom effect](docs/animation.md#local-effect-plugins). Select by seed, play a sequence or capture one frame.
- **Simulations.** Watch sparks drift above a fire or a pulsing BLOOD banner drip into a rising pool.
- **Scripted drawings.** Draw shapes, fill regions and place text on a grid. Try commands interactively or [play a script](docs/drawing.md#timed-drawing) in timed steps.
- **Mermaid diagrams.** Render flowcharts, sequences and entity relationships from a file, a pipe or a short snippet.
- **Predictable output.** Pipe text in and get clean artwork on stdout. Set the width and colour mode to reproduce a render without a terminal.
- **Tools for agents.** Get structured errors on stderr and save files without an overwrite prompt. Existing files are protected by default.
- **A Blood library.** Use the same renderer in your own program without launching a subprocess.

## Get started

Build from source with [Blood](https://github.com/anomalyco/blood) and a compatible Clang compiler. From the repository root, run these commands.

```sh
blood toolchain install 0.0.30
blood pkg fetch
blood build cli.main --release -o ./glyphbolt
printf 'Glyphbolt\n' | ./glyphbolt banner --width 80 --no-colour
```

```text
 ### #            #    #         #   #
#    #  #  # ###  ###  ###   ##  #  ###
# ## #  #  # #  # #  # #  # #  # #   #
#  # #   ### ###  #  # #  # #  # #   #
 ### ## ###  #    #  # ###   ##  ##  ##
```

Run `./glyphbolt --help` to explore the commands. The examples use `./gbolt`, a symlink to the same executable. Use `./glyphbolt` if your checkout does not support symlinks.

## Agent skill

The [Glyphbolt skill](skills/glyphbolt/SKILL.md) helps agents choose a rendering mode, check legibility and refine the result. Build the CLI first and put `glyphbolt` on your agent’s `PATH`, or run it from the checkout as `./glyphbolt`.

Copy the [glyphbolt folder](skills/glyphbolt) into your agent’s skills directory. For example, you can put the skill in `~/.agents/skills/glyphbolt/SKILL.md`. Start a new session in the checkout and try this prompt using your agent’s skill syntax.

> Use $glyphbolt to turn examples/ridge.png into 60-column ASCII art for a README. Compare two contrast settings and show me the clearer version.

## Examples

### Turn a picture into terminal art

Recreate the sunset with the supplied [Ridge landscape](examples/ridge.png) in a truecolour terminal. Replace the path with your own picture or use [`--url URL`](docs/images.md#http-and-https-input) for a single trusted HTTP or HTTPS image.

```sh
./gbolt image examples/ridge.png --width 80 --symbols half --colour rgb
```

To display the original pixels, try `./gbolt image examples/ridge.png --graphics auto`. It uses [terminal graphics](docs/images.md#terminal-graphics) on a matching Kitty or iTerm2 3.5+ terminal with enough room. A pipe still gets plain characters. On a direct terminal, use `--graphics probe` to [ask the terminal](docs/images.md#interactive-probe) which protocols it supports.

To [compare several images](docs/images.md#image-batches-and-layout), pass the paths in order. Try a two-column grid with filename labels.

```sh
./gbolt image examples/ridge.png tests/images/f.bmp --grid 2 --width 80 --frame --labels --centre-x
```

### Play an animated image

Try the original [Flight animation](examples/flight.png) on a colour terminal. The 32 frames take about 2.7 seconds at the encoded rate. [Playback and snapshots](docs/images.md#playback-and-snapshots) also work with GIF and animated WebP.

```sh
./gbolt image examples/flight.png --play --width 64 --loops 1
./gbolt image examples/flight.png --snapshot 7 --width 36 --colour 256
```

### Colour a banner

Apply a rainbow filter to the built-in font. Each `#` is still a text character you can select and copy.

```sh
./gbolt banner Glyphbolt --width 39 --filter rainbow --colour rgb
```

<img src=".github/readme/banner.png" width="516" alt="Glyphbolt spelled out in rainbow-coloured hash signs" />

### Animate a banner

Pipe a banner into a seeded slide. The 36 frames take 1.5 seconds at 24 fps on a terminal.

```sh
./gbolt banner Glyphbolt --width 39 | ./glyphbolt animate --effect slide --frames 36 --fps 24 --seed 7
```

Try `./gbolt animate Glyphbolt --picker` on an ANSI terminal. In the [interactive picker](docs/animation.md#interactive-picker), use Up and Down to change effects, Left and Right to step through frames and E to edit the text. Enter prints the selected frame. Q cancels.

Run `./gbolt animate --list-effects` to see the names. Try `--effect rain --height 9 --text-anchor s` in place of `--effect slide` to see drops turn into letters. Use `--effect rain,pour --loops 2` to play both effects twice.

Each built-in effect has a [setting](docs/animation.md#built-in-effect-settings). Run `./gbolt animate --effect waves --help` to find its flag and range. Try four cycles in place of the usual two.

```sh
./gbolt animate Glyphbolt --width 9 --effect waves --fx-cycles 4 --frames 48 --seed 7
```

Use `--effect colorshift,highlight` for a moving rainbow followed by a gold glint. Add `--colour rgb` to capture the colours in a pipe.

Try `--effect matrix --height 10 --text-anchor s` to watch falling green digits form the letters. Use the same extra rows with `--effect bouncyballs,bubbles` to see the letters bounce and float.

Give the letters a curved path with the [arc plugin](examples/arc.effect). The first command lists the controls declared in the file. The second sets the height of the jump and captures one frame.

```sh
./gbolt animate --plugin examples/arc.effect --help
./gbolt animate Glyphbolt --plugin examples/arc.effect --fx-rise 6 --width 25 --height 6 --text-anchor s --frames 31 --snapshot 15 --colour rgb
```

### Simulate fire and dripping letters

Play six seconds of fire on a terminal. Capture one frame of the BLOOD banner at a fixed size.

```sh
./gbolt simulate fire --seed 7 --frames 180 --fps 30
./glyphbolt simulate drip --seed 7 --width 80 --height 24 --snapshot 15 --colour rgb
```

Use [`--interactive`](docs/simulations.md#terminal-playback) with fire to adjust the fuel with Up and Down. Use `--intensity 55` for a fixed setting in a script.

### Save and replay terminal frames

Save a [terminal recording](docs/recordings.md) to replay the same frames without the source files. Each recording includes its timing and colours. To try a shuffle, put two recordings in one directory.

```sh
tmp=$(mktemp -d)
./gbolt animate Glyphbolt --width 32 --height 7 --text-anchor s --effect rain --seed 7 --record "$tmp/title.gbr"
./gbolt image examples/flight.png --play --width 32 --frames 8 --record "$tmp/flight.gbr"
./gbolt replay "$tmp/title.gbr" --snapshot 15 --colour rgb
./gbolt replay --shuffle "$tmp" --seed 7
```

### Save a still image

Save the 80-column landscape as a 640 × 320 SVG or a banner as a transparent PNG. Use `--export-formats` for the full list of [output names](docs/exports.md).

```sh
tmp=$(mktemp -d)
./gbolt image examples/ridge.png --width 80 --format svg --output "$tmp/ridge.svg"
./gbolt banner Bolt --filter rainbow --format png --raster-bg transparent --output "$tmp/bolt.png"
```

### Save an animation

Save the four radio frames as a GIF that repeats three times. Use lossless WebP for the first eight frames of Flight in terminal characters. Both [animation formats](docs/animation-encoding.md) keep the frame timing within the precision of the file format.

```sh
tmp=$(mktemp -d)
./gbolt draw --play --input examples/radio.draw --format gif --plays 3 --output "$tmp/radio.gif"
./gbolt image examples/flight.png --play --width 56 --frames 8 --format webp --output "$tmp/flight.webp"
```

### Draw a badge

The [badge script](examples/bolt.draw) builds a lightning bolt from a polygon and a fill. Change the two `text` lines to put your own name and message on it.

```sh
./gbolt draw --input examples/bolt.draw --colour rgb
```

<img src=".github/readme/badge.png" width="504" alt="A yellow lightning bolt beside the words Glyphbolt and Draw with text in a blue frame" />

Watch the badge take shape in 150 ms steps. The [radio mast](examples/radio.draw) uses `refresh` to group several operations into each of four frames.

```sh
./gbolt draw --step-ms 150 --input examples/bolt.draw
./gbolt draw --play --loops 3 --input examples/radio.draw
```

### Render a flowchart

```sh
./gbolt diagram 'graph LR; Read -->|ok| Write' --padding 0
```

```text
┌────┐     ┌─────┐
│Read├─ok─▶│Write│
└────┘     └─────┘
```

Try the [Publish flowchart](examples/publish.mmd) with `./gbolt diagram --input examples/publish.mmd --ascii`.
The [packing flowchart](examples/labels.mmd) uses [multiline node labels](docs/diagrams.md#multiline-node-labels). Run `./gbolt diagram --input examples/labels.mmd --width 40 --padding 0`.
The [order flowchart](examples/orders.mmd) uses a two-line title and [compound node shapes](docs/diagrams.md#compound-node-shapes). Run `./gbolt diagram --input examples/orders.mmd --padding 0`.
The [attribute version](examples/order-shapes.mmd) renders the same flowchart. For example, the [shape and label fields](docs/diagrams.md#shape-and-label-attributes) in `D@{ shape: db, label: Orders }` draw the same cylinder as `D[(Orders)]`.
The [release flowchart](examples/frames.mmd) links [named subgraphs](docs/diagrams.md#links-to-named-subgraphs). Run `./gbolt diagram --input examples/frames.mmd --padding 0`.

### Trace a build

The [Build report](examples/build.mmd) uses actors, a labelled group, numbered messages and nested branches. The [worker handoff](examples/handoff.mmd) shows when a worker joins the sequence and leaves it. See the [diagram guide](docs/diagrams.md#sequence-diagrams) for the supported syntax.

```sh
./gbolt diagram --input examples/build.mmd --width 80
./gbolt diagram --input examples/handoff.mmd --width 40 --padding 0
```

### Read a database schema

The [Library catalogue](examples/catalogue.mmd) shows authors, books and copies. Follow the [relationship markers](docs/diagrams.md#entity-relationship-diagrams) beside each table.

```sh
./gbolt diagram --input examples/catalogue.mmd --width 80 --ascii
```

## Why Glyphbolt?

We want the same command that draws a colourful banner in a terminal to produce text you can paste straight into a README. An agent should be able to make that banner, save it and check the result without anyone at the keyboard.

We wrote Glyphbolt in [Blood](https://github.com/anomalyco/blood) so Blood programs can use the renderer directly. The CLI handles files and terminal settings. The library works with text, pixels and cells.

## Documentation

- [CLI options, exit codes and shell completions](docs/cli.md)
- [Verify a render in an agent workflow](docs/agents.md)
- [Fonts, text encodings and filters](docs/banners.md)
- [Canvas scripts, timed playback and interactive drawing](docs/drawing.md)
- [Image formats, colour modes and limits](docs/images.md)
- [Local Mermaid diagrams](docs/diagrams.md)
- [Text animation, snapshots and playback](docs/animation.md)
- [Fire and the dripping BLOOD banner](docs/simulations.md)
- [Still exports and dimensions](docs/exports.md)
- [Animated GIF and WebP export](docs/animation-encoding.md)
- [Blood library and font caching](docs/library.md)
- [Performance checks](benchmarks/README.md)

## Contributing

See the [roadmap](ROADMAP.md) for planned work and the [contributor guide](CONTRIBUTING.md) to build, test or check a [feature comparison](COMPARISON.md).

## Licence

Glyphbolt is available under the [MIT licence](LICENSE).
