# Local Mermaid diagrams

[Build Glyphbolt](../README.md#get-started) first. Run the examples from the repository root.

```sh
./gbolt diagram 'graph LR; Read -->|ok| Write' --padding 0
```

```text
┌────┐     ┌─────┐
│Read├─ok─▶│Write│
└────┘     └─────┘
```

Pass one quoted source argument, pipe UTF-8 or use `--input FILE`. Use `--` before an argument that starts with a dash. Blank lines and `%%` comments are allowed. Separate statements with newlines or semicolons. A header selects the diagram type. An optional frontmatter block between two `---` lines can set a single-line `title:`. Use plain text, YAML single quotes with doubled apostrophes or a JSON double-quoted string. Nested fields and configuration have no effect. Rendering never fetches resources or executes HTML.

## Flowcharts

Try [Publish](../examples/publish.mmd) with a labelled return path, a dotted edge, two framed subgraphs and a coloured destination.

```sh
./glyphbolt diagram --input examples/publish.mmd --width 80 --ascii
./gbolt diagram --input examples/publish.mmd --colour rgb
printf 'flowchart TD\nA[Check] --> B{Ready?}\nB -->|yes| C(Ship)\nB -->|no| A\n' | ./gbolt diagram
```

- Start with `flowchart` or `graph`. Choose `TD` or `TB` for top to bottom (default), `BT` for bottom to top, `LR` for left to right or `RL` for right to left. Override the outer direction with `--direction DIR`.
- Write a node as `A`, `A[Read]`, `A(Ready)` or `A{Valid?}`. Reuse its ID to connect it again. A later explicit label replaces the earlier one. Compound shapes such as `A[(Data)]` use the nearest simple border. Quote punctuation inside a label, as in `A["Read; check"]`. Use `<br/>` or a literal `\n` to break a node label into lines.
- Use `-->` for an arrow, `-.->` for dotted, `==>` for thick, `---` for open, `--o` for a circle, `--x` for a cross or `<-->` for two heads. Put a single-line label after the operator, as in `A -->|ok| B`, or use `A -- ok --> B`.
- Chain links or group endpoints. In `A & B --> C & D --> E`, both A and B connect to both C and D. One-way links with a common source, destination or grouped operator can share a trunk. Open and two-headed links stay separate. An intersection is a crossing (`┼` or ASCII `#`) or a four-way join (`╋` or ASCII `+`). The router avoids node interiors, frame titles and earlier labels. If an edge is blocked, the router tries a roomier layout once. A blocked route reports the source line. Try more padding for extra attachment points, more spacing for bends or fewer links.
- Use `subgraph Jobs` or `subgraph id [Jobs]` followed by nodes and `end`. Set a local `direction LR` inside a group. Connect individual nodes across frames. A nested frame can claim a node named earlier in an outer frame. Among siblings the first frame keeps the node. Give frames and nodes distinct IDs. A link to a frame ID reports `frame_node`.
- Apply `classDef hot color:#f30` with `A:::hot` or `class A,B hot`. The `default` class supplies a fallback. Label colours accept `#RGB`, `#RRGGBB` and [named terminal colours](cli.md). Other CSS properties are ignored.

## Output and limits

Use `--width N` for a target of 1–4096 display columns. The default is the output terminal width or 80 when saved, redirected or run with `--ignore-terminal`. Set `--spacing-x` and `--spacing-y` to 1–64 cells (defaults 4 and 2). Larger labels and bends can need more space. Use `--padding 0` for tight nodes or up to 16 cells (default 1). The router can use up to 33 connection points per side, excluding corners. A compact retry can reduce spacing to one cell. It preserves padding, labels and links.

`--coordinates` adds zero-based row and column rulers for the body. The title and rulers count towards the width. `--ascii` keeps display widths with ASCII borders and substitutions for Unicode. Redirected output is plain by default. Use `--no-colour` for a plain terminal or force `--colour 16`, `--colour 256` or `--colour rgb` for ANSI. [File protection](cli.md) also applies to diagrams.

The source limit is 1 MiB, 65,536 lines and 16,384 bytes per line. Each label can use up to 1,024 bytes and 32 rows. IDs allow 128 bytes. A flowchart can contain 128 nodes, 256 expanded links and 32 subgraphs nested up to eight levels. There are limits on routing work and canvas size (4096 columns, 16,384 rows and 1,048,576 cells). A diagram that exceeds these limits can fail even when it fits the target width.

## Diagnostics

A complete diagram can exceed the width target. Glyphbolt writes a warning to stderr and exits with 0. Use `--json-errors` to get a JSON object per diagnostic. Read `actual` and `target` in display columns for a `diagram_width` warning. A malformed diagram produces no artwork, exits with 2 and reports `invalid_diagram`, a stable `kind`, the one-based source `line` and a `message`. A layout limit can point to the header of the affected diagram or subgraph. See [CLI exit codes](cli.md) for input and output errors.

```sh
./gbolt diagram 'graph LR; A-->B' --padding 0 --width 6 --json-errors
./gbolt diagram 'graph LR; A-->' --json-errors
```

The first command prints seven columns of artwork. The second reports an incomplete edge on line 1.
