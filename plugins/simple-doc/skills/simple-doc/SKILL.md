---
name: simple-doc
description: Deliver the answer as a small, shareable HTML document instead of chat text - one self-contained .html file by default (several linked files only when the user asks to split), readable on phones and desktops, with an OpenUI-rendered body (tables, callouts, steps, code, charts) and a tree table of contents on the left like markdown headings. Layout presets (single page, numbered long sections, tabs, split files) keep every result in one consistent style. Use only when the user invokes it or explicitly names simple-doc.
disable-model-invocation: true
argument-hint: "[what to write up] [split per item into separate files]"
---

# simple-doc

Turns what the user asked for into an HTML page that reads like one clean
document and is easy to pass on: a single small file that opens anywhere,
looks right on a phone, and has a table of contents on the left.

You do not write the page itself. You write a **content fragment** (section
and heading structure plus OpenUI Lang blocks) and run `build_page.py`, which
adds the shell, the styles, the table of contents and the pinned OpenUI
bundle. Keeping the shell and styles in one place is what makes every
document look the same, whichever layout it uses.

Script: `B="<this skill's base directory>/scripts/build_page.py"`. It needs
only Python 3.

## 1. Gather the content

Work out what the document must say before thinking about layout. Read the
files, run the commands, or collect what the conversation already holds. The
page is often read by someone who was not in the conversation, so write for
them: say what the thing is before how it works, and drop chat-only remarks
("as you asked", "I found that").

Facts in the page must come from real sources. Never invent numbers for a
chart or a table; if a value is unknown, say so in the text.

The page is made to be passed on, so leave out what belongs to the user
alone unless they ask for it: personal config files, tokens and keys, home
directory paths, internal hostnames. Show a generic example instead.

Write in the language the user wrote in, unless they ask for another one.

## 2. Pick a layout preset

| Preset | When |
|---|---|
| `doc` | Default. One continuous document of a few sections. |
| `sections` | Long material: roughly six or more top-level sections, or a document the reader will navigate rather than read top to bottom. Numbers the headings itself (do not write "1." in a heading), and adds a table of contents that opens only the branch being read and a back-to-top button. |
| `tabs` | The top level is a set of parallel views a reader picks between (per platform, per option, per audience, or topics the user asked to put in tabs). Each top-level section becomes a tab. |
| `multi` | Only when the user asks to split into files ("put each item's details in its own file"). An index file plus one file per item, linked by a file bar and previous/next links. Each file stands on its own. |

Default to one file. One file is what makes the page easy to share: it can be
attached to a message or dropped anywhere without broken links. Split only on
request, and then follow what the user described (per item, per chapter, an
overview plus details) rather than a fixed scheme.

## 3. Write the content fragment

Read `references/openui-lang.md` before writing blocks. It lists the
components this OpenUI version offers, their exact positional arguments, and
the mistakes that drop content without an error.

The fragment is plain HTML structure with OpenUI blocks inside:

```html
<section>
  <h2>Overview</h2>
  <script type="text/openui-lang">
root = Card([intro, facts])
intro = MarkDownRenderer("multi-review asks several models to review the same change.

It verifies their findings before merging them.")
facts = EntityList([{left: "Plugins", right: "3"}, {left: "Hosts", right: "Claude Code, Codex, Grok Build"}], "small")
  </script>
  <section>
    <h3>Reviewers</h3>
    <script type="text/openui-lang">
root = Card([Table([Col("Tool", ["claude", "grok"]), Col("Effort", ["high", "medium"])])])
    </script>
  </section>
</section>
```

- **Structure is HTML, body is OpenUI.** `<section>` with `<h2>`, `<h3>`,
  `<h4>` gives the document its outline, and the table of contents is built
  from those headings. Everything the reader reads goes in
  `<script type="text/openui-lang">` blocks, except diagrams (below).
  Headings inside OpenUI
  (`CardHeader`) never reach the table of contents, so do not use them for
  structure.
- Leave out `<h1>`: the title comes from `--title`.
- Ids are generated from heading text. Give a heading an `id` only when
  another page or block links to it.
- One block per heading is the usual rhythm; a section may hold several
  blocks, or none if it only groups subsections.
- Prose goes in `MarkDownRenderer`. Reach for `Table`, `EntityList`,
  `Steps`, `Callout` and `CodeBlock` when the content has that shape: a table
  for comparisons, steps for procedures, a callout for the one thing the
  reader must not miss. Do not wrap every paragraph in a callout.
- **Diagrams** (architecture, flows, relationships: boxes and arrows) have
  no OpenUI component. Draw them as an inline `<svg>` inside a `<figure>` in
  the fragment, and read `references/diagrams.md` first: it covers sizing
  for phones, colors that work in dark mode, and layouts that do not
  overlap. Numbers still go in OpenUI charts, and a straight sequence of
  steps in `Steps`; a diagram earns its place only when the shape of the
  relationships is the point.
- `tabs` preset: make each top-level section a tab with
  `<section data-tab="Label">`. At least two are needed.
- `multi` preset: write one fragment per file. Link between files with
  markdown links in `MarkDownRenderer` (`[Details](herdr-review.html)`); the
  index usually lists every file with one line on what it covers.
- No own `<style>`, `<link>`, other `<script>`, `<iframe>` or `on*`
  attributes: the build rejects them, because the presets own the look.
  This holds inside an `<svg>` too.

Put fragments in a temporary directory, not next to the output.

## 4. Build

```bash
python3 "$B" --layout doc --title "Document title" --subtitle "One-line summary" \
  --in /tmp/simple-doc/content.html --out ./document-title.html
```

- `--out`: the path the user named; otherwise a short slug of the title in
  the current working directory.
- `--lang`: `ko` (default) or `en`, for the page's own labels such as the
  table of contents title. Match the document's language.
- `--subtitle` and `--date` are optional; the date defaults to today.
- `multi`: build every file with the same ordered `--nav` list, one
  `--nav file=label` per file, index first:

```bash
for f in index herdr-review multi-review; do
  python3 "$B" --layout multi --title "..." --in "/tmp/simple-doc/$f.html" --out "docs/$f.html" \
    --nav "index.html=Overview" --nav "herdr-review.html=herdr-review" --nav "multi-review.html=multi-review"
done
```

The script prints JSON with the output path, its size in bytes, the number
of headings and blocks, and any `warnings`. On an error (an unknown
component, an undefined name, a statement `root` never reaches, a broken
fragment) it prints `error: ...` and writes nothing: fix the fragment and run
it again. Treat a warning as a reason to rethink that block.

## 5. Check and report

If a browser tool is available, open the file, look at it at a phone width
(about 390px) and a desktop width, and check the console for
`[simple-doc] OpenUI block N` errors. Without a browser, re-read each block
against `references/openui-lang.md`, because a wrong argument order drops
content without failing the build.

Tell the user, briefly:
- the file path (or paths for `multi`) and the size,
- the preset you chose, in one line, when it was not the default,
- that the body loads the OpenUI library (about 900 KB, cached after the first
  visit) from a CDN, so the reader needs an internet connection; offline, the
  page still shows the outline and the raw text of each block.
