#!/usr/bin/env python3
"""Open simple-doc pages in headless Chrome and report what a reader would see go wrong.

For each page it prints one JSON object: console errors (OpenUI parse and render
errors, uncaught errors, failed loads), OpenUI blocks that rendered nothing, and
elements that make the page wider than a phone (390px) or a desktop (1280px).
It only reads the page. The check is skipped, not failed, when no Chromium-family
browser is found or the OpenUI bundle cannot load (for example offline). A page
built with --offline is opened with the network off: a bundle that does not unpack
is an error, and so is anything it tries to load from the web (listed under
missing_offline), unless it was built with --allow-remote.

  check_page.py page.html [more.html ...]          check; exit 1 when any page fails
  check_page.py page.html --shot out.png           whole page (--width, --theme)
  check_page.py page.html --figures out.png        only the <figure>s, light and dark side by side
  check_page.py --self-test

Talks to the browser over --remote-debugging-pipe, so it needs only Python 3 on
Linux or macOS. Set SIMPLE_DOC_BROWSER to a browser path to pick one.
"""
import argparse
import base64
import contextlib
import io
import json
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

WIDTHS = (390, 1280)
HEIGHT = 900
BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge")
MAC_BROWSERS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
)

OFFLINE_MARK = 'id="sd-openui-css"'  # only pages built with --offline have this element

# Resolves once the page has loaded and the DOM has been quiet for 300ms (OpenUI renders after load,
# and on an offline page after sdReady).
SETTLE_JS = """new Promise(done => {
  const start = Date.now();
  const watch = () => {
    let last = Date.now();
    new MutationObserver(() => { last = Date.now(); })
      .observe(document, {subtree: true, childList: true, attributes: true, characterData: true});
    const t = setInterval(() => {
      if (Date.now() - last > 300 || Date.now() - start > 10000) { clearInterval(t); done(!!window.__OpenUI); }
    }, 50);
  };
  const ready = () => Promise.resolve(window.sdReady).then(watch);
  if (document.readyState === "complete") ready(); else addEventListener("load", ready);
})"""

PAGE_JS = """(() => ({
  empty: [...document.querySelectorAll(".sd-block")]
    .filter(b => !b.textContent.trim() && !b.querySelector("svg, img, canvas")).length,
  figures: document.querySelectorAll(".sd-content figure").length,
}))()"""

# Every tab panel is measured, not only the one on show. An element counts when it sticks out past the
# right edge and no ancestor clips or scrolls it; only the outermost such element is named.
OVERFLOW_JS = """(() => {
  const root = document.documentElement, vw = root.clientWidth;
  const panels = [...document.querySelectorAll(".sd-tab-panel")];
  const shown = panels.find(p => p.classList.contains("sd-active"));
  const clipped = e => {
    for (let a = e.parentElement; a && a !== document.body; a = a.parentElement)
      if (getComputedStyle(a).overflowX !== "visible") return true;
    return false;
  };
  const name = e => {
    const own = e.tagName.toLowerCase() + (e.id ? "#" + e.id : "") +
      [...e.classList].slice(0, 2).map(c => "." + c).join("");
    const sec = e.parentElement && e.parentElement.closest("section");
    const h = sec && (sec.id ? sec : sec.querySelector("h2[id], h3[id], h4[id]"));
    return h ? own + " (in #" + h.id + ")" : own;
  };
  let sw = 0;
  const out = [];
  for (const p of panels.length ? panels : [null]) {
    if (p) panels.forEach(q => q.classList.toggle("sd-active", q === p));
    const w = root.scrollWidth;
    sw = Math.max(sw, w);
    if (w <= vw + 1) continue;
    for (const e of document.body.querySelectorAll("*")) {
      const svg = e.closest("svg");
      if ((svg && svg !== e) || out.some(o => o.contains(e))) continue;
      if (e.getBoundingClientRect().right > vw + 1 && !clipped(e)) out.push(e);
    }
  }
  if (panels.length) panels.forEach(q => q.classList.toggle("sd-active", q === shown));
  return {vw, sw, elements: [...new Set(out.map(name))].slice(0, 8)};
})()"""

# Hides everything but the figures, stacked in one column; returns their bounding box in page pixels.
FIGURES_JS = """(() => {
  const figs = [...document.querySelectorAll(".sd-content figure")];
  if (!figs.length) return null;
  document.querySelectorAll(".sd-tab-panel").forEach(p => p.classList.add("sd-active"));
  document.body.classList.add("sd-toc-collapsed");
  const hide = n => {
    for (const c of n.children) {
      if (figs.includes(c)) continue;
      if (figs.some(f => c.contains(f))) hide(c); else c.style.setProperty("display", "none", "important");
    }
  };
  hide(document.body);
  scrollTo(0, 0);
  const rs = figs.map(f => f.getBoundingClientRect());
  const top = Math.min(...rs.map(r => r.top)), bottom = Math.max(...rs.map(r => r.bottom));
  const left = Math.min(...rs.map(r => r.left)), right = Math.max(...rs.map(r => r.right));
  return {x: Math.max(0, left - 8), y: Math.max(0, top - 8),
          width: Math.min(right + 8, document.documentElement.clientWidth) - Math.max(0, left - 8),
          height: bottom - top + 16};
})()"""


class Skip(Exception):
    """The check cannot run here; the page is neither passed nor failed."""


class BrowserGone(Skip):
    pass


def find_browser():
    override = os.environ.get("SIMPLE_DOC_BROWSER")
    if override is not None:
        found = shutil.which(override) or (override if os.access(override, os.X_OK) else None)
        if not found:
            raise Skip(f"SIMPLE_DOC_BROWSER={override} is not an executable browser")
        return found
    for name in BROWSERS:
        if shutil.which(name):
            return shutil.which(name)
    for path in MAC_BROWSERS:
        if os.access(path, os.X_OK):
            return path
    raise Skip("no Chrome, Chromium or Edge found (set SIMPLE_DOC_BROWSER to its path)")


class Browser:
    """Headless Chrome driven over the DevTools protocol on fds 3 (commands in) and 4 (replies out)."""

    def __init__(self):
        if os.name != "posix":
            raise Skip("the check runs on Linux and macOS only")
        exe = find_browser()
        self.profile = tempfile.mkdtemp(prefix="simple-doc-check-")
        cmd_r, self.cmd_w = os.pipe()
        self.out_r, out_w = os.pipe()

        def wire():
            import fcntl
            a, b = fcntl.fcntl(cmd_r, fcntl.F_DUPFD, 10), fcntl.fcntl(out_w, fcntl.F_DUPFD, 10)
            os.dup2(a, 3)
            os.dup2(b, 4)

        args = [exe, "--headless=new", "--remote-debugging-pipe", f"--user-data-dir={self.profile}",
                "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
                "--disable-extensions", "--mute-audio", "about:blank"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            args.insert(1, "--no-sandbox")
        try:
            self.proc = subprocess.Popen(args, close_fds=False, preexec_fn=wire, stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            shutil.rmtree(self.profile, ignore_errors=True)
            raise Skip(f"could not start {exe}: {e}")
        finally:
            os.close(cmd_r)
            os.close(out_w)
        self.buf, self.next_id, self.events = b"", 0, []

    def _read(self, deadline):
        while b"\0" not in self.buf:
            left = deadline - time.monotonic()
            if left <= 0 or not select.select([self.out_r], [], [], left)[0]:
                raise BrowserGone("the browser did not answer in time")
            data = os.read(self.out_r, 1 << 20)
            if not data:
                raise BrowserGone("the browser exited")
            self.buf += data
        msg, self.buf = self.buf.split(b"\0", 1)
        return json.loads(msg)

    def send(self, method, session=None, timeout=30, **params):
        self.next_id += 1
        msg = {"id": self.next_id, "method": method, "params": params}
        if session:
            msg["sessionId"] = session
        try:
            os.write(self.cmd_w, json.dumps(msg).encode() + b"\0")
        except OSError:
            raise BrowserGone("the browser exited")
        deadline = time.monotonic() + timeout
        while True:
            reply = self._read(deadline)
            if reply.get("id") == self.next_id:
                if "error" in reply:
                    raise RuntimeError(f"{method}: {reply['error'].get('message')}")
                return reply["result"]
            self.events.append(reply)

    def wait_event(self, method, session, timeout):
        deadline = time.monotonic() + timeout
        while True:
            for i, ev in enumerate(self.events):
                if ev.get("method") == method and ev.get("sessionId") == session:
                    return self.events.pop(i)
            self.events.append(self._read(deadline))

    def eval(self, session, expr, timeout=30):
        r = self.send("Runtime.evaluate", session, timeout, expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("text", "evaluate failed"))
        return r["result"].get("value")

    def tab(self, width):
        """A new blank tab at the given width; returns its session id."""
        target = self.send("Target.createTarget", url="about:blank")["targetId"]
        s = self.send("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        for domain in ("Page", "Runtime", "Log"):
            self.send(f"{domain}.enable", s)
        self.resize(s, width)
        return s

    def open(self, path, width, theme=None, fragment=""):
        """A new tab at the given width with the page loaded and rendered; returns its session id."""
        s = self.tab(width)
        if theme:
            self.send("Emulation.setEmulatedMedia", s, features=[{"name": "prefers-color-scheme", "value": theme}])
        offline = OFFLINE_MARK in Path(path).read_text(encoding="utf-8")
        if offline:
            self.send("Network.enable", s)
            self.send("Network.emulateNetworkConditions", s, offline=True, latency=0,
                      downloadThroughput=-1, uploadThroughput=-1)
        self.events.clear()
        self.send("Page.navigate", s, url=Path(path).resolve().as_uri() + fragment)
        self.wait_event("Page.loadEventFired", s, 30)
        if not self.eval(s, SETTLE_JS) and not offline:  # an offline page logs why, and that fails the check
            raise Skip("the OpenUI bundle did not load (offline, or the CDN is blocked)")
        return s

    def resize(self, session, width):
        self.send("Emulation.setDeviceMetricsOverride", session, width=width, height=HEIGHT,
                  deviceScaleFactor=1, mobile=False)

    def capture(self, session, clip):
        clip = {k: round(clip[k]) for k in ("x", "y", "width", "height")}
        clip["scale"] = 1
        return self.send("Page.captureScreenshot", session, format="png", clip=clip,
                         captureBeyondViewport=True)["data"]

    def close(self):
        try:
            self.send("Browser.close", timeout=5)
        except (Skip, RuntimeError):
            pass
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        os.close(self.cmd_w)
        os.close(self.out_r)
        shutil.rmtree(self.profile, ignore_errors=True)


def console_errors(events, session):
    out = []
    for ev in events:
        if ev.get("sessionId") != session:
            continue
        m, p = ev.get("method"), ev.get("params", {})
        if m == "Runtime.consoleAPICalled" and p.get("type") == "error":
            out.append(" ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", [])))
        elif m == "Runtime.exceptionThrown":
            d = p.get("exceptionDetails", {})
            out.append(d.get("exception", {}).get("description") or d.get("text", "uncaught error"))
        elif m == "Log.entryAdded" and p.get("entry", {}).get("level") == "error":
            e = p["entry"]
            out.append(f"{e.get('text', '')} {e.get('url', '')}".strip())
    return [x[:300] for x in dict.fromkeys(out)][:10]


def check_one(browser, path):
    s = browser.open(path, WIDTHS[-1])
    overflow = []
    for width in reversed(WIDTHS):
        if width != WIDTHS[-1]:
            browser.resize(s, width)
            browser.eval(s, "new Promise(r => setTimeout(r, 300))")
        o = browser.eval(s, OVERFLOW_JS)
        if o["sw"] > o["vw"] + 1:
            overflow.append({"width": width, "scroll_width": o["sw"], "elements": o["elements"]})
    stats = browser.eval(s, PAGE_JS)
    errors = console_errors(browser.events, s)
    offline = {}
    if browser.eval(s, 'document.getElementById("sd-openui-css") !== null'):
        missing = [e for e in errors if "net::ERR_INTERNET_DISCONNECTED" in e]
        errors = [e for e in errors if e not in missing]
        offline["missing_offline"] = [e.split()[-1] for e in missing]
    unexpected = offline.get("missing_offline") and not browser.eval(
        s, 'document.getElementById("sd-openui-css").hasAttribute("data-allow-remote")')
    browser.send("Target.closeTarget", targetId=browser.send("Target.getTargetInfo", s)["targetInfo"]["targetId"])
    overflow.sort(key=lambda o: o["width"])
    return {"file": str(path), "ok": not (errors or stats["empty"] or overflow or unexpected),
            "console_errors": errors, "empty_blocks": stats["empty"], "overflow": overflow,
            "figures": stats["figures"], **offline}


def check(paths):
    """One result per page; every page is skipped when the browser cannot run."""
    try:
        browser = Browser()
    except Skip as e:
        return [{"file": str(p), "ok": None, "skipped": str(e)} for p in paths]
    results = []
    try:
        for p in paths:
            try:
                results.append(check_one(browser, p))
            except Skip as e:
                results.append({"file": str(p), "ok": None, "skipped": str(e)})
                if isinstance(e, BrowserGone):
                    break
    finally:
        if browser:
            browser.close()
    done = {r["file"] for r in results}
    results += [{"file": str(p), "ok": None, "skipped": "the browser exited"} for p in paths if str(p) not in done]
    return results


def shoot(path, out, width, theme, figures):
    """Write a PNG of the whole page, or of its figures in light and dark side by side."""
    browser = Browser()
    try:
        s = browser.open(path, width)
        if not figures:
            browser.eval(s, f'document.documentElement.setAttribute("data-openui-theme", "{theme}")')
            height = browser.eval(s, "document.documentElement.scrollHeight")
            png = browser.capture(s, {"x": 0, "y": 0, "width": width, "height": height})
        else:
            shots = []
            for t in ("light", "dark"):
                browser.eval(s, f'document.documentElement.setAttribute("data-openui-theme", "{t}")')
                box = browser.eval(s, FIGURES_JS)
                if not box:
                    raise SystemExit("error: the page has no <figure>")
                browser.eval(s, "new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
                shots.append(browser.capture(s, box))
            # Chrome joins the two images, so no image library is needed.
            w, h = round(box["width"]), round(box["height"])
            browser.send("Page.navigate", s, url="about:blank")
            browser.wait_event("Page.loadEventFired", s, 10)
            browser.resize(s, 2 * w + 8)
            imgs = "".join(f'<img src="data:image/png;base64,{p}" width="{w}" height="{h}">' for p in shots)
            browser.eval(s, "document.body.outerHTML = " + json.dumps(
                f'<body style="margin:0;display:flex;gap:8px;background:#888">{imgs}</body>') +
                "; Promise.all([...document.images].map(i => i.decode()))")
            png = browser.capture(s, {"x": 0, "y": 0, "width": 2 * w + 8, "height": h})
    finally:
        browser.close()
    Path(out).write_bytes(base64.b64decode(png))
    return {"image": str(Path(out).resolve()), "bytes": Path(out).stat().st_size}


def self_test():
    """Builds pages with known faults and checks that each one is reported."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_page import build, main as build_main

    chosen = os.environ.get("SIMPLE_DOC_BROWSER")
    os.environ["SIMPLE_DOC_BROWSER"] = "/nonexistent/browser"
    r = check(["x.html"])[0]
    assert r["ok"] is None and "SIMPLE_DOC_BROWSER" in r["skipped"], r
    if chosen is None:
        del os.environ["SIMPLE_DOC_BROWSER"]
    else:
        os.environ["SIMPLE_DOC_BROWSER"] = chosen

    blk = '<script type="text/openui-lang">root = Card([TextContent("fine")])</script>'
    pages = {
        "good": ("doc", "<section><h2>A</h2>" + blk + '<figure><svg viewBox="0 0 200 40"><text x="8" y="24" '
                 'fill="currentColor">diagram</text></svg><figcaption>c</figcaption></figure></section>'),
        "args": ("doc", '<section><h2>A</h2><script type="text/openui-lang">root = Card([c])\n'
                 'c = Callout("Title", "info", "Body")</script></section>'),
        "wide": ("doc", '<section><h2>A</h2><p style="width:600px">wide</p><script type="text/openui-lang">'
                 'root = Card([CodeBlock("bash", "' + "x" * 200 + '")])</script></section>'),
        "tabs": ("tabs", '<section data-tab="One"><h2>A</h2>' + blk + '</section><section data-tab="Two">'
                 '<h2>B</h2><div style="width:700px">wide</div>' + blk + '</section>'),
    }
    sources = ('<h2>A</h2><script type="text/openui-lang">root = Card([TextContent("a [1]")], '
               '[{title: "t", sourceName: "s", url: "https://example.com"}])</script>')
    offline = {
        "off-good": ("doc", sources),
        "off-image": ("doc", '<h2>A</h2><script type="text/openui-lang">'
                      'root = Card([MarkDownRenderer("text ![x](https://example.com/x.png)")])</script>'),
        "off-multi": ("multi", sources),
        "off-lost": ("multi", sources),  # its bundle file is not there
    }
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for name, (layout, frag) in pages.items():
            paths.append(Path(tmp, name + ".html"))
            paths[-1].write_text(build(frag, layout, name, paths[-1].name)[0], encoding="utf-8")
        for name, (layout, frag) in offline.items():
            src, out = Path(tmp, "fragment"), Path(tmp, name, name + ".html")
            src.write_text(frag, encoding="utf-8")
            nav = ["--nav", f"{out.name}=A", "--nav", "b.html=B"] if layout == "multi" else []
            with contextlib.redirect_stdout(io.StringIO()):
                assert build_main(["--offline", "--allow-remote", "--no-check", "--layout", layout, "--title", name,
                                   "--in", str(src), "--out", str(out), *nav]) == 0
            paths.append(out)
        paths.append(Path(tmp, "off-image", "not-agreed.html"))  # the same page without the user's consent
        paths[-1].write_text(paths[-4].read_text(encoding="utf-8").replace(" data-allow-remote>", ">", 1),
                             encoding="utf-8")
        shutil.rmtree(Path(tmp, "off-lost", "off-lost-asset"))
        res = dict(zip([*pages, *offline, "not-agreed"], check(paths)))
        if res["off-good"]["ok"] is not None:
            # A link to a heading lands on it although the blocks above it render later.
            part = "".join(f'<h2 id="s%d{i}">S</h2>' + blk.replace("fine", "word " * 600) for i in range(9))
            browser = Browser()
            try:
                for layout in ("doc", "tabs"):
                    deep = Path(tmp, f"deep-{layout}.html")
                    frag = "".join(f'<section data-tab="T{n}">{part % ((n,) * 9)}</section>' for n in (1, 2))
                    if layout == "doc":
                        frag = frag.replace(' data-tab="T1"', "").replace(' data-tab="T2"', "")
                    deep.write_text(build(frag, layout, "deep", deep.name, offline=True)[0], encoding="utf-8")
                    for width in WIDTHS:
                        s = browser.open(deep, width, fragment="#s26")
                        seen = browser.eval(s, """(() => {
                          const h = document.getElementById("s26"), r = h.getBoundingClientRect();
                          return {top: r.top, shown: document.elementFromPoint(r.left + 4, r.top + 4) === h,
                                  loading: !!document.querySelector(".sd-loading")};
                        })()""")
                        assert seen["shown"] and seen["top"] < 140 and not seen["loading"], (layout, width, seen)
                # Where the body cannot load, the loading notice is painted in its place, without the headings.
                no_scripts = ("Emulation.setScriptExecutionDisabled", {"value": True})
                for name, (method, params) in (
                    ("good.html", no_scripts),
                    ("off-good/off-good.html", no_scripts),
                    ("good.html", ("Network.setBlockedURLs", {"urls": ["https://*"]})),
                    ("good.html", ("Fetch.enable", {"patterns": [{"urlPattern": "https://*"}]})),  # never answers
                ):
                    s = browser.tab(WIDTHS[0])
                    browser.send("Network.enable", s)
                    browser.send(method, s, **params)
                    browser.send("Page.navigate", s, url=Path(tmp, name).as_uri())
                    time.sleep(1)
                    seen = browser.eval(s, """(() => {
                      const r = document.querySelector(".sd-loading")?.getBoundingClientRect();
                      const shown = e => e.checkVisibility({visibilityProperty: true});
                      return {painted: performance.getEntriesByName("first-paint").length, top: r?.top, height: r?.height,
                              headings: [...document.querySelectorAll("h2, .sd-toc li")].filter(shown).length};
                    })()""")
                    assert seen["painted"] and seen.get("height") and seen["top"] < 300 and not seen["headings"], (
                        name, method, seen)
            finally:
                browser.close()
    if res["off-good"]["ok"] is not None:  # needs the browser; the network only filled the OpenUI cache
        assert res["off-good"]["ok"] is True, res["off-good"]
        assert res["off-multi"]["ok"] is True, res["off-multi"]
        for name, ok in (("off-image", True), ("not-agreed", False)):
            assert res[name]["ok"] is ok, res[name]
            assert res[name]["missing_offline"] == ["https://example.com/x.png"], res[name]
        assert any("OpenUI copy did not load" in e for e in res["off-lost"]["console_errors"]), res["off-lost"]
    if res["good"].get("skipped"):
        print(f"self-test skipped the browser checks: {res['good']['skipped']}")
        return 0
    assert res["good"]["ok"] is True and res["good"]["figures"] == 1, res["good"]
    assert res["args"]["ok"] is False and res["args"]["empty_blocks"] == 1, res["args"]
    assert any("OpenUI block 1" in e and "variant" in e for e in res["args"]["console_errors"]), res["args"]
    wide = res["wide"]
    assert [o["width"] for o in wide["overflow"]] == [390], wide
    assert wide["overflow"][0]["elements"] == ["p (in #a)"], wide  # the long CodeBlock scrolls in its own box
    assert [o["elements"] for o in res["tabs"]["overflow"]] == [["div (in #tab-two)"]], res["tabs"]
    print("self-test passed")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("pages", nargs="*")
    ap.add_argument("--shot", metavar="PNG", help="screenshot of the whole page (one page only)")
    ap.add_argument("--figures", metavar="PNG", help="screenshot of the figures only, light and dark")
    ap.add_argument("--width", type=int, help="viewport width for --shot (1280) or --figures (390)")
    ap.add_argument("--theme", choices=("light", "dark"), default="light", help="--shot only")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.pages:
        ap.error("give at least one page")
    missing = [x for x in a.pages if not Path(x).is_file()]
    if missing:
        ap.error(f"no such file: {', '.join(missing)}")
    if a.shot or a.figures:
        if len(a.pages) != 1 or (a.shot and a.figures):
            ap.error("--shot or --figures takes exactly one page")
        try:
            out = shoot(a.pages[0], a.shot or a.figures, a.width or (390 if a.figures else 1280), a.theme,
                        bool(a.figures))
        except Skip as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        print(json.dumps(out, ensure_ascii=False))
        return 0
    results = check(a.pages)
    print(json.dumps(results, ensure_ascii=False))
    return 1 if any(r["ok"] is False for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
