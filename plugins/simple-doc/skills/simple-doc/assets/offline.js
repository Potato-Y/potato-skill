/* simple-doc offline: unpacks the OpenUI copy that travels with the page (build_page.py --offline).
   window.sdOpenUI = {css, js} holds the two files as base64 gzip, set inline or by the file a multi
   document shares. shell.js renders the blocks once window.sdReady resolves, unpacked or not. */
window.sdReady = Promise.resolve().then(function () {
  function unpack(b64) {
    var bytes = Uint8Array.from(atob(b64), function (c) { return c.charCodeAt(0); });
    return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
  }
  if (!window.sdOpenUI) throw new Error("its file is missing");
  return Promise.all([unpack(window.sdOpenUI.css), unpack(window.sdOpenUI.js)]);
}).then(function (files) {
  document.getElementById("sd-openui-css").textContent = files[0];
  var s = document.createElement("script");
  // Card sources ask Google for each site's icon; with an empty address OpenUI shows its own globe icon.
  s.textContent = files[1].replace("https://www.google.com/s2/favicons?sz=128&domain=${new URL(e).hostname}", "");
  document.head.appendChild(s);
}).catch(function (e) {
  console.error("[simple-doc] the page's OpenUI copy did not load: " + e.message);
});
