/* Newton front-end core: bridge, DOM helpers, UI kit, markdown+math, router.
   Feature views register themselves with Newton.view / widget / command.
   All text goes into the DOM as text nodes; the only HTML parsing is Newton.md(). */
(function () {
  "use strict";

  const G = (window.Newton = {
    views: new Map(),
    widgets: new Map(),
    commands: new Map(),
    settings: {},
    modules: [],
    info: {},
  });

  /* ---------------------------------------------------------------- bridge */
  let bridge = null;
  let seq = 0;
  const pending = new Map();
  const listeners = new Map();

  const connected = new Promise((resolve) => {
    new window.QWebChannel(window.qt.webChannelTransport, (channel) => {
      bridge = channel.objects.bridge;
      bridge.reply.connect((id, ok, json) => {
        const call = pending.get(id);
        if (!call) return;
        pending.delete(id);
        if (ok) call.resolve(JSON.parse(json));
        else call.reject(new Error(JSON.parse(json)));
      });
      bridge.event.connect((topic, json) => {
        const payload = JSON.parse(json);
        for (const fn of [...(listeners.get(topic) || [])]) {
          try { fn(payload); } catch (err) { console.error(topic, err.stack || err); }
        }
      });
      resolve();
    });
  });

  G.api = (method, params = {}) =>
    new Promise((resolve, reject) => {
      const id = String(++seq);
      pending.set(id, { resolve, reject });
      bridge.call(id, method, JSON.stringify(params));
    });

  /* Like api(), but shows failures as a toast and resolves to undefined. */
  G.try = (method, params) =>
    G.api(method, params).catch((err) => { G.toast(err.message, { kind: "error" }); });

  G.on = (topic, fn) => {
    if (!listeners.has(topic)) listeners.set(topic, new Set());
    listeners.get(topic).add(fn);
    return () => listeners.get(topic).delete(fn);
  };

  G.hasModule = (id) => !id || G.modules.some((m) => m.id === id && m.enabled);

  /* ------------------------------------------------------------------- DOM */
  /* h("button.btn.primary", {onclick, title}, "text", node, [more]) */
  G.h = function h(spec, props, ...children) {
    const [tag, ...classes] = spec.split(".");
    const el = document.createElement(tag || "div");
    if (classes.length) el.className = classes.join(" ");
    if (props && (typeof props !== "object" || props instanceof Node || Array.isArray(props))) {
      children.unshift(props);
      props = null;
    }
    for (const [key, value] of Object.entries(props || {})) {
      if (value === undefined || value === null || value === false) continue;
      if (key.startsWith("on") && typeof value === "function") el.addEventListener(key.slice(2), value);
      else if (key === "class") el.className += " " + value;
      else if (key === "style" && typeof value === "object") Object.assign(el.style, value);
      else if (key === "dataset") Object.assign(el.dataset, value);
      else if (key === "value" || key === "checked" || key === "disabled" || key === "selected") el[key] = value;
      else el.setAttribute(key, value === true ? "" : value);
    }
    const add = (child) => {
      if (child === undefined || child === null || child === false) return;
      if (Array.isArray(child)) child.forEach(add);
      else el.append(child instanceof Node ? child : document.createTextNode(String(child)));
    };
    children.forEach(add);
    return el;
  };
  const h = G.h;

  G.clear = (el) => { el.replaceChildren(); return el; };

  G.icon = (name, size = 16) => {
    const span = h("span.icon", { "aria-hidden": "true" });
    // Static, bundled SVG paths only.
    span.innerHTML =
      `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" ` +
      `stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">${window.NEWTON_ICONS[name] || ""}</svg>`;
    return span;
  };

  G.button = (label, { icon, kind = "", onclick, title, keys, disabled } = {}) =>
    h("button.btn", { class: kind, onclick, title: title || undefined, disabled, type: "button",
                      "aria-label": label ? undefined : title },
      icon && G.icon(icon), label && h("span", label), keys && h("kbd", keys));

  G.field = (label, control, hint) =>
    h("label.field", h("span.field-label", label), control, hint && h("span.field-hint", hint));

  G.select = (options, value, onchange) => {
    const el = h("select.input", { onchange: (e) => onchange && onchange(e.target.value) });
    for (const opt of options) {
      const [v, text] = Array.isArray(opt) ? opt : [opt, opt];
      el.append(h("option", { value: v, selected: String(v) === String(value) }, text));
    }
    return el;
  };

  G.toggle = (checked, onchange, label) =>
    h("input.toggle", { type: "checkbox", role: "switch", checked, "aria-label": label,
                        onchange: (e) => onchange(e.target.checked) });

  G.empty = (title, body, action) =>
    h("div.empty", h("img", { src: "newton://app/mascot/idle.svg", alt: "", width: 88, height: 88 }),
      h("h3", title), body && h("p", body), action);

  G.pageHeader = (title, ...actions) =>
    h("header.page-header", h("h1", title), h("div.spacer"), ...actions);

  G.subjects = { physics: "Physics", chemistry: "Chemistry", mathematics: "Mathematics" };
  G.subjectMark = (id) =>
    G.subjects[id]
      ? h("span.subject-mark", { dataset: { subject: id }, title: G.subjects[id] }, G.subjects[id][0])
      : null;

  /* ---------------------------------------------------------------- format */
  G.fmt = {
    minutes(total) {
      total = Math.round(total || 0);
      const hours = Math.floor(total / 60);
      const mins = total % 60;
      return hours ? `${hours}h ${String(mins).padStart(2, "0")}m` : `${mins}m`;
    },
    clock(seconds) {
      seconds = Math.max(0, Math.round(seconds));
      return `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
    },
    /* "YYYY-MM-DD" in local time */
    isoDate(date = new Date()) {
      const pad = (n) => String(n).padStart(2, "0");
      return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
    },
    day(iso) {
      if (!iso) return "";
      const today = G.fmt.isoDate();
      const shift = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return G.fmt.isoDate(d); };
      if (iso === today) return "Today";
      if (iso === shift(1)) return "Tomorrow";
      if (iso === shift(-1)) return "Yesterday";
      return new Date(iso + "T00:00:00").toLocaleDateString(undefined,
        { weekday: "short", day: "numeric", month: "short" });
    },
    ago(epochSeconds) {
      const diff = Date.now() / 1000 - epochSeconds;
      if (diff < 60) return "just now";
      if (diff < 3600) return `${Math.floor(diff / 60)} min ago`;
      if (diff < 86400) return `${Math.floor(diff / 3600)} h ago`;
      return G.fmt.day(G.fmt.isoDate(new Date(epochSeconds * 1000)));
    },
  };

  /* -------------------------------------------------------- markdown + math */
  const md = window.markdownit({ html: false, linkify: true, breaks: true });
  md.disable("image"); // no remote fetches from model output

  const tex = (source, display) => {
    try {
      return window.katex.renderToString(source, {
        displayMode: display, throwOnError: false, trust: false, strict: "ignore",
        maxSize: 40, maxExpand: 500,
      });
    } catch {
      return md.utils.escapeHtml(source);
    }
  };

  const INLINE = [["$$", "$$", true], ["\\[", "\\]", true], ["\\(", "\\)", false], ["$", "$", false]];

  md.inline.ruler.before("escape", "math", (state, silent) => {
    const src = state.src, start = state.pos;
    for (const [open, close, display] of INLINE) {
      if (!src.startsWith(open, start)) continue;
      let from = start + open.length;
      if (open === "$" && (!src[from] || /\s/.test(src[from]))) return false;
      let end = src.indexOf(close, from);
      while (end !== -1) {
        const escaped = close[0] === "$" && src[end - 1] === "\\";
        const badDollar = open === "$" && (/\s/.test(src[end - 1]) || /\d/.test(src[end + 1] || ""));
        if (!escaped && !badDollar) break;
        end = src.indexOf(close, end + 1);
      }
      if (end === -1 || end === from) return false; // unfinished while streaming: stays text
      if (!silent) {
        const token = state.push("math", "span", 0);
        token.content = src.slice(from, end);
        token.meta = { display };
      }
      state.pos = end + close.length;
      return true;
    }
    return false;
  });

  md.block.ruler.before("fence", "math_block", (state, startLine, endLine, silent) => {
    const begin = state.bMarks[startLine] + state.tShift[startLine];
    const first = state.src.slice(begin, state.eMarks[startLine]);
    const open = first.startsWith("$$") ? "$$" : first.startsWith("\\[") ? "\\[" : null;
    if (!open || state.sCount[startLine] - state.blkIndent >= 4) return false;
    const close = open === "$$" ? "$$" : "\\]";
    let line = startLine, text = first.slice(open.length), found = false;
    const lines = [];
    for (;;) {
      const at = text.indexOf(close);
      if (at !== -1) {
        if (text.slice(at + close.length).trim()) return false; // prose follows: inline rule handles it
        lines.push(text.slice(0, at));
        found = true;
        break;
      }
      lines.push(text);
      if (++line >= endLine) break;
      text = state.src.slice(state.bMarks[line] + state.tShift[line], state.eMarks[line]);
    }
    if (!found) return false;
    if (!silent) {
      const token = state.push("math", "div", 0);
      token.content = lines.join("\n");
      token.meta = { display: true };
      token.block = true;
      token.map = [startLine, line + 1];
    }
    state.line = line + 1;
    return true;
  }, { alt: ["paragraph", "blockquote", "list"] });

  md.renderer.rules.math = (tokens, i) => tex(tokens[i].content, tokens[i].meta.display);

  G.mdHtml = (source) => window.DOMPurify.sanitize(md.render(source || ""),
    { FORBID_TAGS: ["style", "form", "input", "img"], FORBID_ATTR: ["id", "name"] });

  G.md = (source, into) => {
    const el = into || h("div.prose");
    el.innerHTML = G.mdHtml(source);
    return el;
  };

  /* ----------------------------------------------------------- toast/modal */
  G.toast = (message, { kind = "", action, timeout = 4500 } = {}) => {
    const area = document.getElementById("toasts");
    const toast = h("div.toast", { class: kind, role: kind === "error" ? "alert" : "status" },
      h("span", message),
      action && G.button(action.label, { kind: "ghost", onclick: () => { action.run(); toast.remove(); } }));
    area.append(toast);
    setTimeout(() => toast.remove(), action ? 7000 : timeout);
  };

  /* Resolves with the value given to close(), or undefined on Escape/backdrop. */
  G.modal = ({ title, body, actions }) =>
    new Promise((resolve) => {
      const before = document.activeElement;
      const close = (value) => {
        overlay.remove();
        if (before && before.focus) before.focus();
        resolve(value);
      };
      const content = typeof body === "function" ? body(close) : body;
      const dialog = h("form.modal", { role: "dialog", "aria-modal": "true", "aria-label": title,
        onsubmit: (e) => { e.preventDefault(); } },
        h("h2", title), content,
        h("div.modal-actions", (actions ? actions(close) : [G.button("Close", { onclick: () => close() })])));
      const overlay = h("div.overlay", {
        onmousedown: (e) => { if (e.target === overlay) close(); },
        onkeydown: (e) => {
          if (e.key === "Escape") { e.stopPropagation(); close(); }
          if (e.key === "Enter" && e.target.tagName === "INPUT") {
            const primary = dialog.querySelector(".modal-actions .primary, .modal-actions .danger");
            if (primary) { e.preventDefault(); primary.click(); }
          }
          if (e.key === "Tab") {
            const items = [...dialog.querySelectorAll("input,select,textarea,button,[tabindex]")].filter((x) => !x.disabled);
            const at = items.indexOf(document.activeElement);
            const next = (at + (e.shiftKey ? -1 : 1) + items.length) % items.length;
            e.preventDefault();
            items[next] && items[next].focus();
          }
        },
      }, dialog);
      document.body.append(overlay);
      const first = dialog.querySelector("input,textarea,select") || dialog.querySelector(".modal-actions .btn");
      first && first.focus();
    });

  G.confirm = async (title, message, { label = "Confirm", danger = false } = {}) =>
    (await G.modal({
      title, body: h("p", message),
      actions: (close) => [G.button("Cancel", { onclick: () => close(false) }),
        G.button(label, { kind: danger ? "danger" : "primary", onclick: () => close(true) })],
    })) === true;

  G.ask = async (title, value = "", { label = "Save", placeholder = "" } = {}) => {
    const input = h("input.input", { value, placeholder, maxlength: 200 });
    const ok = await G.modal({
      title, body: input,
      actions: (close) => [G.button("Cancel", { onclick: () => close() }),
        G.button(label, { kind: "primary", onclick: () => close(true) })],
    });
    return ok ? input.value.trim() : undefined;
  };

  /* ---------------------------------------------------------------- router */
  G.view = (spec) => G.views.set(spec.id, { order: 100, nav: true, ...spec });
  G.widget = (spec) => G.widgets.set(spec.id, { order: 100, column: "main", ...spec });
  G.command = (spec) => G.commands.set(spec.id, spec);

  let cleanup = null;
  let token = 0;
  G.route = { view: "", arg: "" };

  G.go = (route) => {
    const next = "#" + route;
    if (location.hash === next) render();
    else location.hash = next;
  };

  async function render() {
    const [id, ...rest] = location.hash.slice(1).split("/");
    let view = G.views.get(id);
    if (!view || !G.hasModule(view.module)) view = G.views.get("home") || G.views.get("chat");
    if (!view) return;
    const mine = ++token;
    if (typeof cleanup === "function") cleanup();
    cleanup = null;
    G.route = { view: view.id, arg: rest.join("/") };
    const main = document.getElementById("main");
    const root = h("section.view", { dataset: { view: view.id } });
    main.replaceChildren(root);
    document.title = `${view.title} · Newton`;
    document.querySelectorAll("#nav [data-view]").forEach((a) =>
      a.setAttribute("aria-current", a.dataset.view === view.id ? "page" : "false"));
    try {
      const result = await view.mount(root, G.route.arg);
      if (mine === token) cleanup = result;
      else if (typeof result === "function") result();
    } catch (err) {
      console.error(view.id, err.stack || err);
      root.replaceChildren(G.empty("This page failed to load", err.message));
    }
  }

  G.buildNav = () => {
    const nav = document.getElementById("nav");
    const views = [...G.views.values()].filter((v) => v.nav && G.hasModule(v.module))
      .sort((a, b) => a.order - b.order);
    let shortcut = 0;
    nav.replaceChildren(...views.map((v) => {
      const bottom = v.id === "settings";
      const key = bottom ? "Ctrl ," : ++shortcut <= 9 ? `Ctrl ${shortcut}` : "";
      return h("a.nav-item", { href: "#" + v.id, dataset: { view: v.id }, class: bottom ? "bottom" : "",
        title: v.title, "aria-current": v.id === G.route.view ? "page" : "false" },
        G.icon(v.icon, 18), h("span.nav-label", v.title), key && h("kbd", key));
    }));
  };

  /* -------------------------------------------------------- command palette */
  G.palette = () => {
    if (document.querySelector(".palette")) return;
    const items = () => [
      ...[...G.views.values()].filter((v) => v.nav && G.hasModule(v.module))
        .map((v) => ({ title: `Go to ${v.title}`, icon: v.icon, run: () => G.go(v.id) })),
      ...[...G.commands.values()].filter((c) => G.hasModule(c.module)),
    ];
    let shown = [], active = 0, hits = [], timer = 0;
    const list = h("ul.palette-list", { role: "listbox" });
    const input = h("input.input", { placeholder: "Search actions and past doubts…", "aria-label": "Search" });
    const close = () => overlay.remove();
    const draw = () => {
      const q = input.value.trim().toLowerCase();
      shown = [...items().filter((c) => c.title.toLowerCase().includes(q)), ...hits];
      active = Math.min(active, Math.max(shown.length - 1, 0));
      list.replaceChildren(...shown.map((c, i) =>
        h("li", { role: "option", "aria-selected": i === active ? "true" : "false",
          onclick: () => { close(); c.run(); } },
          G.icon(c.icon || "arrow-up-right"), h("span", c.title), c.keys && h("kbd", c.keys))));
      list.children[active] && list.children[active].scrollIntoView({ block: "nearest" });
    };
    input.addEventListener("input", () => {
      active = 0; hits = []; draw();
      clearTimeout(timer);
      const q = input.value.trim();
      if (q.length < 3) return;
      timer = setTimeout(async () => {
        const found = await G.api("chat.search", { query: q, limit: 6 }).catch(() => []);
        if (input.value.trim() !== q) return;
        hits = found.map((r) => ({ title: `${r.title}: ${r.snippet}`, icon: "message-circle",
          run: () => G.go("chat/" + r.conversation_id) }));
        draw();
      }, 150);
    });
    const overlay = h("div.overlay.top", {
      onmousedown: (e) => { if (e.target === overlay) close(); },
      onkeydown: (e) => {
        if (e.key === "Escape") { close(); return; }
        if (e.key === "ArrowDown") active = (active + 1) % Math.max(shown.length, 1);
        else if (e.key === "ArrowUp") active = (active - 1 + shown.length) % Math.max(shown.length, 1);
        else if (e.key === "Enter") { e.preventDefault(); const c = shown[active]; if (c) { close(); c.run(); } return; }
        else return;
        e.preventDefault(); draw();
      },
    }, h("div.palette", input, list));
    document.body.append(overlay);
    draw();
    input.focus();
  };

  /* ----------------------------------------------------------------- shell */
  G.applyAppearance = () => {
    const root = document.documentElement;
    const theme = G.settings.theme === "system" ? G.info.system_theme : G.settings.theme;
    root.dataset.theme = theme === "light" ? "light" : "dark";
    if (G.info.reduced_motion) root.dataset.motion = "reduced";
  };

  G.refreshModules = async () => {
    G.modules = await G.api("app.modules");
    G.buildNav();
  };

  document.addEventListener("keydown", (e) => {
    const ctrl = e.ctrlKey || e.metaKey;
    if (!ctrl || e.altKey) return;
    const key = e.key.toLowerCase();
    if (key === "k") G.palette();
    else if (key === ",") G.go("settings");
    else if (key === "b") document.body.classList.toggle("rail");
    else if (/^[1-9]$/.test(key)) {
      const views = [...G.views.values()].filter((v) => v.nav && v.id !== "settings" && G.hasModule(v.module))
        .sort((a, b) => a.order - b.order);
      if (views[key - 1]) G.go(views[key - 1].id);
    } else return;
    e.preventDefault();
  });

  /* Links in model output can be planted by a screenshot and carry data in the URL,
     so show where they really go and ask first. */
  const guardLink = async (e) => {
    const link = e.target.closest && e.target.closest(".prose a[href]");
    if (!link) return;
    e.preventDefault();
    if (e.type !== "click") return;
    if (!(await G.confirm("Open this link in your browser?", link.href, { label: "Open" }))) return;
    const go = h("a", { href: link.href });
    document.body.append(go);
    go.click();
    go.remove();
  };
  document.addEventListener("click", guardLink);
  document.addEventListener("auxclick", guardLink);

  /* Every mascot picture in the window follows the chosen preset. */
  const paintMascots = () => {
    if (!G.mascotSrc) return;
    for (const img of document.querySelectorAll('img[src$="mascot/idle.svg"], img.mascot-img')) {
      img.classList.add("mascot-img");
      if (img.getAttribute("src") !== G.mascotSrc) img.src = G.mascotSrc;
    }
  };
  G.svgUrl = (svg) => "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
  G.refreshMascot = async () => {
    try {
      G.mascotSrc = G.svgUrl((await G.api("app.mascot")).current.svg);
      paintMascots();
    } catch (err) {
      console.warn(err.message); // the built-in picture stays
    }
  };
  new MutationObserver(paintMascots).observe(document.documentElement, { childList: true, subtree: true });

  G.start = async () => {
    await connected;
    const [info, settings, modules] = await Promise.all(
      [G.api("app.info"), G.api("app.settings"), G.api("app.modules")]);
    Object.assign(G, { info, settings, modules });
    G.applyAppearance();
    G.buildNav();
    await G.refreshMascot();
    G.on("settings.changed", ({ key, value }) => {
      G.settings[key] = value;
      if (key === "theme") G.applyAppearance();
      if (key === "mascot.preset" || key === "mascot.style" || key === "mascot.eyes") G.refreshMascot();
    });
    G.on("app.navigate", ({ route }) => G.go(route));
    G.on("app.toast", ({ message, kind }) => G.toast(message, { kind }));
    window.addEventListener("hashchange", render);
    const fresh = !settings["onboarding.done"] && (!location.hash || location.hash === "#home");
    if (fresh) history.replaceState(null, "", "#welcome");
    else if (!location.hash) history.replaceState(null, "", "#home");
    await render();
    document.body.dataset.ready = "true";
  };
})();
