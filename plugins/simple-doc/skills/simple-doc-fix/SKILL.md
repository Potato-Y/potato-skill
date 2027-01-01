---
name: simple-doc-fix
description: Edit an existing HTML page that simple-doc or simple-doc-offline built. Extracts its small content fragment, so the whole file never has to be read, and rebuilds the page with its table of contents and checks. Use whenever the user asks to change an .html document that already exists (add, remove, rewrite or reorder sections, rename headings, change the title, tables or images) and the first lines of the file contain <meta name="generator" content="simple-doc">, even if they never mention simple-doc. Run `head -8 file.html` to check before you read the file. Not for other HTML files, and not needed to swap a word or number that a search finds.
argument-hint: "[page.html] [what to change]"
---

# simple-doc-fix

A page that simple-doc built is mostly styles and scripts, and an offline page
also holds a library of 1.2 MB on one line. What the user wants changed is a
few percent of the file. So do not read the page: take out its content
fragment, edit that, and let the build script write the page again.

Run `head -8 page.html` first. Without
`<meta name="generator" content="simple-doc">` this skill does not apply: edit
the file as you would any other.

To swap a word or number in the body, search for it and edit the page in
place. That costs less than the steps below. Headings are different, because
the table of contents repeats them.

The script ships with `simple-doc`, which sits beside this skill:
`D="<this skill's base directory>/../simple-doc"` and
`B="$D/scripts/build_page.py"`. It needs only Python 3.

## 1. Extract

```bash
python3 "$B" --extract page.html
```

It writes the fragment to a new temporary directory and prints its path
(`fragment`) with the page's settings. Embedded images become files next to
the fragment, which refers to them as `src="@@path@@"`.

## 2. Edit the fragment

Change only what the user asked for. Headings are HTML; the text below them is
OpenUI Lang in `<script type="text/openui-lang">` blocks.

- A `Table` is built from columns, so a new row means one more value in every
  `Col`.
- Before you add a kind of block the fragment does not use yet, read
  `$D/references/openui-lang.md`. For a new diagram, image, tab or file, read
  section 3 of `$D/SKILL.md`.
- Keep the `id` of a heading when you rename it, because links point to it. A
  new heading needs no `id`, and the table of contents is built from the
  headings.
- To swap an embedded image, point its `src="@@path@@"` at the new file.

## 3. Rebuild

```bash
python3 "$B" --update page.html --in <fragment>
```

This overwrites `page.html` and keeps its settings. Pass `--title`,
`--subtitle`, `--date` or `--lang` to change one. Pass today's date when the
page becomes a new edition, not for a small correction.

On `error: ...` nothing is written: fix the fragment and run it again. Read
the `check` result as section 5 of `$D/SKILL.md` describes.

- The installed version of simple-doc writes everything outside the content
  again. If someone changed the page's styles by hand, tell the user that the
  rebuild undoes it, and ask first.
- `multi` pages: rebuild only the file you changed. To rename, add or remove a
  file, rebuild every file with the same full list of `--nav "file=Label"`.
- When the edit drops a file from the page's `-asset` folder, follow "Images
  and attachments" in `$D/SKILL.md`.

If `--extract` cannot find the content, another tool has reformatted the page.
Edit it directly then, and change headings in `<nav id="sd-toc">` too.

## 4. Report

Tell the user what you changed, where the file is, and anything the check
found.
