#!/usr/bin/env python3
"""Assemble a simple-doc HTML page from a content fragment and a layout preset.

The fragment holds <section>/<h2>-<h4> structure and
<script type="text/openui-lang"> blocks. This script adds heading ids, builds
the table of contents, inlines the shared CSS and shell script, links the
pinned OpenUI bundle and writes one self-contained .html file. With --offline
the page carries the bundle itself, so it opens without a connection. The bundle
is downloaded the first time and then kept in the user's cache directory.

--extract gets the fragment back out of a built page, and --update rebuilds the
page from the edited fragment with the settings it already has.

Run with --self-test to check the script itself.
"""
import argparse
import base64
import contextlib
import datetime
import gzip
import hashlib
import html
import http.client
import io
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
LAYOUTS = ("doc", "sections", "tabs", "multi")

# Pinned OpenUI browser bundle (react-lang 1.2, react-ui 0.20.0). The
# integrity hashes make the browser refuse a changed file on the CDN.
OPENUI_BASE = "https://cdn.jsdelivr.net/npm/@openuidev/browser-bundle@0.2.4/dist/"
OPENUI_JS = (OPENUI_BASE + "openui-bundle.min.js",
             "sha384-YVAK1qg3zWvwq9Xeld3u4azPJKA9WNCwJ9Eh8h/jkoOpfTTHZlcEXQ5aKgnvX5gu")
OPENUI_CSS = (OPENUI_BASE + "openui-styles.css",
              "sha384-yf4Z0I2dFT5fOYebCSGTJ5MqbAT7o21aaaJx/VyrSgyxaPKh/SSvR4IlGXFlu7J7")
# --offline downloads the same files (openui_file). A version change needs the URL, the two hashes, and the
# package's LICENSE in assets/openui/ if it changed.
OPENUI_VERSION = re.search(r"@([\d.]+)/", OPENUI_BASE).group(1)

LABELS = {
    "ko": {"toc": "목차", "skip": "본문으로 건너뛰기", "top": "맨 위로", "prev": "이전", "next": "다음",
           "files": "문서 목록", "theme": "다크/라이트 모드 전환", "hide": "목차 닫기",
           "loading": "본문을 불러오는 중입니다.",
           "offline": "이 안내가 계속 보이면 네트워크 연결과 스크립트 실행이 가능한 환경인지 확인해 주세요. "
                      "앱 안에서 열었다면 Chrome, Safari 등의 브라우저로 다시 열어 주세요.",
           "embedded": "이 안내가 계속 보이면 스크립트 실행이 가능한 환경인지 확인해 주세요. 앱 안에서 열었거나 브라우저가 "
                       "오래되었다면 최신 버전의 Chrome, Edge, Safari 또는 Firefox로 다시 열어 주세요.",
           "shared": "이 안내가 계속 보이면 {file} 파일이 이 문서와 함께 있는지, 스크립트 실행이 가능한 환경인지 확인해 "
                     "주세요. 앱 안에서 열었거나 브라우저가 오래되었다면 최신 버전의 Chrome, Edge, Safari 또는 Firefox로 "
                     "다시 열어 주세요."},
    "en": {"toc": "Contents", "skip": "Skip to content", "top": "Back to top", "prev": "Previous", "next": "Next",
           "files": "Documents", "theme": "Switch dark/light mode", "hide": "Hide contents",
           "loading": "Loading the document.",
           "offline": "If this message stays, check that you are online and that scripts can run here. "
                      "If you opened the page inside an app, open it in a browser such as Chrome or Safari.",
           "embedded": "If this message stays, check that scripts can run here. If you opened the page inside an app, "
                       "or the browser is old, open it in a current version of Chrome, Edge, Safari or Firefox.",
           "shared": "If this message stays, check that {file} is next to this page and that scripts can run here. "
                     "If you opened the page inside an app, or the browser is old, open it in a current version of "
                     "Chrome, Edge, Safari or Firefox."},
}

SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.S | re.I)
# A tab section (<section data-tab="label">) or an h2-h4 heading, in document order.
OUTLINE_RE = re.compile(
    r'<section\b(?P<ta>[^>]*?)\bdata-tab\s*=\s*"(?P<tl>[^"]*)"(?P<tb>[^>]*)>'
    r"|<h(?P<lv>[2-4])\b(?P<ha>[^>]*)>(?P<hi>.*?)</h(?P=lv)\s*>", re.S | re.I)
ID_RE = re.compile(r"""\bid\s*=\s*["']([^"']+)["']""", re.I)
# What a page would load from the network: any element but a link that points to a URL, and url(...).
REMOTE_RE = re.compile(
    r"""<(?!a\b)[a-z][^>]*?\s(?:src|srcset|poster|(?:xlink:)?href)\s*=\s*["']?\s*(?:https?:)?//[^\s"'>]*"""
    r"""|\burl\(\s*["']?\s*(?:https?:)?//[^\s"')]*""", re.I)
REMOTE_IMAGE_RE = re.compile(
    r"""!\[[^\]]*\]\(\s*<?(?:https?:)?//[^\s)>"]*|\bImageBlock\(\s*"\s*(?:https?:)?//[^\s"]*""")
CODE_BLOCK_RE = re.compile(r"""\bCodeBlock\(\s*"(?:[^"\\]|\\.)*"\s*,\s*"(?:[^"\\]|\\.)*\"""", re.S)
# A built page: the head and header, the content, then the optional pager.
PAGE_RE = re.compile(r'(.*?)<div class="sd-content">\n(.*)\n</div>\n(?:<nav class="sd-pager">.*?</nav>)?\n</main>', re.S)
IMAGE_TYPES = ("png", "jpeg", "webp", "gif")
LOCAL_IMAGE_RE = re.compile(r'\bsrc="@@([^"]+)@@"')
DATA_IMAGE_RE = re.compile(rf'\bsrc="data:image/({"|".join(IMAGE_TYPES)});base64,([^"]+)"')
# Wider than LOCAL_IMAGE_RE on purpose: any spelling of a src that starts with @@.
LOCAL_MARK_RE = re.compile(r"""\bsrc\s*=\s*["']?\s*@@""", re.I)


# Components of openuiChatLibrary in react-ui 0.20.0 (see references/openui-lang.md).
DOC_COMPONENTS = {
    "Card", "CardHeader", "InlineHeader", "TextContent", "MarkDownRenderer", "Callout", "TextCallout",
    "CodeBlock", "Separator", "Table", "Col", "EntityList", "Steps", "StepsItem", "ListBlock", "ListItem",
    "TagBlock", "BarChart", "HorizontalBarChart", "LineChart", "AreaChart", "RadarChart", "Series",
    "PieChart", "RadialChart", "SingleStackedBarChart", "Tabs", "TabItem", "Accordion", "AccordionItem",
    "ImageBlock",
}
# They exist, but need a chat backend or hide content behind interaction on a shared page.
AVOID_COMPONENTS = {
    "Form", "FormControl", "Label", "Input", "TextArea", "Select", "SelectItem", "DatePicker", "Slider",
    "CheckBoxGroup", "CheckBoxItem", "RadioGroup", "RadioItem", "SwitchGroup", "SwitchItem", "Chips",
    "ChipItem", "OptionCards", "OptionCard", "Button", "Buttons", "IconButton", "Icon", "FollowUpBlock",
    "FollowUpItem", "EditableTable", "Carousel", "SectionBlock", "SectionItem", "Image", "ImageGallery",
    "Tag", "Slice", "ScatterChart", "ScatterSeries", "Point", "Text", "BoldText", "IconText", "ImageText",
    "ImageTextLarge", "MetricIndicatorInline", "MetricIndicatorWithStrikethrough", "SnippetCardBlock",
    "SnippetCardItem", "OverviewCardBlock", "OverviewCardItem", "ContextCardBlock", "ContextCardItem",
    "CompositeCardBlock", "CompositeCardItem", "VisualCardBlock", "VisualCardItem", "Action",
}
LITERALS = {"true", "false", "null"}


HIDE_ICON = (
    '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18M16 15l-3-3 3-3"/></svg>'
)
# The theme button shows the moon in light mode and the sun in dark mode (see base.css).
THEME_ICONS = (
    '<svg class="sd-icon-moon" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" '
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>'
    '<svg class="sd-icon-sun" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" '
    'stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/>'
    '<path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
)


class BuildError(Exception):
    pass


def slugify(text):
    slug = re.sub(r"[^\w-]+", "-", text.strip().lower()).strip("-_")
    return slug or "section"


def unique_id(base, used):
    candidate, n = base, 2
    while candidate in used:
        candidate, n = f"{base}-{n}", n + 1
    used.add(candidate)
    return candidate


def normalize_openui(src, index, warnings):
    """Turn raw newlines inside string literals into \\n and check the block."""
    out, bare, i, n = [], [], 0, len(src)  # bare: the code with strings emptied and comments dropped
    while i < n:
        c = src[i]
        if c == '"':
            j = i + 1
            buf = ['"']
            while j < n and src[j] != '"':
                if src[j] == "\\" and j + 1 < n:
                    buf.append(src[j:j + 2])
                    j += 2
                    continue
                buf.append("\\n" if src[j] == "\n" else "" if src[j] == "\r" else src[j])
                j += 1
            if j >= n:
                raise BuildError(f"OpenUI block {index}: a string literal is not closed "
                                 "(a string that contains '</script>' must write it as '<\\/script>')")
            buf.append('"')
            out.append("".join(buf))
            bare.append('""')
            i = j + 1
        elif c == "/" and src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(src[i:j])
            i = j
        else:
            out.append(c)
            bare.append(c)
            i += 1
    result = "".join(out).strip()
    check_openui("".join(bare), index, warnings)
    return result


def check_openui(code, index, warnings):
    """Catch what the renderer drops without an error: unknown names and unreachable statements."""
    where = f"OpenUI block {index}"
    statements, depth, cur = [], 0, []
    for c in code + "\n":
        depth += (c in "([{") - (c in ")]}")
        if c == "\n" and depth <= 0:
            if "".join(cur).strip():
                statements.append("".join(cur))
            cur = []
        else:
            cur.append(c)
    defs = {}
    for st in statements:
        m = re.match(r"\s*(\$?[A-Za-z_]\w*)\s*=(?!=)(.*)", st, re.S)
        if not m:
            raise BuildError(f"{where}: not a `name = expression` statement: {st.strip()[:60]}")
        defs[m.group(1)] = m.group(2)
    if "root" not in defs:
        raise BuildError(f"{where}: no `root = ...` statement")
    refs = {}
    for name, rhs in defs.items():
        for comp in re.findall(r"(?<![\w$@])([A-Z]\w*)\s*\(", rhs):
            if comp in AVOID_COMPONENTS:
                warnings.append(f"{where}: {comp} does not suit a shared document (see references/openui-lang.md)")
            elif comp not in DOC_COMPONENTS:
                raise BuildError(f"{where}: unknown component {comp}; see references/openui-lang.md")
        idents = re.findall(r"(?<![\w$@.])(\$?[A-Za-z_]\w*)\b(?!\s*[(:])", rhs)
        refs[name] = {x for x in idents if x not in LITERALS}
        undefined = sorted(x for x in refs[name] if x not in defs and not x.startswith("$"))
        if undefined:
            raise BuildError(f"{where}: {name} uses undefined name(s): {', '.join(undefined)}")
    seen, todo = set(), ["root"]
    while todo:
        cur_name = todo.pop()
        if cur_name not in seen:
            seen.add(cur_name)
            todo.extend(r for r in refs.get(cur_name, ()) if r in defs)
    unused = [x for x in defs if x not in seen]
    if unused:
        raise BuildError(f"{where}: not reachable from root, so it would not render: {', '.join(unused)}")


def size_svg(tag, warnings):
    """Give an inline <svg> its viewBox size in rem (16 units = 1rem), so its labels match the body text
    and CSS can shrink it on a phone but never blow it up."""
    vb = re.search(r"""\bviewBox\s*=\s*["']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)\s*["']""", tag)
    if not vb:
        warnings.append(f"svg has no viewBox, so it cannot scale to the screen: {tag[:60]}")
        return tag
    if re.search(r"\swidth\s*=", tag):
        return tag
    w, h = (f"{float(v) / 16:g}rem" for v in vb.groups())
    return tag[:4] + f' width="{w}" height="{h}"' + tag[4:]


def extract_scripts(content, warnings):
    """Replace OpenUI blocks with placeholders so heading parsing never looks inside them."""
    blocks = []

    def take(m):
        attrs, body = m.group(1), m.group(2)
        index = len(blocks) + 1
        if not re.search(r"""\btype\s*=\s*["']text/openui-lang["']""", attrs, re.I):
            raise BuildError(f"script {index}: only <script type=\"text/openui-lang\"> blocks are allowed")
        if "<!--" in body:
            raise BuildError(f"OpenUI block {index}: '<!--' cannot appear inside a block; write it as '<\\!--'")
        blocks.append(normalize_openui(body, index, warnings))
        return f"\x00{index - 1}\x00"

    stripped = SCRIPT_RE.sub(take, content)
    if re.search(r"</?script", stripped, re.I):
        raise BuildError("unbalanced <script> tags: a string inside an OpenUI block probably contains "
                         "'</script>'; write it as '<\\/script>'")
    return stripped, blocks


def restore_scripts(content, blocks):
    return re.sub(r"\x00(\d+)\x00",
                  lambda m: f'<script type="text/openui-lang">\n{blocks[int(m.group(1))]}\n</script>',
                  content)


def plain_text(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def process_outline(content, used, layout):
    """Give every tab section and h2-h4 an id; return the new content and the outline entries."""
    for m in OUTLINE_RE.finditer(content):
        found = ID_RE.search((m.group("ta") or "") + (m.group("tb") or "") + (m.group("ha") or ""))
        if found:
            if found.group(1) in used:
                raise BuildError(f"duplicate id: {found.group(1)}")
            used.add(found.group(1))

    entries = []

    def visit(m):
        if m.group("tl") is not None:
            if layout != "tabs":
                raise BuildError("data-tab sections are only for --layout tabs")
            attrs = m.group("ta") + m.group("tb")
            if re.search(r"\bclass\s*=", attrs, re.I):
                raise BuildError("do not set class on a data-tab section")
            label = html.unescape(m.group("tl")).strip()
            if not label:
                raise BuildError("data-tab needs a label")
            found = ID_RE.search(attrs)
            tid = found.group(1) if found else unique_id("tab-" + slugify(label), used)
            entries.append((1, tid, label))
            id_attr = "" if found else f' id="{tid}"'
            return f'<section class="sd-tab-panel"{id_attr}{attrs} data-tab="{html.escape(label)}">'
        level, attrs, inner = m.group("lv"), m.group("ha"), m.group("hi")
        text = plain_text(inner)
        if not text:
            raise BuildError(f"empty <h{level}>")
        found = ID_RE.search(attrs)
        hid = found.group(1) if found else unique_id(slugify(text), used)
        entries.append((int(level), hid, text))
        return m.group(0) if found else f'<h{level} id="{hid}"{attrs}>{inner}</h{level}>'

    content = OUTLINE_RE.sub(visit, content)
    if layout == "tabs" and sum(1 for e in entries if e[0] == 1) < 2:
        raise BuildError("--layout tabs needs at least two <section data-tab=\"...\"> elements")
    return content, entries


def build_toc(entries):
    """Nested <ul> from (level, id, text) entries; a deeper entry nests under the entry before it."""
    out, stack = [], []  # stack: the level of each open <ul>
    for level, hid, text in entries:
        while len(stack) > 1 and level < stack[-1]:
            out.append("</li></ul>")
            stack.pop()
        if not stack or level > stack[-1]:
            out.append("<ul>")
            stack.append(level)
        else:
            out.append("</li>")
        out.append(f'<li><a href="#{html.escape(hid)}">{html.escape(text)}</a>')
    out.extend("</li></ul>" for _ in stack)
    return "".join(out)


def parse_nav(items):
    nav = []
    for item in items:
        if "=" not in item:
            raise BuildError(f"--nav expects file=label, got: {item}")
        file, label = item.split("=", 1)
        nav.append((file.strip(), label.strip()))
    return nav


def file_nav(nav, current, labels):
    links = []
    for file, label in nav:
        cur = ' aria-current="page"' if file == current else ""
        links.append(f'<li><a href="{html.escape(file)}"{cur}>{html.escape(label)}</a></li>')
    return f'<nav class="sd-filenav" aria-label="{labels["files"]}"><ol>{"".join(links)}</ol></nav>'


def pager(nav, current, labels):
    names = [f for f, _ in nav]
    i = names.index(current)
    parts = []
    if i > 0:
        f, label = nav[i - 1]
        parts.append(f'<a class="sd-prev" href="{html.escape(f)}"><span>{labels["prev"]}</span>{html.escape(label)}</a>')
    if i < len(nav) - 1:
        f, label = nav[i + 1]
        parts.append(f'<a class="sd-next" href="{html.escape(f)}"><span>{labels["next"]}</span>{html.escape(label)}</a>')
    return f'<nav class="sd-pager">{"".join(parts)}</nav>' if parts else ""


def cache_root():
    if os.environ.get("XDG_CACHE_HOME"):
        return Path(os.environ["XDG_CACHE_HOME"])
    if sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"])
    return Path.home() / ".cache"


def openui_file(url, integrity):
    """The bytes of a pinned OpenUI file, from the user's cache or, the first time, from the web."""
    def pinned(data):
        return integrity == "sha384-" + base64.b64encode(hashlib.sha384(data).digest()).decode()

    path = cache_root() / "simple-doc" / f"openui-{OPENUI_VERSION}" / url.rsplit("/", 1)[1]
    with contextlib.suppress(OSError):
        data = path.read_bytes()
        if pinned(data):
            return data
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            data = response.read()
    except (OSError, http.client.HTTPException) as e:
        raise BuildError(f"--offline needs {url} once, and the download failed: {e}. Build again with network access, "
                         f"or save that file by hand, unchanged, as {path}") from e
    if not pinned(data):
        raise BuildError(f"the download of {url} does not match its pinned hash, so it was not used; a proxy may have "
                         f"changed it. Saving the original file by hand as {path} also works")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent)
        try:
            with open(fd, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
        except BaseException:
            os.unlink(tmp)
            raise
    except OSError as e:
        print(f"warning: {path.name} was not cached, so the next --offline build downloads it again: {e}",
              file=sys.stderr)
    return data


def openui_payload():
    """The script that hands assets/offline.js the bundled OpenUI files. It sits on a line of its own,
    so a reader can drop it: grep -v '^window.sdOpenUI=' page.html"""
    def b64(file):
        return base64.b64encode(gzip.compress(openui_file(*file), 9, mtime=0)).decode()

    license_text = (ASSETS / "openui" / "LICENSE").read_text(encoding="utf-8").strip()
    return (f"/*! @openuidev/browser-bundle {OPENUI_VERSION}\n{license_text} */\n"
            f'window.sdOpenUI={{css:"{b64(OPENUI_CSS)}",js:"{b64(OPENUI_JS)}"}};\n')


def remote_files(body, blocks):
    """Addresses the page would load from the web (links do not count, nor does an image in a code sample)."""
    found = [m.group(0) for m in REMOTE_RE.finditer(body)]
    for block in blocks:
        found += [m.group(0) for m in REMOTE_IMAGE_RE.finditer(CODE_BLOCK_RE.sub("", block))]
    return list(dict.fromkeys(re.search(r"(?:https?:)?//.*", x, re.I).group(0) for x in found))


def build(content, layout, title, out_name, subtitle="", lang="ko", date=None, nav=None, offline=False,
          allow_remote=False):
    if layout not in LAYOUTS:
        raise BuildError(f"unknown layout: {layout}")
    labels = LABELS.get(lang, LABELS["en"])
    warnings = []
    body, blocks = extract_scripts(content, warnings)
    if not blocks:
        raise BuildError("the fragment has no <script type=\"text/openui-lang\"> block")
    if re.search(r"<(style|link|iframe|object|embed)\b|\son\w+\s*=", body, re.I):
        raise BuildError("the fragment cannot carry its own <style>, <link>, <iframe>, <object>, <embed> "
                         "or on* handlers; styling comes from the layout presets")
    remote = remote_files(body, blocks) if offline else []
    if remote and not allow_remote:
        raise BuildError("the page would load these from the web, so an offline reader would not see them; ask the "
                         f"user what to do with them (--allow-remote keeps them): {', '.join(remote)}")
    warnings += [f"missing offline, loaded from the web: {x}" for x in remote]
    body = re.sub(r"<svg\b[^>]*>", lambda m: size_svg(m.group(0), warnings), body, flags=re.I)
    used = {"top", "sd-main", "sd-toc"}
    body, entries = process_outline(body, used, layout)
    body = restore_scripts(body, blocks)

    nav_html = pager_html = ""
    if layout == "multi":
        nav = nav or []
        if len(nav) < 2:
            raise BuildError("--layout multi needs --nav with at least two files")
        if out_name not in [f for f, _ in nav]:
            raise BuildError(f"the output file {out_name} is not listed in --nav")
        nav_html = file_nav(nav, out_name, labels)
        pager_html = pager(nav, out_name, labels)
    elif nav:
        raise BuildError("--nav is only for --layout multi")

    tabbar = ""
    if layout == "tabs":
        tabs = [(hid, text) for lvl, hid, text in entries if lvl == 1]
        tabbar = '<div class="sd-tabbar" role="tablist">' + "".join(
            f'<a role="tab" href="#{html.escape(t)}" aria-selected="false">{html.escape(x)}</a>' for t, x in tabs
        ) + "</div>"

    css = (ASSETS / "base.css").read_text(encoding="utf-8") + "\n" + \
        (ASSETS / "layouts" / f"{layout}.css").read_text(encoding="utf-8")
    js = (ASSETS / "shell.js").read_text(encoding="utf-8")
    t = html.escape(title)
    date = date or datetime.date.today().isoformat()
    sub = f'<p class="sd-subtitle">{html.escape(subtitle)}</p>' if subtitle else ""

    # media="print" until loaded: a stylesheet in use would keep the page blank while the CDN does not answer.
    openui_css = (f'<link rel="stylesheet" href="{OPENUI_CSS[0]}" integrity="{OPENUI_CSS[1]}" crossorigin="anonymous" '
                  """media="print" onload="this.media='all'">""")
    openui_js = f'<script defer src="{OPENUI_JS[0]}" integrity="{OPENUI_JS[1]}" crossorigin="anonymous"></script>\n'
    unpack, hint, shared = "", labels["offline"], None
    if offline:
        openui_css = f'<style id="sd-openui-css"{" data-allow-remote" if allow_remote else ""}></style>'
        openui_js, hint = "", labels["embedded"]
        if layout == "multi":  # one copy for all files, in the asset folder of the first one
            shared = f"{Path(nav[0][0]).stem}-asset/openui-{OPENUI_VERSION}.js"
            hint = labels["shared"].format(file=shared)
            payload = f'<script src="{html.escape(shared)}"></script>'
        else:
            payload = f"<script>\n{openui_payload()}</script>"
        unpack = f'{payload}\n<script>\n{(ASSETS / "offline.js").read_text(encoding="utf-8")}\n</script>\n'

    page = f"""<!DOCTYPE html>
<html lang="{html.escape(lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="simple-doc">
<title>{t}</title>
<script>try{{var t=localStorage.getItem("sd-theme");if(t==="dark"||t==="light")document.documentElement.setAttribute("data-openui-theme",t)}}catch(e){{}}</script>
{openui_css}
<style>
{css}
</style>
{openui_js}</head>
<body class="sd-layout-{layout}">
<a class="sd-skip" href="#sd-main">{labels['skip']}</a>
<div class="sd-topbar"><button class="sd-menu" type="button" aria-controls="sd-toc" aria-expanded="false">&#9776; {labels['toc']}</button><span class="sd-topbar-title">{t}</span></div>
<div class="sd-layout">
<nav id="sd-toc" class="sd-toc" aria-label="{labels['toc']}"><div class="sd-toc-head"><a class="sd-toc-title" href="#top">{t}</a><button class="sd-theme" type="button" aria-label="{labels['theme']}" title="{labels['theme']}">{THEME_ICONS}</button><button class="sd-toc-hide" type="button" aria-controls="sd-toc" aria-label="{labels['hide']}" title="{labels['hide']}">{HIDE_ICON}</button></div>{build_toc(entries)}</nav>
<main id="sd-main" class="sd-main">
<header class="sd-header" id="top"><h1>{t}</h1>{sub}<p class="sd-meta">{html.escape(date)}</p></header>
{nav_html}
<div class="sd-loading"><strong>{labels['loading']}</strong><p>{html.escape(hint)}</p></div>
{tabbar}
<div class="sd-content">
{body.strip()}
</div>
{pager_html}
</main>
</div>
<div class="sd-backdrop"></div>
<a class="sd-totop" href="#top">&#8593; {labels['top']}</a>
{unpack}<script>
{js}
</script>
</body>
</html>
"""
    stats = {"headings": len(entries), "blocks": len(blocks)}
    if shared:
        stats["shared_bundle"] = shared
    if warnings:
        stats["warnings"] = warnings
    return page, stats


def edit_parts(content, markup, script=lambda block: block):
    """Edit the markup and the <script> blocks separately."""
    out, end = [], 0
    for m in SCRIPT_RE.finditer(content):
        out += [markup(content[end:m.start()]), script(m.group(0))]
        end = m.end()
    return "".join(out) + markup(content[end:])


def read_page(page):
    """The inverse of build(): the fragment of a built page, and the settings as build() keywords."""
    found = PAGE_RE.match(page)
    head = found.group(1) if found else page
    if '<meta name="generator" content="simple-doc">' not in head:
        raise BuildError("not a page that simple-doc built")
    if not found:
        raise BuildError("cannot find the content of the page; another tool may have rewritten it")

    def field(pattern, default=None):
        m = re.search(pattern, head, re.S)
        if not m and default is None:
            raise BuildError("cannot find the settings of the page; another tool may have rewritten it")
        return html.unescape(m.group(1)) if m else default

    filenav = re.search(r'<nav class="sd-filenav".*?</nav>', head, re.S)
    openui_css = re.search(r'<style id="sd-openui-css"( data-allow-remote)?>', head)
    settings = {
        "layout": field(r'<body class="sd-layout-(\w+)"'),
        "title": field(r"<title>(.*?)</title>"),
        "subtitle": field(r'<p class="sd-subtitle">(.*?)</p>', ""),
        "lang": field(r'<html lang="([^"]*)">'),
        "date": field(r'<p class="sd-meta">(.*?)</p>'),
        "nav": [(html.unescape(f), html.unescape(label)) for f, label in re.findall(
            r'<li><a href="([^"]*)"[^>]*>(.*?)</a></li>', filenav.group(0), re.S)] if filenav else None,
        "offline": bool(openui_css),
        "allow_remote": bool(openui_css and openui_css.group(1)),
    }

    def unsize_svg(m):
        tag = "<svg" + m.group(1)
        return tag if size_svg(tag, []) == m.group(0) else m.group(0)

    def markup(text):
        # data-tab goes where build() found it: after the first attributes, before the rest.
        text = re.sub(r'<section class="sd-tab-panel"([^>]*?\s)((?:\s[^>]*)?) data-tab="([^"]*)">',
                      r'<section\1data-tab="\3"\2>', text)
        return re.sub(r'<svg width="[^"]*" height="[^"]*"([^>]*>)', unsize_svg, text)

    def newlines(m):
        if m.group(0).startswith("//"):
            return m.group(0)
        return re.sub(r"\\(.)", lambda e: "\n" if e.group(1) == "n" else e.group(0), m.group(0), flags=re.S)

    def script(block):
        return re.sub(r'"(?:[^"\\]|\\.)*"|//[^\n]*', newlines, block, flags=re.S)

    return edit_parts(found.group(2), markup, script), settings


def embed_images(fragment, base):
    """Put the file behind each src="@@path@@" into the fragment; a relative path starts at base."""
    def data_uri(m):
        file = base / m.group(1)
        kind = file.suffix.lower()[1:].replace("jpg", "jpeg")
        if kind not in IMAGE_TYPES:
            raise BuildError(f"only png, jpg, webp and gif images can be embedded: {file}")
        try:
            data = file.read_bytes()
        except OSError as e:
            raise BuildError(f"cannot read the image {file}: {e.strerror}")
        return f'src="data:image/{kind};base64,{base64.b64encode(data).decode()}"'

    def markup(text):
        text = LOCAL_IMAGE_RE.sub(data_uri, text)
        if LOCAL_MARK_RE.search(text):
            raise BuildError('write an image to embed as src="@@path@@"')
        return text

    return edit_parts(fragment, markup)


def split_images(fragment):
    """The inverse of embed_images(): the fragment with src="@@path@@", and the image bytes by path."""
    images = {}

    def take(m):
        try:
            data = base64.b64decode(m.group(2), validate=True)
        except ValueError:
            return m.group(0)
        if base64.b64encode(data).decode() != m.group(2):
            return m.group(0)
        path = f"images/{hashlib.sha256(data).hexdigest()[:12]}.{m.group(1)}"
        images[path] = data
        return f'src="@@{path}@@"'

    def markup(text):
        # The page may come from a stranger, and --update would embed the local file this names.
        if LOCAL_MARK_RE.search(text):
            raise BuildError('the page has a src="@@...", which would pull a local file into it; remove it first')
        return DATA_IMAGE_RE.sub(take, text)

    return edit_parts(fragment, markup), images


def extract_page(page, out):
    """Write the fragment of a page and its images; without out, to a new temporary directory."""
    if out and out.resolve() == page.resolve():
        raise BuildError("--out would overwrite the page")
    fragment, settings = read_page(page.read_text(encoding="utf-8"))
    fragment, images = split_images(fragment)
    out = (out or Path(tempfile.mkdtemp(prefix="simple-doc-"), page.name)).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(fragment, encoding="utf-8")
    for path, data in images.items():
        (out.parent / path).parent.mkdir(exist_ok=True)
        (out.parent / path).write_bytes(data)
    result = {"fragment": str(out), "settings": settings}
    if images:
        result["images"] = [str(out.parent / path) for path in images]
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--extract", metavar="PAGE",
                    help="write the fragment of a built page to --out (default: a new temporary directory)")
    ap.add_argument("--update", metavar="PAGE",
                    help="rebuild a page from --in with its own settings; an option given here overrides one")
    ap.add_argument("--layout", choices=LAYOUTS, help="default: doc")
    ap.add_argument("--title")
    ap.add_argument("--subtitle")
    ap.add_argument("--lang", help="document language: ko (default) or en labels")
    ap.add_argument("--date", help="date shown under the title (default: today)")
    ap.add_argument("--in", dest="src", help="content fragment file")
    ap.add_argument("--out", help="output .html path (--update: default is the page itself)")
    ap.add_argument("--nav", action="append", default=[], help="multi only: file=label, once per file, in order")
    ap.add_argument("--offline", action="store_true", default=None,
                    help="carry the OpenUI bundle so the page opens without a connection (about 1.25 MB)")
    ap.add_argument("--allow-remote", action="store_true", default=None,
                    help="--offline only: keep files the page loads from the web, which the user agreed to")
    ap.add_argument("--no-check", action="store_true", help="skip the browser check (check_page.py)")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if a.extract and a.update:
        ap.error("--extract and --update are separate steps")
    if a.update and not a.src:
        ap.error("--update needs --in")
    if not (a.extract or a.update or (a.title and a.src and a.out)):
        ap.error("--title, --in and --out are required")
    try:
        if a.extract:
            print(json.dumps(extract_page(Path(a.extract), a.out and Path(a.out)), ensure_ascii=False))
            return 0
        out, src = Path(a.out or a.update), Path(a.src)
        settings = read_page(Path(a.update).read_text(encoding="utf-8"))[1] if a.update else {"layout": "doc"}
        given = {k: getattr(a, k) for k in ("layout", "title", "subtitle", "lang", "date", "offline", "allow_remote")}
        settings.update({k: v for k, v in given.items() if v is not None})
        if a.nav or settings["layout"] != "multi":
            settings["nav"] = parse_nav(a.nav)
        if settings.get("allow_remote") and not settings.get("offline"):
            ap.error("--allow-remote is only for --offline")
        page, stats = build(embed_images(src.read_text(encoding="utf-8"), src.parent), out_name=out.name, **settings)
        bundle = openui_payload() if "shared_bundle" in stats else None
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    if bundle:
        shared = out.parent / stats["shared_bundle"]
        shared.parent.mkdir(exist_ok=True)
        shared.write_text(bundle, encoding="utf-8")
    result = {"out": str(out.resolve()), "bytes": out.stat().st_size, "layout": settings["layout"], **stats}
    if not a.no_check:
        sys.dont_write_bytecode = True
        from check_page import check
        result["check"] = {k: v for k, v in check([out])[0].items() if k != "file"}
    print(json.dumps(result, ensure_ascii=False))
    return 1 if result.get("check", {}).get("ok") is False else 0


def self_test():
    from unittest import mock

    sample = """
<section>
  <h2>개요</h2>
  <script type="text/openui-lang">
root = Card([md])
md = MarkDownRenderer("첫 줄
둘째 줄 \\"인용\\"")
  </script>
  <section>
    <h3>세부</h3>
    <script type="text/openui-lang">root = Card([TextContent("x")])</script>
  </section>
</section>
<section><h2 id="fixed">개요</h2><script type="text/openui-lang">root = Card([TextContent("y")])</script></section>
"""
    tabs = """
<section data-tab="첫째"><h2>가</h2><script type="text/openui-lang">root = Card([TextContent("a")])</script></section>
<section data-tab="둘째"><h2>가</h2><h3>나</h3><script type="text/openui-lang">root = Card([TextContent("b")])</script></section>
"""

    def check(page):
        markup = re.sub(r"<script>.*?</script>", "", page, flags=re.S)  # leave out the inlined shell.js
        ids = set(re.findall(r'\bid="([^"]+)"', markup))
        hrefs = re.findall(r'href="#([^"]+)"', markup)
        missing = [h for h in hrefs if h not in ids]
        assert not missing, f"dangling anchors: {missing}"
        assert OPENUI_JS[1] in page and OPENUI_CSS[1] in page, "pinned CDN tags missing"
        assert 'name="viewport"' in page
        assert 'class="sd-theme"' in page and 'data-openui-theme' in page, "theme button missing"
        assert 'class="sd-toc-hide"' in page, "hide-contents button missing"

    page, stats = build(sample, "doc", "T", "a.html", date="2026-01-01")
    check(page)
    assert stats == {"headings": 3, "blocks": 3}, stats
    assert 'MarkDownRenderer("첫 줄\\n둘째 줄 \\"인용\\"")' in page, "newline in string not normalized"
    assert '<h2 id="개요">' in page and 'id="fixed"' in page
    toc = re.search(r'<nav id="sd-toc".*?</nav>', page, re.S).group(0)
    assert toc.count("<ul>") == 2 and toc.count("</ul>") == 2, toc
    assert toc.count("<li>") == toc.count("</li>") == 3, toc

    page, stats = build('<h2>a</h2><script type="text/openui-lang">root = Card([e, b])\n'
                        'e = EntityList([{left: "k", right: "v"}], "small")\n'
                        'b = Buttons([Button("go")])</script>', "doc", "T", "a.html")
    assert any("Buttons does not suit" in w for w in stats.get("warnings", [])), stats

    svg_block = '<script type="text/openui-lang">root = Card([TextContent("x")])</script>'
    _, stats = build('<h2>a</h2><figure><svg width="300" height="80"><rect width="10" height="10"/></svg></figure>'
                     + svg_block, "doc", "T", "a.html")
    assert any("svg has no viewBox" in w for w in stats.get("warnings", [])), stats
    page, stats = build('<h2>a</h2><figure><svg viewBox="0 0 300 80"><text>t</text></svg>'
                        '<figcaption>c</figcaption></figure>' + svg_block, "doc", "T", "a.html")
    assert "warnings" not in stats and '<svg width="18.75rem" height="5rem" viewBox="0 0 300 80">' in page, stats

    for layout in ("sections",):
        check(build(sample, layout, "T", "a.html")[0])

    page, stats = build(tabs, "tabs", "T", "a.html")
    check(page)
    assert page.count('class="sd-tab-panel"') == 2 and 'href="#tab-첫째"' in page
    assert 'id="가"' in page and 'id="가-2"' in page, "duplicate heading text must get distinct ids"

    nav = [("index.html", "개요"), ("a.html", "A"), ("b.html", "B")]
    page, _ = build(sample, "multi", "T", "a.html", nav=nav)
    check(page)
    assert 'href="a.html" aria-current="page"' in page
    assert 'class="sd-prev" href="index.html"' in page and 'class="sd-next" href="b.html"' in page

    for bad, why in [
        ('<h2 id="x">a</h2><h3 id="x">b</h3><script type="text/openui-lang">root = Card([])</script>', "duplicate id"),
        ('<h2>a</h2><script type="text/openui-lang">root = Card([TextContent("</script>")])</script>', "<\\/script>"),
        ('<h2>a</h2><script>alert(1)</script>', "only <script"),
        ('<h2>a</h2><script type="text/openui-lang">x = Card([])</script>', "no `root"),
        ('<h2>a</h2><script type="text/openui-lang">root = Card([TextContent("a)])</script>', "not closed"),
        ('<h2 onclick="x()">a</h2><script type="text/openui-lang">root = Card([])</script>', "on* handlers"),
        ('<h2>a</h2><script type="text/openui-lang">root = Card([Heading("x")])</script>', "unknown component Heading"),
        ('<h2>a</h2><script type="text/openui-lang">root = Card([a])\nb = TextContent("x")</script>', "undefined name(s): a"),
        ('<h2>a</h2><script type="text/openui-lang">root = Card([a])\na = TextContent("x")\nb = TextContent("y")</script>',
         "not reachable from root, so it would not render: b"),
    ]:
        try:
            build(bad, "doc", "T", "a.html")
        except BuildError as e:
            assert why in str(e), f"{why!r} not in {e}"
        else:
            raise AssertionError(f"expected an error for: {why}")
    try:
        build(sample, "tabs", "T", "a.html")
    except BuildError as e:
        assert "at least two" in str(e)
    else:
        raise AssertionError("tabs without data-tab must fail")

    with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, XDG_CACHE_HOME=str(Path(tmp, "cache"))):
        source, cached = Path(tmp, "x.js"), Path(tmp, "cache", "simple-doc", f"openui-{OPENUI_VERSION}", "x.js")
        file = source.as_uri(), "sha384-" + base64.b64encode(hashlib.sha384(b"pinned").digest()).decode()

        def refused():
            try:
                openui_file(*file)
            except BuildError as e:
                return str(e)
            raise AssertionError("expected a BuildError")

        build(sample, "doc", "T", "a.html")
        assert not Path(tmp, "cache").exists(), "only --offline uses the cache"
        source.write_bytes(b"changed")
        assert "pinned hash" in refused() and not Path(tmp, "cache").exists(), "a wrong file must not stay"
        source.write_bytes(b"pinned")
        assert openui_file(*file) == cached.read_bytes() == b"pinned"
        cached.write_bytes(b"pin")
        assert openui_file(*file) == cached.read_bytes() == b"pinned", "a damaged cache file must be replaced"
        assert list(cached.parent.iterdir()) == [cached], "temporary file left behind"
        source.unlink()
        assert openui_file(*file) == b"pinned", "a cached file needs no download"
        cached.unlink()
        err = refused()
        assert file[0] in err and str(cached) in err, err

        source.write_bytes(b"pinned")
        os.environ["XDG_CACHE_HOME"] = str(source)  # a file, so no directory can be made in it
        with contextlib.redirect_stderr(io.StringIO()) as err:
            assert openui_file(*file) == b"pinned"
        assert err.getvalue().count("\n") == 1 and "was not cached" in err.getvalue(), err.getvalue()

    home = Path.home() / ".cache"
    for platform, xdg, local, want in (("win32", "", "/local", Path("/local")), ("win32", "/xdg", "/local", Path("/xdg")),
                                       ("win32", "", "", home), ("linux", "", "/local", home), ("darwin", "", "", home)):
        with mock.patch.object(sys, "platform", platform), \
                mock.patch.dict(os.environ, XDG_CACHE_HOME=xdg, LOCALAPPDATA=local):
            assert cache_root() == want, (platform, xdg, local, cache_root())

    icon = re.search(r'replace\("([^"]+)"', (ASSETS / "offline.js").read_text(encoding="utf-8")).group(1)
    assert openui_file(*OPENUI_JS).count(icon.encode()) == 1, "offline.js no longer finds the icon address"

    page, stats = build(sample, "doc", "T", "a.html", offline=True)
    assert "cdn.jsdelivr.net" not in page and "window.sdOpenUI={css:" in page and "shared_bundle" not in stats, stats
    page, stats = build(sample, "multi", "T", "a.html", nav=nav, offline=True)
    assert stats["shared_bundle"] == f"index-asset/openui-{OPENUI_VERSION}.js", stats
    assert f'<script src="{stats["shared_bundle"]}"></script>' in page and len(page) < 100_000
    link = '<p><a href="https://example.com">x</a></p><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"></svg>'
    assert "warnings" not in build(sample + link, "doc", "T", "a.html", offline=True)[1]
    block = '<script type="text/openui-lang">root = Card([%s])</script>'
    assert "warnings" not in build(sample + block % 'CodeBlock("md", "say \\"hi\\" ![x](https://example.com/x.png)")',
                                   "doc", "T", "a.html", offline=True)[1], "a code sample loads nothing"
    for remote in ('<img alt="x" src="https://example.com/x.png">', "<img src=//example.com/x.png>",
                   '<svg viewBox="0 0 9 9"><image href="http://example.com/x.png"/></svg>',
                   '<p style="background:url(https://example.com/x.png)">x</p>',
                   block % 'MarkDownRenderer("![x](https://example.com/x.png)")',
                   block % 'ImageBlock("https://example.com/x.png")'):
        assert "warnings" not in build(sample + remote, "doc", "T", "a.html")[1]
        try:
            build(sample + remote, "doc", "T", "a.html", offline=True)
        except BuildError as e:
            assert str(e).endswith("//example.com/x.png"), e
        else:
            raise AssertionError(f"an offline page must stop at {remote}")
        page, stats = build(sample + remote, "doc", "T", "a.html", offline=True, allow_remote=True)
        assert len(stats["warnings"]) == 1 and "example.com/x.png" in stats["warnings"][0], stats
        assert '<style id="sd-openui-css" data-allow-remote>' in page

    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp, "c.html")
        src.write_text(sample, encoding="utf-8")
        assert main(["--title", "T", "--in", str(src), "--out", str(Path(tmp, "o.html")), "--no-check"]) == 0
        assert main(["--title", "T", "--in", str(src), "--out", str(Path(tmp, "a.html")), "--no-check", "--offline",
                     "--layout", "multi", "--nav", "index.html=I", "--nav", "a.html=A"]) == 0
        assert Path(tmp, f"index-asset/openui-{OPENUI_VERSION}.js").is_file(), "shared bundle not written"

    png = b"\x89PNG\r\n\x1a\n-not-a-real-image"
    rich = sample + r"""
<section><h2>그림 &amp; 코드</h2>
<figure><svg viewBox="0 0 300 80"><text>t</text></svg></figure>
<figure><img src="data:image/png;base64,%s" alt="a"></figure>
<script type="text/openui-lang">
// a comment keeps its \n
root = Card([c, d])
c = CodeBlock("python", "print('a\\n')\nprint('src=@@x.png@@')")
d = CodeBlock("diff", "@@ -1,2 +1,2 @@\n-a\n+b")
</script></section>
""" % base64.b64encode(png).decode()
    rich_tabs = tabs + '<section id="own" data-tab="A &amp; B" aria-label="x  y"><h2>다</h2></section>' + rich
    title = 'A & B "q" \'s\' <x>'
    for layout, offline, src in (("doc", False, rich), ("sections", False, rich), ("tabs", False, rich_tabs),
                                 ("multi", False, rich), ("doc", True, rich), ("multi", True, rich)):
        given = {"layout": layout, "title": title, "subtitle": "s & <t>", "lang": "en", "date": "2026-01-01",
                 "nav": [("a.html", 'A & "B"'), ("b.html", "B")] if layout == "multi" else None,
                 "offline": offline, "allow_remote": offline}
        page = build(src, out_name="a.html", **given)[0]
        fragment, settings = read_page(page)
        assert settings == given, settings
        assert build(fragment, out_name="a.html", **settings)[0] == page, f"{layout}: the round trip changed the page"
    assert '<section id="tab-첫째"' in read_page(build(rich_tabs, "tabs", "T", "a.html")[0])[0]
    assert "// a comment keeps its \\n\n" in fragment and "print('a\\\\n')\nprint(" in fragment, fragment
    assert "@@ -1,2 +1,2 @@\n-a\n+b" in fragment and '<svg viewBox="0 0 300 80">' in fragment, fragment
    page = build(fragment.replace(">그림 &amp; 코드</h2>", ">새 제목</h2>"), out_name="a.html", **settings)[0]
    assert '<h2 id="그림-코드">새 제목</h2>' in page and '<a href="#그림-코드">새 제목</a>' in page
    for bad in (page.replace('content="simple-doc"', 'content="x"'), page.replace('<div class="sd-content">\n', "<div>")):
        try:
            read_page(bad)
        except BuildError:
            pass
        else:
            raise AssertionError("a page that simple-doc did not write must be refused")

    def run(*argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([str(x) for x in argv])
        return code, json.loads(out.getvalue()) if code == 0 else err.getvalue()

    with tempfile.TemporaryDirectory() as tmp:
        src, page, fragment = Path(tmp, "c.html"), Path(tmp, "p.html"), Path(tmp, "f", "p.html")
        Path(tmp, "shot.png").write_bytes(png)
        src.write_text(re.sub(r'src="data:[^"]+"', 'src="@@shot.png@@"', rich), encoding="utf-8")
        assert run("--title", title, "--date", "2026-01-01", "--in", src, "--out", page, "--no-check")[0] == 0
        built = page.read_bytes()
        assert base64.b64encode(png) in built and b"shot.png" not in built
        code, result = run("--extract", page, "--out", fragment)
        assert code == 0 and result["fragment"] == str(fragment.resolve()) and result["settings"]["title"] == title
        assert [Path(x).read_bytes() for x in result["images"]] == [png], result
        assert "base64" not in fragment.read_text(encoding="utf-8")
        assert run("--update", page, "--in", fragment, "--no-check")[0] == 0
        assert page.read_bytes() == built, "the round trip through files changed the page"
        assert run("--update", page, "--in", fragment, "--title", "New", "--no-check")[0] == 0
        assert page.read_bytes() == built.replace(html.escape(title).encode(), b"New")

        built = page.read_bytes()
        text = fragment.read_text(encoding="utf-8")
        for bad in (text.replace("root = Card([md])", "root = Card([gone])"), text.replace(".png@@", ".key@@"),
                    text.replace(".png@@", "-missing.png@@"), re.sub('"(@@images.+?@@)"', r"'\1'", text)):
            assert bad != text
            fragment.write_text(bad, encoding="utf-8")
            assert run("--update", page, "--in", fragment, "--no-check")[0] == 1
            assert page.read_bytes() == built, "a failed update must leave the page alone"

        for mark in ('src="@@/etc/passwd@@"', "src='@@/etc/passwd@@'", 'SRC = "@@/etc/passwd@@"', "src=@@/etc/passwd@@"):
            page.write_text(build(sample + f"<img {mark}>", "doc", "T", "p.html")[0], encoding="utf-8")
            fragment.unlink(missing_ok=True)
            code, err = run("--extract", page, "--out", fragment)
            assert code == 1 and "local file" in err and not fragment.exists(), f"{mark} must be refused"

        page.write_text(build(sample, "doc", "T", "p.html")[0], encoding="utf-8")
        results = [run("--extract", page)[1] for _ in range(2)]
        dirs = [Path(r["fragment"]).parent for r in results]
        try:
            assert dirs[0] != dirs[1] and "images" not in results[0], results
            assert run("--update", page, "--in", dirs[0] / "p.html", "--no-check")[0] == 0
        finally:
            for d in dirs:
                shutil.rmtree(d)
    print("self-test passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
