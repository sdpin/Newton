# Rendering (math/markdown/chemistry) and PDF: decisions

Researched 2026-12-30. **V** = VERIFIED (checked on this machine or in a primary source), **U** = UNVERIFIED.
Downloaded packages were only listed or read, never run. PySide6 is not installed, so no PySide6 snippet has been run.

## Decisions
1. Chat = **one** QtWebEngine view for the whole conversation (never one per message), created on first use.
2. **KaTeX 0.19.5 + its mhchem contrib, markdown-it 15.3.0, DOMPurify 3.5.2**, vendored with SHA-256 pins. No CDN, no build step, no MathJax or native Qt math.
3. Math is cut out by our own scanner **before** markdown parsing (no math plugin), and typeset into text nodes **after** sanitising.
4. Lock the view down with **all** of: Chromium dead proxy + WebRTC policy, custom `app://` scheme, CSP, request interceptor, navigation deny. CSP alone leaks (tested).
5. PDF: **QtPdf** to render, **pypdfium2** for text with coordinates, **Tesseract** for scans. **No PyMuPDF** (AGPL). pypdf not needed yet.
6. Before building, the user should run a full upgrade: installed qt6-webengine is 6.140.0-2, the repo has 6.140.1-1 (V).

Why KaTeX: synchronous rendering and small (js 273 KB, mhchem 34 KB, css 25 KB, woff2 260 KB; V, npm tarball); "faster than MathJax" is U (not benchmarked). MathJax 4.1.3 (Apache-2.0, Arch repos, about 20 MB; V) covers more TeX: fallback if real answers hit gaps. Native: no math found in `QTextDocument` markdown; matplotlib mathtext lacks mhchem and images break selection and streaming (U).

## Cost on this machine
Measured with system `/usr/lib/qt6/bin/qml`, offscreen (software, no GPU), trivial pages, summed PSS (V). KaTeX content and the Wayland GPU path will add to it (U).

| Case | PSS |
|---|---|
| Plain Qt Quick window / with QtPdf showing a one-page text PDF | 16 / 24 MB |
| One WebEngine view (5 processes) / two views | 211-218 MB (one outlier 145) / 222-224 MB |
| View set to `Discarded` | 153-157 MB |
| `--disable-gpu` / plus `--renderer-process-limit=1 --in-process-gpu` | 211 / 208 MB (no real gain offscreen) |
| `--single-process` | 181 MB, **do not use**: removes renderer isolation |

Warm start to page loaded: 0.4-0.5 s against 0.05 s plain (V); cold start is longer (U). The renderer process runs under seccomp by default (V): never pass `--no-sandbox`.

Keep it low: create the view when the chat is first shown; `Frozen` when hidden, `Discarded` after some minutes (Python holds history and replays it); repaint at most every 80 ms; cap the DOM at about 50 messages; `content-visibility:auto`; open PDFs in QtPdf, not the web view.

## Delimiters and streaming
LLMs emit `$ $`, `$$ $$`, `\( \)`, `\[ \]`, bare `\begin{align}`, and bare `\ce{}`/`\pu{}`. markdown-it would eat `\(`, `_`, `*`, and split table cells on `|`, hence placeholders. `$` follows the Pandoc rule (no space inside the delimiters, no digit after the closer), so "$5 and $10" stays text. Unclosed math is never sent to KaTeX: it shows as dim raw text until closed. Finished blocks are frozen; only the last block is redrawn; one full re-render at the end.

`scan.js`: **V**, 21 cases plus every prefix of a long reply under Node 26 (17.7 k chars scanned in 5-32 ms).
```js
const ENV = /^\\begin\{(equation|align|gather|multline|alignat|cases|matrix|[pbBvV]matrix|array)(\*?)\}/;
function braceEnd(s, i) {               // i at "{"; index after matching "}" or -1
  for (let d = 0; i < s.length; i++) {
    if (s[i] === "\\") { i++; continue; }
    if (s[i] === "{") d++; else if (s[i] === "}" && --d === 0) return i + 1;
  }
  return -1;
}
function dollarEnd(s, i) {              // closer of inline $ (pandoc rule), same paragraph
  for (let j = i + 1; j < s.length; j++) {
    if (s[j] === "\\") { j++; continue; }
    if (s[j] === "\n" && s[j + 1] === "\n") return -2;
    if (s[j] === "$") return !/\s/.test(s[j - 1]) && !/\d/.test(s[j + 1] || "") ? j : -2;
  }
  return -1;
}
function protect(src, final = false) {
  const s = src.replace(/[\uE000\uE001]/g, ""), math = [];
  let out = "", i = 0, stable = 0, pending = "";
  const put = (tex, display, end) => { out += `\uE000${math.push({ tex, display, raw: s.slice(i, end) }) - 1}\uE001`; i = end; };
  const copy = end => { out += s.slice(i, end); i = end; };
  while (i < s.length) {
    const rest = s.slice(i, i + 40), bol = i === 0 || s[i - 1] === "\n";
    const fence = bol && /^ {0,3}(`{3,}|~{3,})/.exec(rest);
    if (fence) {
      const re = new RegExp(`\\n {0,3}${fence[1][0]}{${fence[1].length},}[ \\t]*(?=\\n|$)`, "g");
      re.lastIndex = i + fence[0].length;
      const m = re.exec(s);
      copy(m ? re.lastIndex : s.length); continue;
    }
    if (s[i] === "`") {
      const run = /^`+/.exec(s.slice(i))[0], re = new RegExp(`(?<!\`)${run}(?!\`)`, "g");
      re.lastIndex = i + run.length;
      const m = re.exec(s);
      copy(m && !s.slice(i, m.index).includes("\n\n") ? re.lastIndex : i + run.length); continue;
    }
    if (s.startsWith("\n\n", i)) { copy(i + 2); stable = i; continue; }
    let open = null, close = null, m;
    if (rest.startsWith("\\[")) [open, close] = ["\\[", "\\]"];
    else if (rest.startsWith("\\(")) [open, close] = ["\\(", "\\)"];
    else if (rest.startsWith("$$")) [open, close] = ["$$", "$$"];
    if (open) {
      const j = s.indexOf(close, i + 2);
      if (j >= 0) { put(s.slice(i + 2, j), open !== "\\(", j + 2); continue; }
      if (!final) { pending = s.slice(i); break; }
      copy(i + 2); continue;
    }
    if ((m = ENV.exec(rest))) {
      const tag = `\\end{${m[1]}${m[2]}}`, j = s.indexOf(tag, i);
      if (j >= 0) { put(s.slice(i, j + tag.length), true, j + tag.length); continue; }
      if (!final) { pending = s.slice(i); break; }
    }
    if (/^\\(ce|pu)\{/.test(rest)) {
      const e = braceEnd(s, i + 3);
      if (e > 0) { put(s.slice(i, e), false, e); continue; }
      if (!final) { pending = s.slice(i); break; }
    }
    if (s[i] === "\\") { copy(i + 2); continue; }   // \$ and \\ stay literal
    if (s[i] === "$" && i + 1 === s.length && !final) { pending = "$"; break; }
    if (s[i] === "$" && /\S/.test(s[i + 1] || "")) {
      const j = dollarEnd(s, i);
      if (j >= 0) { put(s.slice(i + 1, j), false, j + 1); continue; }
      if (j === -1 && !final) { pending = s.slice(i); break; }
    }
    copy(i + 1);
  }
  return { text: out, math, pending, stable };
}
```
`chat.js`, per message (**U**, libraries not run). Load order: katex, mhchem, markdown-it (`dist/browser/markdown-it.umd.min.js`), DOMPurify, scan, chat.
```js
const md = markdownit({html: false, linkify: false, typographer: false}).disable("image");
const CLEAN = {USE_PROFILES: {html: true}, FORBID_TAGS: ["img", "form", "input", "button", "style"], RETURN_DOM_FRAGMENT: true};
const TEX = {throwOnError: false, trust: false, strict: "ignore", maxSize: 20, maxExpand: 500};
function typeset(root, math) {               // text nodes only: never string-replace into HTML
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), nodes = [];
  while (w.nextNode()) if (w.currentNode.data.includes("\uE000")) nodes.push(w.currentNode);
  for (const n of nodes) {
    const code = n.parentElement?.closest("pre,code");
    n.replaceWith(...n.data.split(/\uE000(\d+)\uE001/).map((p, k) => {
      if (!(k % 2)) return document.createTextNode(p);
      if (code) return document.createTextNode(math[p].raw);
      const el = document.createElement("span");
      katex.render(math[p].tex, el, {...TEX, displayMode: math[p].display});
      return el;
    }));
  }
}
function render(src, final) {
  const {text, math, pending} = protect(src, final), frag = DOMPurify.sanitize(md.render(text), CLEAN);
  typeset(frag, math);
  if (pending) {
    const blocks = frag.querySelectorAll("p,li,h1,h2,h3");
    const inline = !/^(\$\$|\\\[|\\begin)/.test(pending) && !/\n\n$/.test(text) && blocks.length;
    (inline ? blocks[blocks.length - 1] : frag).append(Object.assign(document.createElement("span"),
      {className: "pending", textContent: (/\s$/.test(text) ? " " : "") + pending}));
  }
  return frag;
}
let src = "", done = 0, timer = 0;            // committed, tail = two child divs of the message
function onDelta(s) { src += s.replace(/[\r\uE000\uE001]/g, ""); timer ||= setTimeout(paint, 80); }
function paint() {
  timer = 0;
  const cut = protect(src.slice(done)).stable;
  if (cut) { committed.append(render(src.slice(done, done + cut), true)); done += cut; }
  tail.replaceChildren(render(src.slice(done), false));
}
function onFinished() { clearTimeout(timer); timer = 0; committed.replaceChildren(render(src, true)); tail.replaceChildren(); }
```
Use KaTeX >= 0.18.2, DOMPurify >= 3.5.0, markdown-it >= 15.0.3 (advisories, V). 0.19.5 and 15.3.0 are under 2 days old: soak before release.

## Security
Leak test: system QtWebEngine, hostile page with script allowed, loopback listeners (**V**):

| Setup | What still reached the listener |
|---|---|
| No CSP | stylesheet, image, fetch, WebSocket, navigation, WebRTC UDP |
| Strict CSP | **preconnect TCP, navigation, WebRTC UDP** |
| Strict CSP + reject navigation | **preconnect TCP, WebRTC UDP** |
| `--proxy-server` dead + bypass `<-loopback>` + WebRTC policy (with or without CSP) | nothing |

Not tested: DNS lookups by hostname (U), `app://` working alongside the proxy flags (U).

Python side (**U**; API names checked against 6.12.1 `.pyi` stubs):
```python
import os
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = ("--proxy-server=127.0.0.1:1 --proxy-bypass-list=<-loopback> "
    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp")   # overwrite, never append
os.environ.pop("QTWEBENGINE_REMOTE_DEBUGGING", None)
from PySide6.QtCore import Qt, QBuffer, QIODevice, QUrl, Signal
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineCore import *
S = QWebEngineUrlScheme(b"app"); S.setSyntax(QWebEngineUrlScheme.Syntax.Host)
S.setFlags(QWebEngineUrlScheme.Flag.SecureScheme | QWebEngineUrlScheme.Flag.CorsEnabled)  # not Local, not CSP-ignored
QWebEngineUrlScheme.registerScheme(S)                                    # before QApplication
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)  # lets widgets import lazily

class Assets(QWebEngineUrlSchemeHandler):       # files: {"/index.html": (b"text/html", bytes)} fixed at startup
    def __init__(self, files, parent): super().__init__(parent); self.files = files
    def requestStarted(self, job):
        url, hit = job.requestUrl(), self.files.get(job.requestUrl().path())   # exact allowlist, no disk paths
        if url.host() != "ui" or bytes(job.requestMethod()) != b"GET" or not hit:
            return job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
        buf = QBuffer(job); buf.setData(hit[1]); buf.open(QIODevice.OpenModeFlag.ReadOnly)
        job.reply(hit[0], buf)
class Gate(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info): info.block(info.requestUrl().scheme() != "app")
class ChatPage(QWebEnginePage):
    linkClicked = Signal(QUrl)        # ask the user, showing the full URL (it can carry data out)
    def acceptNavigationRequest(self, url, kind, main_frame):
        if url.scheme() == "app" and url.host() == "ui": return True
        if kind == QWebEnginePage.NavigationType.NavigationTypeLinkClicked: self.linkClicked.emit(url)
        return False
    def createWindow(self, kind): return None
def make_view(files, bridge, app):                     # called on first use of the chat
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebChannel import QWebChannel
    view, profile = QWebEngineView(), QWebEngineProfile(app)   # unnamed = off-the-record; must outlive page
    profile.installUrlSchemeHandler(b"app", Assets(files, profile))
    profile.setUrlRequestInterceptor(Gate(profile))
    page = ChatPage(profile, view); A = QWebEngineSettings.WebAttribute
    for a in (A.JavascriptCanOpenWindows, A.JavascriptCanAccessClipboard, A.LocalContentCanAccessRemoteUrls,
              A.LocalContentCanAccessFileUrls, A.PluginsEnabled, A.PdfViewerEnabled, A.DnsPrefetchEnabled,
              A.NavigateOnDropEnabled, A.HyperlinkAuditingEnabled, A.LocalStorageEnabled, A.WebGLEnabled,
              A.ScreenCaptureEnabled, A.FullScreenSupportEnabled, A.ErrorPageEnabled):
        page.settings().setAttribute(a, False)
    page.settings().setAttribute(A.WebRTCPublicInterfacesOnly, True)
    page.permissionRequested.connect(lambda p: p.deny())
    channel = QWebChannel(page); channel.registerObject("bridge", bridge); page.setWebChannel(channel)
    view.setPage(page); view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu); view.setAcceptDrops(False)
    view.load(QUrl("app://ui/index.html")); return view
```
- `index.html` first element: `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; font-src 'self'; img-src 'self'; connect-src 'none'; form-action 'none'; base-uri 'none'">` (KaTeX needs inline style attributes; `'self'` matching `app://ui` is U).
- Serve `qwebchannel.js` through the handler too (read `QFile(":/qtwebchannel/qwebchannel.js")`). Bridge is the whole attack surface: signals `delta(id,text)`, `finished(id)`; slots `ready()`, `copy(text)`, nothing with paths, URLs or commands. Never build `runJavaScript` strings from model text.
- Keep API calls and keys in Python. The proxy flag affects Chromium only; do not call `QNetworkProxy.setApplicationProxy`, which may override it (U).

## PDF
- `QtPdf.abi3.so` and `QtPdfWidgets.abi3.so` are in Arch `pyside6` 6.12.1-2 (V, file list). They need `libQt6Pdf.so.6`, owned by **qt6-webengine** (V; installed). pyside6 lists it only as an optional dependency, so declare it.
- Do not rely on `QPdfView` for selection: its API has no selection or view-to-page mapping (V, stubs). Use our own page widget with `QRubberBand`.
- `getSelection(page,start,end)` hit-tests two characters; it is not a rectangle query, and each call reloads the page (V, dev-branch source; see also PYSIDE-2881). So get text geometry from pypdfium2.
- PDFium is not thread-safe: call pypdfium2 from one worker thread (V, its README); QtPdf has its own mutex (V, source). The two PDFium copies should not clash: libQt6Pdf exports no `FPDF*` symbols (V; run together: U).
- pypdfium2 5.16.1 wheel is `py3-none` (fine on 3.14), 8.5 MB library, not in Arch repos (V). Use a venv with `--system-site-packages`.
- Ask about a region: send the **cropped image** to a vision model, with extracted text as a hint (math text layers are often garbled: U). Render visible pages only; an A4 page at 150 dpi is about 9 MB.
- Scans: Tesseract 5.5.5 is present but only `afr` and `osd` data (V). Ship `eng.traineddata` or require `tesseract-data-eng`.

Crop (**U**; coordinates in points, top-left origin; divide widget coordinates by the display scale; rotated pages need testing, the Qt clip path ignores rotation):
```python
def crop(doc, page, r, dpi=200):               # doc: QPdfDocument, r: QRectF in points
    k = dpi / 72
    clip = QRectF(r.x()*k, r.y()*k, r.width()*k, r.height()*k).toAlignedRect()
    opt = QPdfDocumentRenderOptions()
    opt.setScaledSize((doc.pagePointSize(page) * k).toSize()); opt.setScaledClipRect(clip)
    return doc.render(page, clip.size(), opt)  # QImage
```
Question numbers: `find_questions` is **V** on synthetic data only; `page_lines` is **U** (assumes rotation 0, page box at origin). Test on real JEE papers, and let the user correct the boxes. Numbering restarts per subject in some papers, hence `n == 1`.
```python
import re
Q = re.compile(r"^\s*(?:Q(?:ue(?:stion)?)?\s*\.?\s*(\d{1,3})\b[.):]?|(\d{1,3})\s*[.)](?!\d))")

def find_questions(lines, page_w, page_h, slack=8):
    """lines: (x0, y_top, text) for one page, top-left origin, points."""
    cols = [[l for l in lines if (l[0] >= page_w * 0.48) == c] for c in (False, True)]
    found, prev = [], None
    for col, items in enumerate(cols):
        cand = [(y, x, int(m[1] or m[2])) for x, y, t in items if (m := Q.match(t))]
        if not cand:
            continue
        margin = min(x for _, x, _ in cand)
        for y, x, n in sorted(cand):
            if x - margin > slack:                      # indented: option or sub-list
                continue
            if prev is None or n == 1 or 0 < n - prev <= 2:
                found.append({"n": n, "col": col, "top": y})
                prev = n
    for i, q in enumerate(found):                       # ends at next question in same column
        nxt = found[i + 1] if i + 1 < len(found) else None
        q["bottom"] = nxt["top"] if nxt and nxt["col"] == q["col"] else page_h
    return found

def page_lines(page):                                   # pypdfium2 PdfPage
    tp, (W, H), lines = page.get_textpage(), page.get_size(), []
    for i in range(tp.count_rects()):                   # count_rects() must precede get_rect()
        l, b, r, t = tp.get_rect(i); col, mid = l >= W * 0.48, (b + t) / 2
        for ln in lines:
            if ln[0] == col and ln[2] <= mid <= ln[4]:
                ln[1:] = [min(ln[1], l), min(ln[2], b), max(ln[3], r), max(ln[4], t)]
                break
        else:
            lines.append([col, l, b, r, t])
    return [(l, H - t, tp.get_text_bounded(l, b, r, t)) for _, l, b, r, t in lines]
```

## Licences
| Component | Version | Licence | For redistribution |
|---|---|---|---|
| PySide6, shiboken6, Qt base, WebChannel (+ `qwebchannel.js`) | 6.12.1 | LGPL-3.0 / GPL / commercial (V) | OK under LGPL; keep the js header |
| Qt WebEngine (Chromium 140 base) | 6.140.0 | Qt parts LGPL/GPL; Chromium incl. LGPL-2.1 and many others (V) | OK; ship third-party notices |
| Qt PDF (PDFium) | 6.140.0 | LGPL-3.0 / GPL-2.0 / commercial (V) | OK |
| KaTeX | 0.19.5 | MIT (V) | notice |
| KaTeX fonts | 0.19.5 | SIL OFL 1.1 (V, font metadata) | include OFL text |
| KaTeX mhchem | 0.19.5 | MIT port; mhchem code Apache-2.0 (V, header) | include both |
| markdown-it | 15.3.0 | MIT (V) | notice |
| DOMPurify | 3.5.2 | MPL-2.0 OR Apache-2.0 (V) | take Apache-2.0 |
| pypdfium2 + PDFium | 5.16.1 | Apache-2.0 / BSD-3; bundled FreeType, libjpeg etc. (V) | ship its `licenses/` folder |
| Tesseract, eng data | 5.5.5 | Apache-2.0 (V) | notice |
| pypdf (unused) | 7.4.2 | BSD-3 (V) | notice if ever added |
| **PyMuPDF** (rejected) | 2.3 | **AGPL-3.0 or Artifex commercial** (V) | closed-source distribution needs a paid licence |

LGPL duties if you distribute Qt/PySide yourself (U, get legal review): dynamic linking, licence texts, library source or written offer, user may replace the libraries. Relying on distro packages reduces this. Do not import GPL-only Qt modules (e.g. Graphs, HTTP Server, Network Authorization, Quick 3D) although pyside6 has bindings for them (V).

## Open items
Run chat.js and the PySide6 code; re-measure with KaTeX content under Wayland, with and without `--disable-gpu`; re-run the leak test against the real app including a hostname target; test crop and question detection on real papers; check 6.140.1 covers Qt's 2026-12-14 Chromium advisory.

## Sources
- https://registry.npmjs.org/katex/latest (also markdown-it, dompurify, mathjax) ; https://pypi.org/pypi/pypdfium2/json (also pymupdf, pypdf, PySide6)
- https://github.com/KaTeX/KaTeX/blob/main/CHANGELOG.md ; https://katex.org/docs/security ; https://katex.org/docs/options
- https://api.github.com/advisories?ecosystem=npm&affects=katex (also dompurify, markdown-it) ; https://pandoc.org/MANUAL.html#extension-tex_math_dollars
- https://doc.qt.io/qt-6/qwebengineurlscheme.html ; https://doc.qt.io/qt-6/qtwebengine-debugging.html ; https://doc.qt.io/qt-6/qtwebengine-security.html
- https://doc.qt.io/qt-6/qtwebengine-licensing.html ; https://doc.qt.io/qt-6/qtpdf-index.html ; https://doc.qt.io/qt-6/licensing.html ; https://doc.qt.io/qt-6/qpdfdocument.html
- https://github.com/qt/qtwebengine/blob/dev/src/pdf/qpdfdocument.cpp ; https://bugreports.qt.io/browse/PYSIDE-2881
- https://www.qt.io/blog/qt-webengine-will-release-separate ; https://www.qt.io/blog/security-advisory-chrome-156.0.8078.80-webengine
- https://github.com/pypdfium2-team/pypdfium2 ; https://pymupdf.readthedocs.io/en/latest/about.html
- https://fastly.mirror.pkgbuild.com/extra/os/x86_64/pyside6-6.12.1-2-x86_64.pkg.tar.zst (file list)
