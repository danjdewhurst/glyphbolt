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

Pass one quoted source argument, pipe UTF-8 or use `--input FILE`. Use `--` before an argument that starts with a dash. Blank lines and `%%` comments are allowed. Separate statements with newlines or semicolons. A header selects the diagram type. Rendering never fetches resources or executes HTML.

## Diagram titles

Add a YAML frontmatter block before any supported diagram. Keep the two `---` lines and the single `title:` key at the same indentation. Indent nested metadata. Only the top-level title affects the diagram.

```sh
./gbolt diagram --padding 0 <<'EOF'
---
title: |-
  Build report
  Stage 1 of 2
---
graph LR
Read --> Check
EOF
```

Use plain text, YAML single quotes with doubled apostrophes or a JSON double-quoted string for one line. Quote a title that starts with a YAML indicator or contains a space followed by `#`. A space and `#` after a value introduce a comment.

- Use `title: |` to keep line breaks. Use `title: >` to join ordinary lines with a space. In a folded title, separate paragraphs with a blank line. Lines with extra indentation keep their line breaks.
- Indent the text with spaces. The first non-empty line sets the indentation. Use a digit from 1 to 9 to set it explicitly, as in `|2`. After that indentation, `#`, `%%`, `---`, `<br>` and `\n` are text. A tab in the text becomes one space.
- By default a non-empty block ends with one line break. Append `-` to strip final breaks or `+` to keep them all. The digit can go before or after the sign, as in `>-2` or `>2-`.

Glyphbolt centres each title row above the diagram. One final line break ends the last row. Extra breaks add blank rows. A separate blank row precedes the diagram or rulers. The widest row counts towards `--width`. The decoded title can use up to 1,024 UTF-8 bytes including line breaks and 32 rows. Titles do not wrap. Duplicate titles, collections, tags, anchors and aliases as title values are unsupported. Glyphbolt checks raw input for control characters even in unused metadata.

## Flowcharts

Try [Publish](../examples/publish.mmd) with a labelled return path, a dotted edge, two framed subgraphs and a coloured destination.

```sh
./glyphbolt diagram --input examples/publish.mmd --width 80 --ascii
./gbolt diagram --input examples/publish.mmd --colour rgb
./gbolt diagram --input examples/orders.mmd --width 80 --padding 0
printf 'flowchart TD\nA[Check] --> B{Ready?}\nB -->|yes| C(Ship)\nB -->|no| A\n' | ./gbolt diagram
```

- Start with `flowchart` or `graph`. Choose `TD` or `TB` for top to bottom (default), `BT` for bottom to top, `LR` for left to right or `RL` for right to left. Override the outer direction with `--direction DIR`.
- Write a node as `A`, `A[Read]`, `A(Ready)` or `A{Valid?}`. Reuse its ID to connect it again. A later explicit label replaces the earlier label and shape. Quote punctuation inside a label, as in `A["Read; check"]`. Use `<br/>` or a literal `\n` to break a node label into lines.
- Use `-->` for an arrow, `-.->` for dotted, `==>` for thick, `---` for open, `--o` for a circle, `--x` for a cross or `<-->` for two heads. Put a single-line label after the operator, as in `A -->|ok| B`, or use `A -- ok --> B`. A pair of brackets can protect punctuation in an edge label, as in `A -- f(x; y) --> B`. Quote the entire label if it contains a semicolon or comment marker outside a pair.
- Chain links or group endpoints. In `A & B --> C & D --> E`, both A and B connect to both C and D. One-way links with a common source, destination or grouped operator can share a trunk. Open and two-headed links stay separate. An intersection is a crossing (`┼` or ASCII `#`) or a four-way join (`╋` or ASCII `+`). The router avoids node interiors, frame titles and earlier labels. If an edge is blocked, the router tries a roomier layout once. A blocked route reports the source line. Try more padding for extra attachment points, more spacing for bends or fewer links.
- Use `subgraph Jobs` or `subgraph id [Jobs]` followed by nodes and `end`. Set a local `direction LR` inside a group. Connect individual nodes across frames or [link the frames](#links-to-named-subgraphs). A nested frame can claim a node named earlier in an outer frame. Among siblings the first frame keeps the node.
- Apply `classDef hot color:#f30` with `A:::hot` or `class A,B hot`. The `default` class supplies a fallback. Label colours accept `#RGB`, `#RRGGBB` and [named terminal colours](cli.md). Other CSS properties are ignored.

Both `A&B` and `A & B` form a group. Use `A["R&D"]` to show a literal ampersand. Set spacing with `--spacing-x` and `--spacing-y`. Glyphbolt rejects `paddingX` and `paddingY` directives before the header, undefined classes and unmatched delimiters.

### Multiline node labels

The [packing example](../examples/labels.mmd) splits a box, a cylinder and a stadium across physical lines.

```sh
./gbolt diagram --input examples/labels.mmd --width 40 --padding 0
```

```text
flowchart LR
    A["Read
order"] -->|valid| B[(Order
queue)] --> C(["Pack
and ship"])
```

Use LF or CRLF inside square-bracketed nodes, including subroutines and the four slanted forms. Quote the label to preserve surrounding spaces, blank rows and literal delimiters. Indentation inside the quotes becomes part of the text. Each physical break counts as one byte towards the 1,024-byte label limit. The 32-row limit includes rows made with `\n` and `<br/>`.

For other node shapes and [attribute blocks](#shape-and-label-attributes), keep the declaration on one source line and use `\n` or `<br/>` inside the label. Keep link labels and subgraph titles on one line.

You can also pass a graph as one shell argument with literal `\n` between statements. Inside a node label, `\n` still starts a display row.

```sh
./gbolt diagram 'graph LR\nA["Read\norder"] --> B\nB --> C' --padding 0
```

An escaped statement separator also lets the next `\n` end a `%%` comment on that source line. Otherwise a comment runs to the physical line end. Escaped breaks never change the source line in a diagnostic. An unclosed label reports its opening line. If it exceeds 32 rows or 1,024 bytes before the closing delimiter, the diagnostic kind is `limit`. A bad edge after the closing bracket reports the line with the operator.

### Links to named subgraphs

The [release example](../examples/frames.mmd) links two frames. The first contains a vertical chain. The second contains one isolated node.

```sh
./gbolt diagram --input examples/frames.mmd --width 80 --padding 0
```

Use the bare ID at either end of a link. In `subgraph ci [Checks]`, the ID is `ci` and the title is `Checks`. In `subgraph Jobs`, `Jobs` serves as both. Give a title with spaces a separate ID, as in `subgraph ci [Build checks]`.

```text
flowchart LR
    Push --> ci ==>|pass| cd -.-> Live
    subgraph ci [Checks]
        direction TB
        Lint --> Test
    end
    subgraph cd [Release]
        Package
    end
    classDef ready color:#27c187
    class Test,Live ready
```

Links can precede the declaration. They can also use grouped endpoints such as `ci & cd --> Report`. A link to a frame stops at its border. A link to a member crosses the border and reaches the node. Links between a frame and its contents meet the inside of the border. Each frame keeps its own layout direction.

Use a unique ID for each linked frame. Reusing it as a standalone node, adding a node shape or class to it, or linking to an ID shared by two frames reports `frame_node`. Different IDs can have the same title. A bare endpoint with no matching frame remains a node.

If a crowded graph reports `route`, check the link on the reported line. Try `--padding 3` to give links more room on the border. For many parallel links in a left-to-right graph, try `--spacing-x 32`. Increase the width target if the diagram still needs more room.

### Compound node shapes

The [order example](../examples/orders.mmd) uses a slanted input, a subroutine, a hexagon, a cylinder, a stadium and an asymmetric node. Try `--direction TD` to fit it into a narrow column.

| Node | Outline |
| --- | --- |
| `A[(Orders)]` | Cylinder with a separate top rim |
| `A[[Validate]]` | Subroutine with two side rails |
| `A([Ship])` | Stadium with rounded ends |
| `A((Stop))` | Circle |
| `A(((End)))` | Double circle |
| `A{{Paid?}}` | Hexagon |
| `A>Review]` | Asymmetric outline with a left notch |
| `A[/Input/]` | Right-leaning parallelogram |
| `A[\Output\]` | Left-leaning parallelogram |
| `A[/Sort\]` | Trapezoid with a wider base |
| `A[\Merge/]` | Trapezoid with a wider top |

The four slanted forms need a slash or backslash at **both** ends. `A[/tmp]` is a box. Write `A["/tmp/"]` to keep both slashes in a box, or `A[/"A; B"/]` to put punctuation inside a parallelogram.

An escaped quote in a box and a quoted slanted label can both start with `A[\"`. After a complete box such as `A[\"text]`, Glyphbolt keeps a following comment or quoted declaration separate. Use `\n` inside the slanted label if the next row could read as a separate statement.

Outlines grow to keep labels and padding inside the border. Circles widen for long labels. Arrows touch the visible outline. Curved or slanted sides retain their shape where a line joins them. Corners, the cylinder rim and the ends of the subroutine rails stay clear. Use `--padding 0` for compact nodes. The ASCII and Unicode versions use the same dimensions.

### Shape and label attributes

Put `@{ shape: cyl, label: "Orders" }` after a node ID. The [attribute example](../examples/order-shapes.mmd) produces the same output as the [order example](../examples/orders.mmd), including the labelled branches and colours.

```sh
./gbolt diagram --input examples/order-shapes.mmd --width 80 --padding 0
./gbolt diagram 'graph LR; A[Read] --> B; A@{shape: lean-r}; B@{label: "Jobs, queued", shape: db}'
```

Use `shape`, `label` or both in either order. Each field changes only that property. In the second command, A keeps the text `Read` and B gets its cylinder and label after the link. A new node defaults to a rectangle labelled with its ID. A later bracketed declaration replaces both properties. You can use one attribute block and one `:::class` suffix in either order on each occurrence of a node.

| Shape | Other accepted names | Equivalent node |
| --- | --- | --- |
| `rect` | `proc`, `process`, `rectangle` | `A[X]` |
| `rounded` | `event` | `A(X)` |
| `diam` | `decision`, `diamond`, `question` | `A{X}` |
| `cyl` | `db`, `database`, `cylinder` | `A[(X)]` |
| `fr-rect` | `subprocess`, `subproc`, `framed-rectangle`, `subroutine` | `A[[X]]` |
| `stadium` | `terminal`, `pill` | `A([X])` |
| `circle` | `circ` | `A((X))` |
| `dbl-circ` | `double-circle`, `doublecircle` | `A(((X)))` |
| `hex` | `hexagon`, `prepare` | `A{{X}}` |
| `odd` | — | `A>X]` |
| `lean-r` | `lean-right`, `in-out` | `A[/X/]` |
| `lean-l` | `lean-left`, `out-in` | `A[\X\]` |
| `trap-b` | `priority`, `trapezoid-bottom`, `trapezoid` | `A[/X\]` |
| `trap-t` | `manual`, `trapezoid-top`, `inv-trapezoid` | `A[\X/]` |

These lowercase names follow Mermaid 12.4.1 for the 14 supported outlines. Use `odd` for the asymmetric notch. Mermaid's `flag` is a separate paper-tape shape and is unsupported.

Keep each block on one source line. Quote punctuation such as commas, braces, semicolons or `%%`. Write `label: "Say \"yes\""` or `label: 'It''s ready'`. Use `\\` for one backslash and `\n` or `<br/>` for a new label row. Quote marks count towards the 1,024-byte field limit.

Glyphbolt parses these fields without a YAML loader. It rejects empty blocks, repeated keys, unknown shapes, other fields and nested values. A quoted path or URL stays text. No attribute reads a file or opens a URL. Use a bare ID for [links to subgraphs](#links-to-named-subgraphs).

## Sequence diagrams

Try the [Build report](../examples/build.mmd) with an actor, a labelled box, a loop, alternative branches and a note. The [worker handoff](../examples/handoff.mmd) starts a worker after a note and ends its lifeline inside an optional fragment.

```sh
./gbolt diagram 'sequenceDiagram; A->>+B: Request; B-->>-A: Reply' --padding 0
./gbolt diagram 'sequenceDiagram\nA->>+() B: Request\nB-->>-A: Reply' --padding 0
./glyphbolt diagram --input examples/build.mmd --width 80 --colour rgb
./gbolt diagram --input examples/handoff.mmd --width 40 --padding 0
```

Start with `sequenceDiagram`. Separate statements with physical lines or semicolons. For a single escaped argument, put a literal `\n` immediately after the header. In that form each `\n` ends a statement or comment, even inside quotes. Use `<br/>` for a label break. Diagnostics count physical lines in all forms. A literal `\n` in a header comment only starts a new statement if no non-blank physical lines follow.

Keywords ignore case. Names are case-sensitive. Declare participants in display order with `participant A as Client` or `actor U as User`. Undeclared names appear in first-use order. A later declaration can give an implicit participant an alias or add it to a box without moving its lane.

Group lanes between `box #529fea Services` and `end`. The tint and title are optional. A box only accepts participant and actor declarations. Empty boxes disappear. Nested boxes and duplicate declarations fail.

A group that skips a lane gets a separate frame around each run of adjacent members. Each frame repeats the title and colour. In this example, Client and Notify have blue frames. Queue stays between them, outside both frames.

```sh
./gbolt diagram 'sequenceDiagram
A->>B: queue
B->>C: notify
box #87BBEF Edge
participant C as Notify
participant A as Client
end
participant B as Queue
C-->>A: ready' --width 60 --padding 0 --colour rgb
```

| Syntax | Result |
| --- | --- |
| `A->B: Send`, `A-->B: Reply` | Solid or dotted line with open ends |
| `A->>B: Send`, `A-->>B: Reply` | Solid or dotted arrow |
| `A-xB: Stop`, `A--xB: Stop` | Solid or dotted cross |
| `A-)B: Send`, `A--)B: Send` | Solid or dotted asynchronous arrow |
| `A<<->>B: Sync`, `A<<-->>B: Sync` | Arrowheads at both ends |
| `A()->>()B: Link` | Central connections with circles at one or both ends |
| `A->>A: Check` | Self-message returning to the same lifeline |
| `Note left of A: First`, `Note right of B: Last` | A note beside one lifeline |
| `Note over A: Check`, `Note over A,B: Shared` | A note spanning the outermost lanes in a comma-separated list |

Enclose the entire message, note, alias or fragment heading in double quotes to keep a semicolon or a `%%` in its text. A quote inside a word or after a number stays visible. Use `<br/>` for a line break and `\\` for a literal backslash. With a physical line or semicolon after the header, `\n` also breaks a label. Enter Unicode characters directly or use [Mermaid entity codes](https://mermaid.js.org/syntax/sequenceDiagram.html#entity-codes-to-escape-characters) in aliases, messages, notes and frame titles.

- Use `#59;` for a semicolon, `#35;` for a hash or `#9829;` for a heart. Use up to eight decimal digits. [HTML 4 character names](https://www.w3.org/TR/html4/sgml/entities.html) such as `#infin;` and `#amp;` also work, as does `#apos;`. Names are case-sensitive. Controls and invalid Unicode scalars fail.
- A recognised code includes its semicolon. Use another semicolon or a newline to end the statement. For example, `A->B: Send#59; wait#33;; B->A: Done` draws two messages. Write `Issue #35;42; B->A: Done` to end the first message with a literal issue number. Decoding happens once, even in quotes. A decoded quote, `<br>` or `%%` stays visible.
- IDs stay literal. An initial hex colour on `box` or `rect` takes precedence. Quote the whole title to start with a code that looks like a colour. Unknown names remain literal inside quotes. Elsewhere their semicolon still separates statements.

Quote an ID that starts with a fragment keyword or contains an operator, a comma or a colon, as in `"Input->Output" ->> "Build: CI": Start`. An ID can contain `-x`, as in `client-x->>worker-x: Run`. Put spaces around a cross arrow (`client-x -x worker-x: Stop`) to disambiguate names. The parser also uses known participant names to distinguish possible splits. An unresolved tie reports a message error.

- Keep the colon for an empty message, as in `A->>B:`. A note can start with `wrap:` or `nowrap:` after its colon. In a message these prefixes stay visible. The default and `wrap:` permit a compact layout to wrap the note. `Note over B: nowrap: Keep together` prevents automatic wrapping. Explicit breaks still apply.
- Start numbering with `autonumber`. After two earlier messages, the next message gets number 3. To set a different start and step, use `autonumber 5 2`. The start can be 0–999999 and the step 1–999999. An omitted step defaults to 1. Use `autonumber off` to stop. A later bare `autonumber` starts again at the next message ordinal with step 1, even after a custom series.
- Use `activate B` and `deactivate B` to change a lifeline. A `+` after any message arrow activates the receiver. A `-` deactivates the sender. A sign and a central connection can share an endpoint, as in `A ()->>+() B: Run`. Nested activations share a heavy line (`!` in ASCII) until the outermost return. An unmatched deactivation fails.
- `create participant W as Worker` or `create actor W` binds to the next message, which must go to the new participant. `destroy W` ends the lifeline with a cross after the next message to or from W. Notes, declarations, activations and fragment boundaries can intervene. One creation and one destruction can share a message. A missing or unrelated message, repeated pending directive or reference after destruction fails.
- Open a fragment with `loop`, `opt`, `alt`, `par`, `critical`, `break` or `rect` and close it with `end`. Use `else` inside `alt`, `and` inside `par` or `option` inside `critical`. The branch must match the innermost fragment. An empty nested frame sits inside its parent and fits its heading. Each frame spans the lanes it uses and widens for notes, self-messages, long headings and child frames.
- Before a `box` or `rect` title, use a terminal or CSS colour name, `#RGB`, `#RGBA`, `#RRGGBB`, `#RRGGBBAA`, `rgb(20, 90, 180)` or `rgba(20, 90, 180, 0.5)`. The foreground colours the border. Terminal names keep their palette entries. Alpha is ignored. `transparent`, `hsl(...)` and `hsla(...)` leave the default border colour. Quote a title like `"Blue team"` to keep the colour name as text.

## Entity relationship diagrams

Render the [Library catalogue](../examples/catalogue.mmd) from a file, or pass a relationship directly.

```sh
./glyphbolt diagram --input examples/catalogue.mmd --width 80 --ascii
./gbolt diagram 'erDiagram; AUTHOR ||--o{ BOOK : writes' --padding 0
```

```text
┌──────┐                ┌────┐
│AUTHOR├||── writes ──o{┤BOOK│
└──────┘                └────┘
```

Read each marker beside its entity. Each book has exactly one author. An author can write zero or more books. The marker follows its table when the layout changes.

| Meaning | Left marker | Right marker | Other spellings |
| --- | --- | --- | --- |
| Exactly one | `\|\|` | `\|\|` | `1`, `one`, `only one`, `exactly one` |
| Zero or one | `\|o` | `o\|` | `0..1`, `zero or one`, `one or zero` |
| One or more | `}\|` | `\|{` | `1+`, `1..*`, `many(1)`, `one or more`, `one or many` |
| Zero or more | `}o` | `o{` | `0+`, `0..*`, `*`, `many`, `many(0)`, `zero or more`, `zero or many` |

- Start with `erDiagram`. Declare entities on their own or introduce them in a relationship. Tables appear in order of first use. Quote IDs containing spaces, as in `"Book Copy"`. Use `B["Published book"]` for a display alias and keep using `B` in links.
- Put the type and name of each attribute inside the entity's braces, one pair per line or separated by semicolons. Use backticks for a type or name with spaces. Add comma-separated `PK`, `FK` and `UK` keys and an optional double-quoted comment. For example, `COPY { int book_id PK, FK "catalogue number" }` declares one attribute.
- Use `--` or `to` for an identifying relationship. Use `..`, `-.`, `.-` or `optionally to` for a non-identifying relationship. These draw solid and dotted lines respectively. End each relationship with a colon and a label. Use `""` for an empty label. Write a literal backslash as `\\`. Quote the whole label to keep `;` or `%%` in its text.
- Two linked tables can fit side by side. More tables, self-links or narrow widths use stacked tables. Follow the line straight through a crossing and turn at a corner. Labels sit on the source branch. When the diagram has no links, tables wrap across rows.
- Entity text stays on one line. Key columns use cyan in colour output. Style and class declarations, accessibility metadata and a valid `direction` directive do not affect layout or colours. Write `accTitle:` or `accDescr:` on a separate line. The rest of that line, including any semicolons, is metadata. Use `accDescr { ... }` for several lines. Quote a name that conflicts with a directive.

## Output and limits

Use a [still export](exports.md) to share a finished diagram. For example, `./gbolt diagram --input examples/publish.mmd --width 80 --format svg` writes an SVG with selectable labels. Layout warnings still go to stderr.

Use `--width N` for a target of 1–4096 display columns. The default is the output terminal width or 80 when saved, redirected or run with `--ignore-terminal`. Set `--spacing-x` and `--spacing-y` to 1–64 cells. Horizontal spacing defaults to 4. Vertical spacing defaults to 2 for flowcharts and entity tables and 1 for sequences. Labels and bends can need more space. Use `--padding 0` for a tight fit or up to 16 cells (default 1). This sets padding on all sides of flowchart nodes and beside sequence names, notes and table cells. A flowchart can use up to 33 connection points per side, excluding corners.

A compact retry can reduce node, participant or relationship spacing to one cell. It preserves flowchart labels and padding. Sequence text can wrap between words or graphemes. Short words can still force a width warning. `--direction` only applies to flowcharts.

`--coordinates` adds zero-based row and column rulers for the body. The title and rulers count towards the width. `--ascii` keeps display widths with ASCII borders and substitutions for Unicode. Redirected output is plain by default. Use `--no-colour` for a plain terminal or force `--colour 16`, `--colour 256` or `--colour rgb` for ANSI. [File protection](cli.md) also applies to diagrams.

The source limit is 1 MiB, 65,536 lines and 16,384 bytes per line. Each label can use up to 1,024 bytes and 32 rows. A single grapheme in a title or label can use up to 256 UTF-8 bytes. IDs allow 128 bytes. A flowchart can contain 128 nodes, 256 expanded links and 32 subgraphs nested up to eight levels. A sequence allows 64 participants, 8,192 statements, 2,048 events and 16 levels of fragments or activations. An entity diagram allows 64 tables, 256 relationships and 1,024 attributes across the tables. There are limits on routing work and canvas size (4096 columns, 16,384 rows and 1,048,576 cells). A diagram that exceeds these limits can fail even when it fits the target width.

## Diagnostics

A complete diagram can exceed the width target. Glyphbolt writes a warning to stderr and exits with 0. Use `--json-errors` to get a JSON object per diagnostic. Read `actual` and `target` in display columns for a `diagram_width` warning. A malformed diagram produces no artwork, exits with 2 and reports `invalid_diagram`, a stable `kind`, the one-based source `line` and a `message`. For entity diagrams, check `entity` for a declaration, `attribute` for a field or unclosed block, and `relationship` for a bad endpoint or connector. A layout limit can point to the header of the affected diagram or subgraph. See [CLI exit codes](cli.md) for input and output errors.

```sh
./gbolt diagram 'graph LR; A-->B' --padding 0 --width 6 --json-errors
./gbolt diagram 'graph LR; A-->' --json-errors
```

The first command prints seven columns of artwork. The second reports an incomplete edge on line 1.
