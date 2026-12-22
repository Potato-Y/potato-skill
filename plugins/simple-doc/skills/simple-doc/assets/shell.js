/* simple-doc shell: renders the OpenUI blocks and drives the table of contents,
   the mobile drawer and the tabs. Inlined by build_page.py; runs after the
   deferred OpenUI bundle, or without it when the bundle could not load. */
(function () {
  var d = document, html = d.documentElement, body = d.body;
  html.classList.add("sd-js");

  function mountBlocks() {
    var O = window.__OpenUI;
    var blocks = d.querySelectorAll('script[type="text/openui-lang"]');
    Array.prototype.forEach.call(blocks, function (s, i) {
      var host = d.createElement("div");
      host.className = "sd-block";
      s.parentNode.insertBefore(host, s.nextSibling);
      var src = s.textContent.trim();
      if (!O) {
        // The body needs the OpenUI bundle; keep the content readable without it.
        var box = d.createElement("div"), p = d.createElement("p"), pre = d.createElement("pre");
        box.className = "sd-offline";
        p.textContent = body.getAttribute("data-offline");
        pre.textContent = src;
        box.appendChild(p);
        box.appendChild(pre);
        host.replaceWith(box);
        return;
      }
      O.createRoot(host).render(O.React.createElement(O.Renderer, {
        response: src,
        library: O.openuiChatLibrary,
        publishObservability: false,
        onError: function (errors) {
          if (errors && errors.length) console.error("[simple-doc] OpenUI block " + (i + 1) + ": " + errors.map(function (e) {
            return [e.component, e.statementId, e.path, e.message || e.code].filter(Boolean).join(" ");
          }).join(" | "));
        }
      }));
    });
    // React mounts the blocks later, and Tabs or Accordion can mount a CodeBlock on demand.
    if (O) new MutationObserver(labelCopyButtons).observe(body, { childList: true, subtree: true });
    holdTarget();
  }

  // A link to page.html#heading: the browser scrolls there before the blocks render, and they then push the
  // heading away. Keep it in place while the page grows, until the reader scrolls.
  function holdTarget() {
    var t = target();
    if (!t || !window.ResizeObserver) return;
    var ro = new ResizeObserver(function () { t.scrollIntoView({ behavior: "instant" }); });
    var stop = function () { ro.disconnect(); };
    ro.observe(d.querySelector(".sd-content"));
    ["wheel", "touchstart", "pointerdown", "keydown"].forEach(function (type) {
      window.addEventListener(type, stop, { once: true, passive: true });
    });
    setTimeout(stop, 5000);
  }

  // CodeBlock's copy button: base.css shows data-lang, the block's language, in place of the icon.
  function labelCopyButtons() {
    Array.prototype.forEach.call(d.querySelectorAll(".openui-code-block-copy-button:not([data-lang])"), function (b) {
      var code = b.parentNode.querySelector("code");
      var m = code && /(?:^|\s)language-(\S+)/.exec(code.className);
      if (m) b.setAttribute("data-lang", m[1]);
    });
  }

  // Tabs: a link to any element inside a tab panel opens that panel first.
  var panels = d.querySelectorAll(".sd-tab-panel");
  var tabs = d.querySelectorAll(".sd-tabbar a");
  function showTabFor(el) {
    var panel = el && el.closest ? el.closest(".sd-tab-panel") : null;
    if (!panel) return false;
    Array.prototype.forEach.call(panels, function (p) { p.classList.toggle("sd-active", p === panel); });
    Array.prototype.forEach.call(tabs, function (a) {
      a.setAttribute("aria-selected", decodeURIComponent(a.hash.slice(1)) === panel.id ? "true" : "false");
    });
    return true;
  }
  function target() {
    var id = decodeURIComponent(location.hash.slice(1));
    return id ? d.getElementById(id) : null;
  }
  if (panels.length) {
    var t0 = target();
    if (!showTabFor(t0)) showTabFor(panels[0]);
    window.addEventListener("hashchange", function () {
      var t = target();
      if (showTabFor(t)) t.scrollIntoView();
    });
  }

  // Contents panel: a drawer on phones, a column that can be hidden on desktops.
  var menu = d.querySelector(".sd-menu");
  var hide = d.querySelector(".sd-toc-hide");
  var desktop = window.matchMedia("(min-width: 960px)");
  function setOpen(open) {
    body.classList.toggle("sd-toc-open", open);
    if (menu) menu.setAttribute("aria-expanded", open ? "true" : "false");
  }
  function setCollapsed(collapsed) {
    body.classList.toggle("sd-toc-collapsed", collapsed);
    if (menu) menu.setAttribute("aria-expanded", collapsed ? "false" : "true");
    var next = collapsed ? menu : hide;
    if (next) next.focus();
  }
  if (menu) menu.addEventListener("click", function () {
    if (desktop.matches) setCollapsed(false);
    else setOpen(!body.classList.contains("sd-toc-open"));
  });
  if (hide) hide.addEventListener("click", function () {
    if (desktop.matches) setCollapsed(true);
    else setOpen(false);
  });
  var backdrop = d.querySelector(".sd-backdrop");
  if (backdrop) backdrop.addEventListener("click", function () { setOpen(false); });
  d.addEventListener("keydown", function (e) { if (e.key === "Escape") setOpen(false); });
  var toc = d.querySelector(".sd-toc");
  if (toc) toc.addEventListener("click", function (e) { if (e.target.closest("a")) setOpen(false); });

  // Theme button: switch to the opposite of what is showing now and remember it.
  var themeBtn = d.querySelector(".sd-theme");
  if (themeBtn) themeBtn.addEventListener("click", function () {
    var cur = html.getAttribute("data-openui-theme") ||
      (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    var next = cur === "dark" ? "light" : "dark";
    html.setAttribute("data-openui-theme", next);
    try { localStorage.setItem("sd-theme", next); } catch (e) { /* storage blocked: the choice lasts for this visit */ }
  });

  // Highlight the heading being read.
  var links = {};
  Array.prototype.forEach.call(d.querySelectorAll(".sd-toc a[href^='#']"), function (a) {
    links[decodeURIComponent(a.getAttribute("href").slice(1))] = a;
  });
  var current = null;
  function activate(id) {
    var a = links[id];
    if (!a || a === current) return;
    if (current) current.removeAttribute("aria-current");
    current = a;
    a.setAttribute("aria-current", "true");
  }
  var heads = d.querySelectorAll(".sd-content h2[id], .sd-content h3[id], .sd-content h4[id], .sd-tab-panel[id]");
  if ("IntersectionObserver" in window && heads.length) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) activate(en.target.id); });
    }, { rootMargin: "0px 0px -70% 0px" });
    Array.prototype.forEach.call(heads, function (h) { io.observe(h); });
  }

  if (window.sdReady) window.sdReady.then(mountBlocks); // offline page: offline.js unpacks the bundle first
  else if (d.readyState === "loading") d.addEventListener("DOMContentLoaded", mountBlocks);
  else mountBlocks();
})();
