# Designed for AI agents

Build the [CLI](../README.md#get-started), then run this example from the repository root. It saves the banner once, compares it with stdout and checks that it contains only printable ASCII, newlines and at most 80 columns per line.

```sh
set -eu
tmp=$(mktemp -d)
printf 'Glyphbolt\n' | ./glyphbolt banner --width 80 --no-colour --output "$tmp/art.txt"
printf 'Glyphbolt\n' | ./gbolt banner --width 80 --no-colour | cmp "$tmp/art.txt" -
LC_ALL=C awk 'length > 80 || /[^ -~]/ { exit 1 } END { if (!NR) exit 1 }' "$tmp/art.txt"
```

The CLI refuses to overwrite an existing file unless you specify `--overwrite`. Use `--json-errors` for [machine-readable diagnostics](cli.md). For [Mermaid diagrams](diagrams.md), also check stderr on success. A `diagram_width` warning means the complete output exceeds the target. Read `actual` and `target` before embedding the artwork.

## Check a flowchart without a terminal

The [order example with shape attributes](../examples/order-shapes.mmd) uses a forward reference and reuses an earlier node label. Compare its output with the [checked ASCII rendering](../benchmarks/orders.txt) of the [bracketed version](../examples/orders.mmd).

```sh
set -eu
./gbolt diagram --input examples/order-shapes.mmd --width 80 --padding 0 \
  --ascii --no-colour --json-errors | cmp benchmarks/orders.txt -
```

For generated sources, use a [supported shape name](diagrams.md#shape-and-label-attributes). Quote labels that contain punctuation. A rejected attribute block exits with 2. Read `line` and `kind` from stderr. For example, `node` can mean an unknown shape or repeated field, and `label` can mean an unclosed quote. A label that exceeds the row or byte limit can report `limit` before its closing delimiter.

To check [multiline labels](diagrams.md#multiline-node-labels), preserve physical line breaks when passing the source. Compare the 40-column output with the stored rendering.

```sh
./gbolt diagram --input examples/labels.mmd --width 40 --padding 0 \
  --ascii --no-colour --json-errors | cmp benchmarks/labels.txt -
```
