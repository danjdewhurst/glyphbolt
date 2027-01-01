# Glyphbolt

Glyphbolt is an [MIT-licensed](LICENSE) terminal art toolkit written in [Blood](https://github.com/anomalyco/blood). The aim is to render text, images, animation and diagrams with high visual quality, fast startup and low memory use.

Start with the [feature comparison](COMPARISON.md). Follow the [roadmap](ROADMAP.md). Keep host access in the CLI and the library independent of the terminal.

## What makes Glyphbolt special?

### Agent-friendly CLI

Treat AI agents as first-class users alongside people. For every new command, consider how an agent will discover it, supply inputs, bound the work and verify the result in a shell without a terminal.

- Make built-in help self-contained. Show accepted values, defaults and a small example. Keep examples in sync with the executable.
- Give interactive choices an explicit command-line equivalent. When required input is missing in unattended use, fail promptly with an actionable error. Never wait for a keypress or assume consent to overwrite a file.
- Make output reproducible with explicit dimensions, colour mode and a seed where relevant. Give animations a finite frame or duration limit that can be set without user interaction.
- Document exit codes and provide machine-readable diagnostics for automation. Keep diagnostic fields stable so callers can handle errors without matching prose. Preserve the requested artwork format on stdout.

### Good output on the first run

Choose defaults that produce legible art at the available width. Preserve proportions and important edges. Check the result at the size a user will actually see. A logo that looks good at 160 columns can lose its lettering at 40.

### A good Unix citizen

People should be able to use Glyphbolt in an interactive shell, a pipeline or a script. Keep rendered output on stdout and diagnostics on stderr. A redirected banner should be ready to paste into a README without stripping terminal controls.

### Performance you can reproduce

Protect startup time for a short banner, time to first frame for a large image and steady memory use during long animations. Measure each path separately. A faster conversion that drops detail or emits twice as many bytes needs an explanation.

### Open and reusable

Keep the renderer usable from a Blood program without starting a subprocess or taking control of a terminal. Make examples and benchmarks reproducible with small, redistributable inputs. Check the licences of fonts, artwork and fixtures separately from the licence of the tool that ships them.

## Before you start

- Find the user-visible behaviour in the README and linked guides. Decide what input, output and failure case will demonstrate it. The comparison records capabilities. It does not set implementation order.
- Follow the request. Keep the change focused and preserve unrelated behaviour. Prefer a better default or a simpler algorithm before adding a flag.
- Inspect the current worktree with `git status --short`. Preserve local edits. Keep reference clones, benchmark runs and scratch files in temporary storage.
- When investigating another tool, check its pinned revision in [Sources](COMPARISON.md#sources). Distinguish released behaviour from development builds, optional dependencies and browser-only features.

## Working locally

Use `blood --version` to identify the compiler. Respect the toolchain pin in `workspace.blood`. Use `blood guide` and `blood <verb> --help` to check syntax against that version. Avoid changing the user's global toolchain.

Run these commands from the workspace root. When changing the compiler pin in `workspace.blood`, update the Linux archive checksum in [CI](.github/workflows/ci.yml) in the same commit.

| Command | Purpose |
| --- | --- |
| `blood check` | Check types and ownership |
| `blood lint` | Check for implementation issues and lint warnings |
| `blood test` | Run the tests |
| `blood build cli.main --release -o ./glyphbolt` | Build the executable for performance checks |
| `blood bench` | Run the project benchmarks when available |

For documentation changes, check local links, headings and table rendering. Keep setup instructions usable from a fresh checkout.

## Protect the terminal and the user's files

- Use `glyphbolt` as the canonical command and `gbolt` as its shorthand. Keep their behaviour identical. Leave `gb` alone because it commonly means `git branch`.
- Detect terminal capabilities on the output stream. A user can pipe an image into stdin while viewing the result in a terminal. Respect explicit output settings.
- Default to plain, stable output when redirected. Avoid terminal probes, cursor movement and progress messages in pipes. Handle an early pipe close quietly.
- Treat input text, filenames and metadata as data. Keep terminal control sequences out of rendered content unless a mode explicitly supports them. Parse only the sequences that mode needs.
- Restore any terminal state you change on completion, error and interruption. Check cursor visibility, colours, input mode and the alternate screen. Bound animation runs during development.
- Use temporary destinations for export tests. Protect source files from accidental overwrite. Check dimensions and size calculations before allocating buffers for untrusted inputs.

## Design and implementation

- Keep argument parsing, file access, terminal detection and process exit handling at the CLI boundary. Pass explicit rendering options to the library. Return errors that callers can handle.
- Share rendering logic across the library and both command names. Introduce abstractions when a second use reveals what they need to share.
- Distinguish pixels, terminal cells and bytes. Measure text in display columns. Account for wide glyphs, combining marks and zero-width styling. Keep a strict ASCII mode free of Unicode drawing characters.
- Make animation testable with a fixed seed and a controllable clock. Stream frames where practical. Profile allocation and output costs before adding concurrency or caches.

## Verifying changes

Reproduce a defect before fixing it. Add a focused regression test where it will catch a recurrence. Exercise the public entry point as well as the changed logic.

| Changed behaviour | What to check |
| --- | --- |
| Banners and diagrams | Narrow, exact-fit and wide layouts. Check wrapping, alignment and trailing spaces. |
| Image conversion | Use a gradient, a high-contrast shape and a transparent image. Check aspect ratio, edges and colour fallback. |
| Animation | Check fixed frames, resize, interruption and terminal restoration. Look for flicker and drift. |
| CLI and exports | Compare interactive output with pipes and files. Check stdout, stderr and exit status on success and failure. |
| Agent workflows | Run without a TTY under a timeout. Try piped input and closed stdin. Repeat a fixed render and compare bytes. Parse structured errors for invalid input. |
| Library | Render without a terminal. Check repeated calls with different settings for leaked state. |

For visible changes, capture matching **Before** and **After** views with the same fixture, dimensions and colour settings. New views need only **After**. Use safe test data. Inspect the captures and explain any verification gaps.

For performance-sensitive work, compare the baseline and change on the same machine with equivalent release builds, inputs, dimensions, output modes and destinations. Repeat runs and report the median, run count and peak memory where relevant. Check output quality alongside speed. Separate rendering time from terminal I/O when either could explain a difference.

## Commits and merges

- Follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) for commit messages and pull request titles. Use an optional scope, as in `fix(cli): preserve trailing spaces in piped output`.
- Squash merge pull requests. Write the title to describe the complete change because it becomes the commit subject on `main`. Preserve breaking change notices in the squash commit.

## Documentation and pull requests

- Update the feature comparison when behaviour changes. Mark ✓ only after verifying the capability. Use ◐ for a limited implementation and explain the limit. Keep ✗ for absent support and ? for unresolved evidence.
- Preserve one row per distinct capability. Update the source link and date when rechecking a different upstream revision. Keep proposed commands clearly identified until they work.
- Open a pull request only when asked. Summarise the user-visible change, what you verified and any regressions or gaps. Include safe visual evidence and comparable measurements when relevant.
- Keep durable guidance here. Remove stale instructions when the project changes.

## Performance checks

Every PR runs the [performance comparison](benchmarks/README.md) in the required Blood checks job. Inspect the summary and explain meaningful changes. Keep workloads comparable and verify output before interpreting timings. Add representative workloads as new features land.
