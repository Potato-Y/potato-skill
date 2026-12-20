# Diagrams in simple-doc

OpenUI has charts for numbers but nothing for boxes and arrows, so a diagram
is an inline `<svg>` inside a `<figure>` in the content fragment, outside any
OpenUI block. The page styles make it shrink to a phone's width and take the
theme's text color, so the same SVG works in light and dark mode.

## Contents

1. When to draw one
2. Markup
3. Size and readability on phones
4. Colors that work in both themes
5. Layout without overlaps
6. A complete example
7. Checklist

## 1. When to draw one

Draw a diagram when the shape of the relationships is the point: components
and how they connect, a flow with a branch, a hierarchy. Use something else
when the content has another shape:

- a straight sequence of steps: OpenUI `Steps`
- numbers: an OpenUI chart
- a comparison: `Table`

A diagram costs effort and can go wrong in ways you cannot see without a
browser, so add one only where a reader would otherwise have to build the
picture in their head.

## 2. Markup

```html
<figure>
  <svg viewBox="0 0 400 300" role="img" aria-labelledby="d1-title">
    <title id="d1-title">What the diagram shows, in one sentence</title>
    ...
  </svg>
  <figcaption>Figure 1. Caption the reader sees</figcaption>
</figure>
```

- `viewBox` is required. The build sets `width`/`height` from it (16 units
  = 1rem), so 16-unit labels match the body text on a desktop and the
  diagram only shrinks on a narrow screen. Do not set `width="100%"`: it blows small diagrams up.
- `role="img"` with a `<title>` gives screen readers a description.
- Ids inside the SVG (`<title>`, `<marker>`) share the page with heading
  ids and with other diagrams. Prefix them per diagram: `d1-title`,
  `d1-arrow`, `d2-arrow`.
- The build rejects `<style>`, `<script>`, `on*` attributes, `<iframe>`,
  `<object>` and `<embed>` here as anywhere in the fragment. Style with
  attributes and `style="..."` on elements.
- Do not put the diagram in `MarkDownRenderer` (it shows the tags as text)
  or in `ImageBlock` as a data URI (it is cropped and ignores the theme).

## 3. Size and readability on phones

A phone column is about 340 px wide, and the SVG scales down to fit it, text
included. A 400-wide viewBox keeps 16-unit text at about 14 px; an 800-wide
one shrinks it to about 7 px, which nobody can read.

- Keep the viewBox at most 480 wide. Use `font-size="16"` (14 at least).
- Prefer top-to-bottom layouts: a phone screen is tall, not wide.
- If a diagram truly needs more width, keep its labels few and short, or
  split it into two diagrams.

## 4. Colors that work in both themes

Hard-coded colors break in one theme or the other: `#333` text disappears in
dark mode, `#eee` in light mode. Use the page's colors instead:

| For | Write |
|---|---|
| text, main lines and box borders | `fill="currentColor"` / `stroke="currentColor"` |
| quieter lines and borders | `stroke="currentColor" stroke-opacity=".5"` |
| secondary text | `style="fill: var(--sd-muted)"` |
| the one thing to highlight | `style="stroke: var(--sd-accent)"` or `style="fill: var(--sd-accent)"` |
| a tinted box | `style="fill: var(--sd-sunk)"` |
| a solid box behind text | `style="fill: var(--sd-surface)"` |

Use `style="..."` for `var(...)`, not a presentation attribute such as
`fill="var(--sd-accent)"`. Highlight one or two things at most.

## 5. Layout without overlaps

You usually cannot look at the result, so lay the diagram out on numbers
rather than by eye:

- Put boxes on a grid with fixed column and row positions, and leave at
  least 24 units between boxes and 16 between a box and the viewBox edge.
- Size each box from its longest label: about `0.6 × font-size` per Latin
  character and `1.0 × font-size` per Hangul or CJK character, plus 24 of
  padding. At font size 16, "콘텐츠 조각 작성" (7 Hangul, 2 spaces) needs
  about 7 × 16 + 2 × 5 + 24 = 146.
- Centre labels: `text-anchor="middle" dominant-baseline="middle"` at the
  box centre. One line per label; for two lines use two `<text>` elements
  20 units apart and make the box taller.
- Keep every label inside the viewBox. A note beside a box needs room for
  its whole width, or it gets cut off at the edge.
- Arrows run from edge to edge, not centre to centre, and stop 2 units
  before the target edge along the line (for a diagonal, shorten both x and
  y) so the arrowhead does not sit inside the box.
- Label an arrow ("yes", "no", a protocol) with `font-size="14"` and
  `style="fill: var(--sd-muted)"`, beside the line near its midpoint, at
  least 4 units off it. Never on top of the line or inside a box.
- Keep labels short (about 12 Hangul or 20 Latin characters). Put detail in
  the text or the caption, not in the boxes.

## 6. A complete example

A top-to-bottom flow, checked on a desktop, a phone, and in dark mode:

```html
<figure>
  <svg viewBox="0 0 400 300" role="img" aria-labelledby="d1-title">
    <title id="d1-title">simple-doc이 문서를 만드는 순서</title>
    <defs>
      <marker id="d1-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
        <path d="M0 0L10 5L0 10z" fill="currentColor"/>
      </marker>
    </defs>
    <g font-size="16" text-anchor="middle" dominant-baseline="middle">
      <rect x="100" y="8" width="200" height="44" rx="8" fill="none" stroke="currentColor" stroke-opacity=".5"/>
      <text x="200" y="30" fill="currentColor">사용자 요청</text>
      <rect x="100" y="88" width="200" height="44" rx="8" fill="none" stroke="currentColor" stroke-opacity=".5"/>
      <text x="200" y="110" fill="currentColor">콘텐츠 조각 작성</text>
      <rect x="100" y="168" width="200" height="44" rx="8" fill="none" stroke="currentColor" stroke-opacity=".5"/>
      <text x="200" y="190" fill="currentColor">build_page.py</text>
      <rect x="100" y="248" width="200" height="44" rx="8" style="fill: var(--sd-sunk); stroke: var(--sd-accent)" stroke-width="2"/>
      <text x="200" y="270" fill="currentColor">단일 HTML 파일</text>
    </g>
    <g stroke="currentColor" stroke-opacity=".7" stroke-width="1.5" marker-end="url(#d1-arrow)">
      <path d="M200 52V86"/>
      <path d="M200 132V166"/>
      <path d="M200 212V246"/>
    </g>
  </svg>
  <figcaption>그림 1. 사용자 요청에서 HTML 파일까지의 흐름</figcaption>
</figure>
```

For a branch, put the two targets side by side in the next row (for example
boxes at x = 24 and x = 216, each 160 wide in a 400-wide viewBox) and draw
two arrows from the bottom edge of the source box.

## 7. Checklist

- [ ] `viewBox` set, at most 480 wide; no `width="100%"`
- [ ] `role="img"` and a `<title>`; a `<figcaption>`
- [ ] ids prefixed per diagram
- [ ] no hex colors for text, lines or boxes; `currentColor` or `var(--sd-...)` in `style`
- [ ] every box sized from its longest label; every label inside the viewBox
- [ ] arrows from edge to edge
- [ ] after the build: look at the image from `check_page.py page.html --figures out.png` (390 px wide, light and dark)
