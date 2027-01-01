---
name: simple-doc-offline
description: Write the same shareable HTML document as simple-doc, but one that opens without an internet connection - the OpenUI bundle travels with the page (embedded in a single file, or as one shared file next to split files) and nothing is loaded from the web. Use only when the user invokes it or explicitly names simple-doc-offline.
disable-model-invocation: true
argument-hint: "[what to write up] [split per item into separate files]"
---

# simple-doc-offline

Makes the document `simple-doc` makes, with the same look, layout presets and
content rules, for a reader who may have no connection: on a plane, inside a
closed network, or from an archive years later. The page carries its own copy
of the OpenUI bundle instead of loading it from a CDN.

This skill ships together with `simple-doc`, which sits beside it:
`D="<this skill's base directory>/../simple-doc"`. If `$D/SKILL.md` is
missing, tell the user to install simple-doc next to this skill and stop.

Read `$D/SKILL.md` and follow it from step 1 to step 5. Its scripts and
references are the ones in `$D` (`B="$D/scripts/build_page.py"`,
`C="$D/scripts/check_page.py"`, `$D/references/`). Only the points below
differ, and they win over what it says.

## Build with `--offline`

```bash
python3 "$B" --offline --layout doc --title "Document title" --subtitle "One-line summary" \
  --in /tmp/simple-doc/content.html --out ./document-title.html
```

- `doc`, `sections`, `tabs`: the bundle is embedded, so the page is still one
  file. It adds about 1.25 MB.
- `multi`: pass `--offline` for every file. They share one copy, which the
  build writes to the first `--nav` file's asset folder and reports as
  `shared_bundle` (`index-asset/openui-<version>.js`). Without it no page
  shows its body, so never delete it when cleaning up unused assets. The one
  exception is an older version that no page loads any more.
- The first offline build on a computer downloads the bundle (about 3.6 MB)
  from cdn.jsdelivr.net, checks it against a fixed hash and keeps it in
  `~/.cache/simple-doc` (`%LOCALAPPDATA%\simple-doc` on Windows, or under
  `$XDG_CACHE_HOME` if set). Later builds find it there and need no connection
  until simple-doc moves to a newer OpenUI version.
- `the download failed` means this computer, or the sandbox the command ran in,
  cannot reach that address. If a sandbox blocks it, ask the user to allow the
  download. Otherwise the two files, `openui-styles.css` and
  `openui-bundle.min.js`, can be saved by hand: give the user the address and
  the path from the message, which names one file at a time. Do not build an
  online page instead without asking, because the reader may have no connection.

## Ask before anything that needs the web

An image or other file at a web address does not show offline. When the
document would use one, ask the user what to do before you download it, drop
it or build with it, unless they already said. List every such file in one
question, together with the embed-or-separate question of `$D/SKILL.md` if
that one is open too, and offer:

- **Include it** (recommended): download it and treat it as a local image.
  If the download fails, come back to the user instead of choosing for them.
- **Link to it**: replace it with a link and a line on what it shows.
- **Leave it out.**
- **Keep loading it from the web**: it shows only with a connection. Build
  with `--allow-remote`, and make sure the `alt` text carries the point.

If you cannot ask, link to it and say so in the report.

The build stops when it finds such a file and names it (`error: the page would
load these from the web ...`). That means the question was missed: ask it now.
Never pass `--allow-remote` without the user's choice.

- Links to web pages are fine, but the reader may not be able to follow them.
  Put what they need from a linked page in the document itself, and keep the
  link as a reference.
- `sources` on a `Card` works; each source shows a globe instead of the
  site's icon.

## Check

The check opens the page with the network off, so `ok: true` means it renders
offline. `missing_offline` lists what the page still tries to load from the
web: it fails the check, and is another case to ask about, unless the page was
built with `--allow-remote`. `OpenUI copy did not load` in `console_errors`
means the bundle is missing or damaged, so build again.

## Existing pages

The embedded bundle is one line of about 1.2 MB, so never read an offline page
whole. Follow `../simple-doc-fix/SKILL.md` to read or change one. The page
stays an offline page.

If the user says an AI agent will read the document, tell them that line
floods its context, and that `simple-doc` suits that reader better.

## Report

Do not say that the page needs an internet connection. Say instead:

- that it opens offline in Chrome, Edge, Firefox or Safari from 2024 or
  later; a much older browser, or an app preview that does not run scripts,
  shows a notice in place of the body that asks to open it in such a browser,
- for `multi`, that the asset folder with the shared bundle has to be moved
  or sent together with the HTML files,
- what does not show offline because the user chose to keep it on the web, and
  which links need a connection, if the reader is likely to want them.
