# Banners and text

[Build Glyphbolt](../README.md#get-started) first. Run the examples from the repository root.

## Unicode banners

The built-in font draws printable ASCII in five rows. It centres each other visible grapheme in an outlined keycap. An accent stays with its letter. A joined emoji stays in one keycap. You can copy each label from the centre row.

```sh
./gbolt banner 'Go Ω界é👩🏽‍💻' --width 40 --no-colour
```

```text
 ###         ╭───╮ ╭────╮ ╭───╮ ╭────╮
#     ##     │   │ │    │ │   │ │    │
# ## #  #    │ Ω │ │ 界 │ │ é │ │ 👩🏽‍💻 │
#  # #  #    │   │ │    │ │   │ │    │
 ###  ##     ╰───╯ ╰────╯ ╰───╯ ╰────╯
```

A one-column label takes five columns with its frame. A two-column label takes six. The built-in font adds one column between letters, so `Ω界` fits exactly at `--width 12`. At 11 columns it wraps between the keycaps. With `--wrap none` it returns `layout_error`. Use `--ascii` for ASCII-only artwork. The built-in font then draws one large `?` per non-ASCII grapheme.

Use `--direction rtl` to reverse the order of whole letters on each wrapped line. The default `--direction font` uses left-to-right order for the built-in font. Glyphbolt does not infer bidirectional runs or shape connected letters. The terminal or viewer needs glyphs for the labels. [Raster exports](exports.md#raster-fonts-and-backgrounds) have separate font limits.

## External fonts

For keycaps around ASCII letters too, try the original [Keycaps](../examples/keycaps.tlf) sample under the repository's [MIT licence](../LICENSE). These commands install a copy in a temporary directory and render from that copy.

```sh
set -eu
tmp=$(mktemp -d)
./gbolt fonts validate examples/keycaps.tlf
./gbolt fonts inspect examples/keycaps.tlf
./gbolt fonts install examples/keycaps.tlf --to "$tmp"
./gbolt fonts list "$tmp"
./gbolt fonts preview "$tmp" --sample Bolt --width 40
./gbolt banner --font "$tmp/keycaps.tlf" Bolt --width 20
```

```text
╭───╮╭───╮╭───╮╭───╮
│ B ││ o ││ l ││ t │
╰───╯╰───╯╰───╯╰───╯
```

Use `fonts list`, `inspect` or `preview` without a path for the built-in font. With a path, each command reads a file, ZIP pack or one directory of unpacked fonts. You may name a symlink to a directory explicitly. Directory scans skip links inside it, subdirectories and names outside the installation rules. Listing returns portable names without decoding the font text. Use `validate` to check the contents. A preview defaults to `Glyphbolt` and accepts up to 256 bytes of sample text. It limits output to 16 MiB and shares a budget of 33,554,432 expanded row bytes and positioned cells across all fonts. Validation stops at the first error. A structural error includes the affected line number.

Pass the path directly to `banner --font`. Glyphbolt detects ZIP data even in files named `.flf` or `.tlf`. For a pack, use `fonts list pack.zip`, then select an exact name with `banner --font pack.zip --font-entry NAME`. An explicit selection can render one UTF-8 font even if another uses a legacy encoding. The CLI never searches system directories or installs fonts implicitly.

- **Format.** Use UTF-8 FIGlet or TOIlet data. Each glyph needs rectangular rows in display columns. Fonts can have up to 128 rows per glyph, 16,384 glyph records and 131,072 glyph rows. Files with inconsistent widths, unsafe controls or invalid tags fail validation.
- **Glyphs.** An exact font mapping takes priority. If the entire grapheme composes directly to one code, Glyphbolt looks up that code. For example, `A` with a combining diaeresis uses the font's `Ä`. Missing glyphs and zero-width non-ASCII entries keep the original grapheme in a keycap at the font's height. One- and two-row fonts place it on the baseline without a frame. Fitting can remove empty margins. Smushing and hardblank markers cannot replace these labels or frames.
- **ASCII.** With `--ascii`, a missing glyph uses the font's code zero or its `?` glyph. Non-ASCII ink becomes one `?` per display column.
- **Spacing.** `--direction font|ltr|rtl`, `--horizontal` and `--vertical` default to the font's settings. Both axes accept `full` (no overlap), `fit` (remove empty space), `smush` (use the font's collision rules) or a decimal mask. Sum horizontal rule bits 1, 2, 4, 8, 16 and 32 or vertical bits 256, 512, 1024, 2048 and 4096 as defined by the [FIGfont specification](https://github.com/cmatsuoka/figlet/blob/202a0a8110650a943f1125f536b3bb455cf72ee1/figfont.txt). Zero selects universal smushing. Vertical fitting can collapse empty rows. Use `--vertical full` to keep every input line at full font height. Use `--show-hardblank` to show reserved spaces. DEL hardblanks become the printable `␡`. Layout limits also apply to work on overlapping letters.
- **Packs.** Use stored or deflated ZIP entries. Limits are 512 entries, 1 MiB each and 16 MiB total before and after decompression. These limits include non-font entries. Glyphbolt checks paths and checksums, rejects links and unsafe names, and flattens font paths. Case-insensitive duplicate font names fail. Finder resource forks under `__MACOSX/` are skipped after safety checks. Only `.flf` and `.tlf` files are installed. Keep the original pack and check its licence before redistribution.
- **Installation.** Specify `fonts install FILE --to DIR`. Use portable names of at most 255 bytes with ASCII letters, digits, spaces, parentheses, `+`, `-`, `_` and `.`. Names cannot start with a space, dot or hyphen, or use a reserved device name. All fonts and destinations are checked before writing. The directory can be new or existing. Each file is published separately and existing files are protected. An interruption or write failure can leave earlier files installed.

## Paragraphs and input encodings

Both `text` and `banner` keep input lines separate by default. Use `--paragraphs` to join consecutive nonblank lines with one space before wrapping. It preserves indentation on the first line and ignores spaces and tabs around a join. A blank line starts a new paragraph. Unlike FIGlet’s `-p`, indentation alone does not start one. A final newline adds no space, including in right-to-left banners.

Use `--blank-lines trim` to remove blank rows around the artwork or `squeeze` to also reduce internal gaps to one row. The default is `keep`. This runs after font fitting and before alignment. Use `--vertical full` with an external font to preserve gaps during fitting. Layout limits apply before trimming. Trimming an entirely blank result leaves zero rows unless you request a height.

```sh
printf 'One\ntwo\n\nthree\n' | ./gbolt banner --paragraphs --blank-lines squeeze
printf '\332\304\277\n' | ./gbolt text --encoding cp437

tmp=$(mktemp -d)
printf 'flc2a\nt a-z A-Z\n' > "$tmp/upper.flc"
./gbolt text --control "$tmp/upper.flc" 'Hello'
python3 tools/make_control.py shift-jis > "$tmp/jp.flc"
printf '\223\372\226\173\n' | ./gbolt text --control "$tmp/jp.flc"
```

- **Source bytes.** Use `--encoding utf8`, `latin1` or `cp437` for files and pipes. A text argument is always UTF-8. The [table generator](../tools/make_control.py) uses Python 3.10+ standard codecs. Choose `hz`, `shift-jis` or `iso-2022-jp` once, then reuse the generated file with `--control`. The last example prints `日本`. Change `text` to `banner` to see the same characters in keycaps.
- **Rules.** Use one uncompressed FIGlet control file of up to 256 KiB. Write `t` with Latin-1 literals, escaped character codes or equal-length ranges, or use pairs of decimal, octal or hex numbers. Glyphbolt also reads adjacent escapes and escaped ranges without a leading `t`, as found in FIGlet’s `upper.flc`. FIGlet 2.2.5 ignores those unprefixed ranges. The first match wins. Use `f` to start another translation pass. Limits are eight passes and 65,536 expanded entries in total. The file may start with `flc2a`. Start a comment with `#`.
- **Encoding commands.** The last of `u` (UTF-8), `h` (HZ), `j` (Shift-JIS), `b` (double-byte) or `g` (ISO 2022 graphic sets) overrides `--encoding`. Map packed and private character codes to Unicode before rendering. The generated Japanese tables exclude vendor extensions such as CP932. The ISO 8859-8 left-to-right and right-to-left marks are dropped. Invalid sequences, missing packed-code mappings and rules that introduce terminal controls or other bidirectional controls fail. The decoder supports ISO 2022 designations and shifts, without enforcing every profile's switching rules.

## Filtering text and banners

Use `--filter` up to 16 times. Each filter sees the previous result. A border placed before a colour filter takes the same colours as the lettering. A border placed last uses the terminal default.

```sh
./gbolt banner Glyphbolt --filter border --filter rainbow --colour rgb
./gbolt banner Metallic --filter metallic --filter border --colour rgb
./gbolt text '↗  PATH' --filter rotate-45 --filter border --filter rainbow
printf '  left\n  right\n' | ./gbolt text --filter crop --filter mirror --filter border --ascii
```

- **Colour.** `rainbow` replaces foreground colours. `metallic` adds bands of steel, tinted by existing RGB foregrounds. Both keep background colours. Use `--colour 16`, `--colour 256` or `--colour rgb` to save ANSI artwork. Plain output skips colour filters.
- **Geometry.** `mirror` reflects left to right. `flip` reflects top to bottom. Use `rotate-N` with 0, 45, 90, 135, 180, 225, 270 or 315 degrees clockwise. Directional symbols turn when an equivalent exists. A diagonal turn makes a square of side width + height − 1. Quarter turns reserve two columns for each source row containing a wide character. Repeated turns can expand these rows. A zero-width space separates graphemes that would otherwise combine.
- **Margins.** `crop` trims all four blank margins and preserves painted backgrounds. Cropping a blank canvas gives a 0×0 grid. `border` adds a one-cell frame on each side. Use `--ascii` for an ASCII frame. Automatic width reserves space for borders and drops unused right padding with the default top-left anchors. An explicit `--width` sets the canvas size **before** filtering. Each intermediate canvas must fit the [layout limits](cli.md). The CLI positions the finished canvas in the viewport. A rotated result can exceed the terminal size. Try a smaller starting width.
