# OpenUI Lang for simple-doc blocks

The page loads `@openuidev/browser-bundle@0.2.4` (react-lang 1.2, react-ui
0.20.0) and renders every block with its `openuiChatLibrary`. The signatures
below come from that version's source. Only components that make sense in a
static document are listed; anything else either needs a chat backend or does
nothing on a shared page.

## Contents

1. Syntax rules
2. Components for documents
3. Components to avoid
4. Patterns
5. Mistakes that silently drop content

## 1. Syntax rules

- One statement per line: `name = Expression`. A line break inside `(...)`,
  `[...]` or `{...}` is fine, so long arrays can span several lines.
- Every block defines `root = Card([...])`. `Card` is the only root this
  library accepts.
- Arguments are **positional**. `Callout("info", "Title", "Body")` works;
  `Callout(variant: "info", ...)` does not parse and silently breaks.
- Trailing optional arguments can be left out. To skip an optional argument
  in the middle, pass `null`.
- Values: strings `"..."`, numbers, `true`/`false`, `null`, arrays `[...]`,
  objects `{key: "value"}`, component calls `Name(...)`.
- Strings use double quotes. Write `\"` for a quote and `\\` for a backslash.
  A string may run over several lines: `build_page.py` turns those line
  breaks into `\n` for you, which is the easiest way to write markdown.
- Every name except `root` must be reachable from `root`. An unreferenced
  statement is dropped without an error.
- `// comment` lines are allowed.
- Inside a block, never write `</script>` literally (write `<\/script>`) and
  never write `<!--` (write `<\!--`). The build refuses both.

## 2. Components for documents

`?` marks an optional argument.

### Container

| Signature | Use |
|---|---|
| `Card(children: Component[], sources?: {title, sourceName, url}[])` | The root of every block. Children stack top to bottom. `sources` adds a Sources strip and lets `TextContent` cite `[1]`, `[2]`. |

### Text

| Signature | Use |
|---|---|
| `MarkDownRenderer(textMarkdown: string, variant?: "clear" \| "card" \| "sunk")` | The main prose component: paragraphs, lists, links, emphasis, inline code. Default variant is fine. |
| `TextContent(text: string, size?: "small" \| "default" \| "large" \| "small-heavy" \| "large-heavy")` | A short text line, supports markdown. Use for a lead sentence or a caption. |
| `CardHeader(title?: string, subtitle?: string)` | A title inside a block. Do not use it for document structure: the table of contents only sees HTML `<h2>`-`<h4>`. |
| `InlineHeader(heading: string, description?: string)` | A lighter label above a group of content in a block. |
| `Callout(variant: "info" \| "warning" \| "error" \| "success" \| "neutral", title: string, description: string)` | A highlighted banner: key takeaway, warning, prerequisite. |
| `TextCallout(variant?: "neutral" \| "info" \| "warning" \| "success" \| "danger", title?: string, description?: string)` | A quieter callout. |
| `CodeBlock(language: string, codeString: string)` | Code, commands, config files. |
| `Separator()` | A divider between groups in one block. |

### Structured data

| Signature | Use |
|---|---|
| `Table(columns: Col[])` | Tabular data. Built column by column. |
| `Col(label: string, data: (string \| number)[], type?: "string" \| "number")` | One column; `data` holds one value per row, so every column needs the same length. |
| `EntityList(rows: {left: string, right: string, rightVariant?: "text" \| "number"}[], size?: "default" \| "small", header?: row, footer?: row)` | Two-column key/value list (spec sheet, settings, totals). `header`/`footer` need size `"default"`. |
| `Steps(items: StepsItem[])` with `StepsItem(title: string, details: string)` | Ordered procedure. Steps numbers the items itself, so do not start a title with "1.". |
| `ListBlock(items: ListItem[], variant?: "number", size?: "default" \| "small")` with `ListItem(title: string, subtitle?: string)` | A list of named items with descriptions. Give no action: on a shared page it does nothing. |
| `TagBlock(tags: string[], size?: "sm" \| "md" \| "lg")` | A row of labels (status, keywords, versions). |

### Charts

Use a chart only when the numbers are real (given by the user or read from a
source) and a picture says more than a table. For boxes and arrows (an
architecture, a flow with branches), there is no OpenUI component: see
`references/diagrams.md`.

| Signature | Use |
|---|---|
| `BarChart(labels: string[], series: Series[], variant?: "grouped" \| "stacked", xLabel?: string, yLabel?: string)` | Compare categories. |
| `HorizontalBarChart(labels, series, variant?, xLabel?, yLabel?)` | Same, for long labels or rankings. |
| `LineChart(labels, series, variant?: "linear" \| "natural" \| "step", xLabel?, yLabel?)` | Trends over time. |
| `AreaChart(labels, series, variant?, xLabel?, yLabel?)` | Cumulative or volume trends. |
| `RadarChart(labels: string[], series: Series[])` | Several attributes across a few entities. |
| `Series(category: string, values: number[])` | One series; `values` lines up with `labels`. |
| `PieChart(labels: string[], values: number[], variant?: "pie" \| "donut", appearance?: "circular" \| "semiCircular")` | Part of a whole, few slices. |
| `RadialChart(labels: string[], values: number[])` | Proportions as radial bars. |
| `SingleStackedBarChart(labels: string[], values: number[])` | Part of a whole in one bar. |

### Grouping inside a block

Page structure belongs to HTML sections and headings (see SKILL.md). Use these
only for small local groupings inside one block.

| Signature | Use |
|---|---|
| `Tabs(items: TabItem[])` with `TabItem(value: string, trigger: string, content: Component[])` | Alternatives side by side, such as the same command for three operating systems. `value` is a unique id, `trigger` the label. |
| `Accordion(items: AccordionItem[])` with `AccordionItem(value: string, trigger: string, content: Component[])` | Optional detail the reader can open: FAQ, long logs. |
| `ImageBlock(src: string, alt?: string)` | Do not use it for document images: it crops them, and a remote URL can break later. Put images in a `<figure>` instead (see "Add images" in SKILL.md). |

## 3. Components to avoid

These exist in the library but do not belong in a shared document:
`Form` and every input (`Input`, `TextArea`, `Select`, `DatePicker`, `Slider`,
`CheckBoxGroup`, `RadioGroup`, `SwitchGroup`, `Chips`, `OptionCards`),
`Button`, `Buttons`, `IconButton`, `FollowUpBlock`, `EditableTable`,
`ListItem` actions, the card blocks (`SnippetCardBlock`, `OverviewCardBlock`,
`ContextCardBlock`, `CompositeCardBlock`, `VisualCardBlock`), `Carousel`,
`Query`, `Mutation`, `$state` variables and `@` actions. They send messages to
a chat backend that does not exist here, or hide content behind interaction.

## 4. Patterns

Prose with a takeaway:

```text
root = Card([intro, note])
intro = MarkDownRenderer("multi-review asks several models to review the same change.

- Each reviewer runs where the session can reach it.
- Findings are verified before they are merged.")
note = Callout("info", "Before you start", "Run setup-multi-review once to choose the reviewers.")
```

Table built from columns:

```text
root = Card([tbl])
tbl = Table([
  Col("Plugin", ["herdr-review", "multi-review"]),
  Col("Launcher", ["herdr terminals", "terminal, headless or subagent"]),
  Col("Skills", [2, 2], "number")
])
```

Procedure and command:

```text
root = Card([steps, cmd])
steps = Steps([
  StepsItem("Add the marketplace", "Register the repository once per machine."),
  StepsItem("Install the plugin", "Pick the plugins you need.")
])
cmd = CodeBlock("bash", "/plugin marketplace add Potato-Y/potato-skill")
```

Key/value facts and tags:

```text
root = Card([facts, tags])
facts = EntityList([
  {left: "Version", right: "1.0.0"},
  {left: "License", right: "MIT"}
], "small")
tags = TagBlock(["Claude Code", "Codex", "Grok Build"])
```

Chart with real numbers:

```text
root = Card([chart])
chart = BarChart(["Q1", "Q2", "Q3"], [Series("2025", [12, 18, 21]), Series("2026", [15, 22, 30])], "grouped", null, "Orders")
```

Per-platform alternatives inside one block:

```text
root = Card([tabs])
tabs = Tabs([
  TabItem("mac", "macOS", [CodeBlock("bash", "brew install foo")]),
  TabItem("linux", "Linux", [CodeBlock("bash", "sudo dnf install foo")])
])
```

Cited sources:

```text
root = Card([body], [{title: "OpenUI docs", sourceName: "openui.com", url: "https://www.openui.com/docs"}])
body = TextContent("OpenUI Lang is a compact, streaming-first UI language [1].")
```

## 5. Mistakes that silently drop content

- Named arguments (`title: "x"`) instead of positional ones.
- A statement defined but never referenced from `root`.
- `Col` arrays of different lengths in one `Table`.
- `values` in a `Series` not matching the number of `labels`.
- A component name that does not exist (`Heading`, `Paragraph`, `Chart`,
  `List`, `Badge`). Check the tables above.

`build_page.py` refuses unknown component names, undefined names and
statements that `root` never reaches, and warns about the components in
section 3. It cannot check argument order or array lengths, so check those
yourself.

When the page is open in a browser, the shell logs parse and render problems
to the console as `[simple-doc] OpenUI block N: ...`; N counts blocks from the
top of the page.
