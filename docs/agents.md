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
