(function () {
  "use strict";
  const G = window.Newton, h = G.h;
  const ZOOMS = [0.5, 0.75, 1, 1.25, 1.5, 2, 2.5, 3];
  let openId = null, zoom = 1.25;

  async function mount(root) {
    root.classList.add("flush");
    let file = null, shown = null, selection = null, start = null, seq = 0, disposed = false, attaching = false;

    const list = h("ul.chat-list");
    const name = h("h2.truncate", "PDF");
    const prev = G.button("", { icon: "chevron-left", kind: "ghost icon-only", title: "Previous page (Left arrow)", onclick: () => go(shown.page - 1) });
    const next = G.button("", { icon: "chevron-right", kind: "ghost icon-only", title: "Next page (Right arrow)", onclick: () => go(shown.page + 1) });
    const pageInput = h("input.input.pdf-page-input", { type: "number", min: 1, "aria-label": "Page number",
      onchange: () => go(Number(pageInput.value) - 1) });
    const total = h("span.muted.num");
    const smaller = G.button("−", { kind: "ghost icon-only", title: "Zoom out", onclick: () => step(-1) });
    const bigger = G.button("+", { kind: "ghost icon-only", title: "Zoom in", onclick: () => step(1) });
    const percent = h("span.muted.num.pdf-percent");
    const tools = h("div.row", prev, pageInput, total, next, smaller, percent, bigger);

    const image = h("img.pdf-image", { alt: "PDF page", draggable: "false" });
    const box = h("div.pdf-selection.hidden");
    const ask = G.button("Ask about this", { kind: "primary sm", icon: "scan", onclick: () => attach() });
    const cancel = G.button("Clear", { kind: "sm", onclick: () => clear() });
    const bar = h("div.pdf-actions.hidden", ask, cancel);
    const page = h("div.pdf-page", image, box, bar);
    const scroller = h("div.pdf-scroller", { tabindex: "0" });

    root.append(
      h("aside.chat-side", G.button("Open PDF", { kind: "primary", icon: "plus", onclick: () => open() }), list),
      h("div.chat-main", h("div.chat-head", name, tools), scroller));

    function clear() {
      selection = start = null;
      box.classList.add("hidden");
      bar.classList.add("hidden");
    }

    function welcome() {
      file = shown = null;
      name.textContent = "PDF";
      tools.classList.add("hidden");
      scroller.replaceChildren(G.empty("Open a PDF",
        "Drag a box around a question on any page to ask about it.",
        G.button("Choose a file", { kind: "primary", icon: "file-text", onclick: () => open() })));
    }

    async function loadList() {
      const rows = await G.api("pdf.recent");
      if (disposed) return;
      list.replaceChildren(h("li.group", rows.length ? "Recent" : "No recent files"), ...rows.map((row) =>
        h("li.pdf-recent",
          h("button.chat-item", { "aria-current": file && row.id === file.id ? "true" : "false", title: row.name,
            onclick: () => show(row.id) }, G.icon("file-text"), h("span.truncate", row.name)),
          G.button("", { icon: "x", kind: "ghost sm icon-only", title: "Remove from recent files", onclick: async () => {
            if (!(await G.try("pdf.forget", { file_id: row.id }))) return;
            if (file && file.id === row.id) { openId = null; seq++; welcome(); }
            loadList();
          } }))));
    }

    async function use(info) {
      if (disposed || !info) return;
      file = info; openId = info.id;
      shown = null;
      name.textContent = info.name;
      tools.classList.remove("hidden");
      scroller.replaceChildren(page);
      image.removeAttribute("src");
      loadList();
      await render(info.page);
    }

    const open = async () => use(await G.try("pdf.open"));
    const show = async (id) => {
      const info = await G.try("pdf.show", { file_id: id });
      if (info) await use(info);
    };

    async function render(number) {
      const mine = ++seq;
      clear();
      const result = await G.try("pdf.render", { file_id: file.id, page: number, zoom });
      if (disposed || mine !== seq || !result) return;
      const turned = !shown || shown.page !== result.page;
      shown = result;
      image.src = result.url;
      image.style.width = result.width + "px";
      image.style.height = result.height + "px";
      pageInput.value = String(result.page + 1);
      pageInput.max = String(result.pages);
      total.textContent = "/ " + result.pages;
      percent.textContent = Math.round(zoom * 100) + "%";
      prev.disabled = result.page <= 0;
      next.disabled = result.page >= result.pages - 1;
      smaller.disabled = zoom <= ZOOMS[0];
      bigger.disabled = zoom >= ZOOMS[ZOOMS.length - 1];
      if (turned) scroller.scrollTop = 0;
    }

    function go(number) {
      if (!shown) return;
      if (!Number.isInteger(number) || number < 0 || number >= shown.pages) {
        pageInput.value = String(shown.page + 1);
        return;
      }
      render(number);
    }

    function step(direction) {
      const at = ZOOMS.indexOf(zoom) + direction;
      if (!shown || at < 0 || at >= ZOOMS.length) return;
      zoom = ZOOMS[at];
      render(shown.page);
    }

    /* ----- drag a rectangle; coordinates are CSS pixels relative to the page image ----- */
    const point = (e) => {
      const r = image.getBoundingClientRect();
      return { x: Math.max(0, Math.min(e.clientX - r.left, r.width)),
               y: Math.max(0, Math.min(e.clientY - r.top, r.height)) };
    };
    const drag = (e) => {
      const p = point(e);
      selection = { x: Math.min(start.x, p.x), y: Math.min(start.y, p.y),
                    w: Math.abs(p.x - start.x), h: Math.abs(p.y - start.y) };
      Object.assign(box.style, { left: selection.x + "px", top: selection.y + "px",
                                width: selection.w + "px", height: selection.h + "px" });
      box.classList.remove("hidden");
    };
    image.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || !shown) return;
      e.preventDefault();
      clear();
      scroller.focus({ preventScroll: true });
      start = point(e);
      image.setPointerCapture(e.pointerId);
    });
    image.addEventListener("pointermove", (e) => { if (start) drag(e); });
    image.addEventListener("pointerup", (e) => {
      if (!start) return;
      drag(e);
      start = null;
      if (selection.w < 8 || selection.h < 8) { clear(); return; }
      bar.classList.remove("hidden");
      bar.style.left = Math.max(0, Math.min(selection.x, image.clientWidth - bar.offsetWidth)) + "px";
      bar.style.top = (selection.y + selection.h + 6) + "px";
      bar.scrollIntoView({ block: "nearest", inline: "nearest" });
    });
    image.addEventListener("pointercancel", clear);

    async function attach() {
      if (!selection || attaching) return;
      const sx = image.naturalWidth / image.clientWidth, sy = image.naturalHeight / image.clientHeight;
      const canvas = h("canvas", { width: Math.max(1, Math.round(selection.w * sx)),
                                   height: Math.max(1, Math.round(selection.h * sy)) });
      canvas.getContext("2d").drawImage(image, selection.x * sx, selection.y * sy, selection.w * sx, selection.h * sy,
        0, 0, canvas.width, canvas.height);
      const label = `${file.name.replace(/\.pdf$/i, "").slice(0, 90)} p${shown.page + 1}.png`;
      attaching = true;
      ask.disabled = true;
      const saved = await G.try("chat.attach", { data_b64: canvas.toDataURL("image/png").split(",")[1], name: label });
      attaching = false;
      ask.disabled = false;
      if (saved && !disposed) G.go("chat");
    }

    scroller.addEventListener("keydown", (e) => {
      if (!shown || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === "Escape") clear();
      else if (e.key === "ArrowLeft" || e.key === "PageUp") go(shown.page - 1);
      else if (e.key === "ArrowRight" || e.key === "PageDown") go(shown.page + 1);
      else if (e.key === "+" || e.key === "=") step(1);
      else if (e.key === "-") step(-1);
      else if (e.key === "Enter" && selection && e.target === scroller) attach();
      else return;
      e.preventDefault();
    });

    welcome();
    await loadList();
    if (openId) {
      const info = await G.api("pdf.show", { file_id: openId }).catch(() => null);
      if (info) await use(info); else openId = null;
    }
    return () => { disposed = true; };
  }

  G.view({ id: "pdf", title: "PDF", icon: "file-text", order: 45, module: "pdf", mount });
})();
