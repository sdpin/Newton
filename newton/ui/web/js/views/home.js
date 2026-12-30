/* Home: greeting and exam countdown, two quick actions, then a customisable
   two-column board of widgets that modules register with Newton.widget. */
(function () {
  "use strict";

  const G = window.Newton;
  const h = G.h;
  const COLUMNS = ["main", "side"];

  /* -------------------------------------------------------- built-in cards */
  G.widget({
    id: "home.recent", title: "Recent doubts", column: "main", order: 0,
    render(el) {
      let alive = true;
      const load = async () => {
        const rows = await G.api("chat.list", { limit: 5 }).catch(() => null);
        if (!alive) return;
        if (!rows) {
          el.replaceChildren(h("p.muted.small", "Recent doubts could not be loaded."));
        } else if (!rows.length) {
          el.replaceChildren(h("div.home-blank",
            h("span.home-blank-icon", G.icon("message-circle", 20)),
            h("div",
              h("strong", "No doubts yet"),
              h("p.muted.small", "Snip a question from any app, or type one. It will be waiting here."))));
        } else {
          el.replaceChildren(h("ul.home-recent", rows.slice(0, 5).map((row) => {
            const when = row.updated_at || row.created_at;
            return h("li", h("a", { href: "#chat/" + row.id },
              G.subjectMark(row.subject) || h("span.home-dot", G.icon("message-circle", 12)),
              h("span.truncate", row.title || "Untitled doubt"),
              typeof when === "number" && h("span.muted.small.home-when", G.fmt.ago(when)),
              h("span.home-go", G.icon("chevron-right", 14))));
          })));
        }
      };
      load();
      const off = G.on("chat.answered", load);
      return () => { alive = false; off(); };
    },
  });

  G.widget({
    id: "home.shortcuts", title: "Move faster", column: "side", order: 900,
    render(el) {
      const tip = (keys, text) => h("li", h("span", text), h("kbd", keys));
      el.replaceChildren(h("ul.home-tips",
        tip("Ctrl K", "Search everything"),
        tip("Ctrl 1 – 9", "Jump between pages"),
        tip("Ctrl B", "Collapse the sidebar"),
        tip("Ctrl ,", "Settings")));
    },
  });

  /* ------------------------------------------------------------------ hero */
  function daysUntil(iso) {
    const target = new Date(iso + "T00:00:00");
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    return Math.round((target - today) / 86400000);
  }

  function countdown(redraw) {
    const exam = G.settings["student.exam"] || "your exam";
    const date = G.settings["student.exam_date"] || "";
    const box = h("div.home-count");

    const edit = () => {
      const input = h("input.input", { type: "date", value: date, min: G.fmt.isoDate(),
        "aria-label": `Date of ${exam}` });
      const form = h("form.home-date", {
        onsubmit: async (e) => {
          e.preventDefault();
          if (!input.value && !date) { input.focus(); return; }
          const ok = await G.try("app.set_setting", { key: "student.exam_date", value: input.value });
          if (!ok) return;
          G.settings["student.exam_date"] = input.value;
          redraw();
        },
        onkeydown: (e) => { if (e.key === "Escape") redraw(); },
      }, input, h("button.btn.primary", { type: "submit" }, "Save"));
      box.replaceChildren(h("span.home-count-label", `When is ${exam}?`), form);
      input.focus();
    };

    const change = (label) =>
      h("button.home-link", { type: "button", onclick: edit }, G.icon("calendar", 13), h("span", label));

    const days = date ? daysUntil(date) : NaN;
    if (Number.isNaN(days)) {
      box.append(h("span.home-count-label", exam),
        h("strong.home-count-title", "Start your countdown"),
        change("Set exam date"));
    } else if (days < 0) {
      box.append(h("span.home-count-label", exam),
        h("strong.home-count-title", "That date has passed"),
        change("Set a new date"));
    } else if (days === 0) {
      box.append(h("span.home-count-label", exam),
        h("strong.home-count-title", "It's today. All the best!"),
        change("Change date"));
    } else {
      box.append(h("div.home-days", h("strong.num", String(days)), h("span", days === 1 ? "day to go" : "days to go")),
        h("span.home-count-label", exam),
        change(new Date(date + "T00:00:00").toLocaleDateString(undefined,
          { day: "numeric", month: "short", year: "numeric" })));
    }
    return box;
  }

  function hero(redraw) {
    const now = new Date();
    const hour = now.getHours();
    const hello = hour < 5 ? "Up late" : hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
    const name = String(G.settings["student.name"] || "").trim().split(/\s+/)[0];
    return h("header.home-hero",
      h("div.home-glow", { "aria-hidden": "true" }),
      h("img.home-mascot", { src: "mascot/idle.svg", alt: "", width: 104, height: 104 }),
      h("div.home-greet",
        h("span.home-date-line", now.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })),
        h("h1", name ? `${hello}, ${name}.` : `${hello}.`),
        h("p", hour < 5 ? "One last doubt, then get some sleep." : "What shall we crack today?")),
      countdown(redraw));
  }

  /* --------------------------------------------------------- quick actions */
  function action(kind, icon, title, hint, onclick) {
    return h("button.home-action", { class: kind, type: "button", onclick },
      h("span.home-action-icon", G.icon(icon, 22)),
      h("span.home-action-text", h("strong", title), h("span", hint)),
      h("span.home-action-go", G.icon("arrow-up-right", 18)));
  }

  /* ---------------------------------------------------------------- layout */
  const saved = () => (Array.isArray(G.settings["dashboard.widgets"]) ? G.settings["dashboard.widgets"] : []);

  /* Enabled widgets in the student's order; unsaved ones follow their own order. */
  function arranged() {
    const prefs = new Map(saved().map((p, i) => [p.id, { at: i, hidden: !!p.hidden }]));
    return [...G.widgets.values()]
      .filter((w) => G.hasModule(w.module))
      .map((w) => ({ widget: w, hidden: prefs.get(w.id)?.hidden || false, at: prefs.get(w.id)?.at }))
      .sort((a, b) => (a.at ?? 1000 + a.widget.order) - (b.at ?? 1000 + b.widget.order));
  }

  const columnOf = (item) => (item.widget.column === "side" ? "side" : "main");

  /* ------------------------------------------------------------------ view */
  function mount(root) {
    let customising = false;
    let cleanups = [];
    let alive = true;

    const heroSlot = h("div");
    const board = h("div.home-board");
    const customise = h("button.btn.ghost.sm", { type: "button",
      onclick: () => { customising = !customising; drawBoard(); } });

    const drawHero = () => heroSlot.replaceChildren(hero(drawHero));

    const dispose = () => {
      for (const fn of cleanups) {
        try { fn(); } catch (err) { console.error("widget cleanup", err.stack || err); }
      }
      cleanups = [];
    };

    async function save(items) {
      const value = items.map((i) => ({ id: i.widget.id, hidden: i.hidden }));
      const known = new Set(value.map((p) => p.id));
      value.push(...saved().filter((p) => !known.has(p.id))); // keep switched-off modules' places
      const previous = G.settings["dashboard.widgets"];
      G.settings["dashboard.widgets"] = value;
      drawBoard();
      if (!(await G.try("app.set_setting", { key: "dashboard.widgets", value }))) {
        G.settings["dashboard.widgets"] = previous;
        if (alive) drawBoard();
      }
    }

    function move(items, item, step) {
      const peers = items.filter((i) => columnOf(i) === columnOf(item));
      const other = peers[peers.indexOf(item) + step];
      if (!other) return;
      const a = items.indexOf(item), b = items.indexOf(other);
      [items[a], items[b]] = [items[b], items[a]];
      save(items).then(() => {
        const button = board.querySelector(`[data-widget="${CSS.escape(item.widget.id)}"] [data-step="${step}"]`);
        if (button) button.focus();
      });
    }

    function card(items, item, index, peers) {
      const { widget, hidden } = item;
      const body = h("div.home-card-body");
      const tool = (icon, label, onclick, extra = {}) =>
        h("button.btn.ghost.sm.icon-only", { type: "button", title: label, "aria-label": `${label}: ${widget.title}`,
          onclick, ...extra }, G.icon(icon, 14));
      const up = customising && tool("arrow-up", "Move up", () => move(items, item, -1),
        { disabled: index === 0, dataset: { step: "-1" } });
      const down = customising && tool("chevron-down", "Move down", () => move(items, item, 1),
        { disabled: index === peers.length - 1, dataset: { step: "1" } });
      const eye = customising && tool(hidden ? "eye-off" : "eye", hidden ? "Show" : "Hide",
        () => { item.hidden = !item.hidden; save(items); });

      const el = h("section.home-card", { dataset: { widget: widget.id }, class: hidden ? "is-hidden" : "" },
        h("div.home-card-head", h("h3", widget.title || widget.id), up, down, eye),
        !hidden && body);

      if (!hidden) {
        const failed = (err) => {
          console.error(widget.id, err.stack || err);
          body.replaceChildren(h("p.muted.small", "This card failed to load."));
        };
        const mine = cleanups;
        const keep = (result) => {
          if (typeof result !== "function") return;
          if (alive && mine === cleanups) mine.push(result);
          else result();
        };
        try {
          const result = widget.render(body);
          if (result && typeof result.then === "function") result.then(keep, failed);
          else keep(result);
        } catch (err) { failed(err); }
      }
      return el;
    }

    function drawBoard() {
      dispose();
      const items = arranged();
      customise.replaceChildren(G.icon(customising ? "check" : "layout-dashboard", 14),
        h("span", customising ? "Done" : "Customise"));
      customise.setAttribute("aria-pressed", String(customising));
      board.classList.toggle("is-editing", customising);

      const columns = COLUMNS.map((name) => {
        const peers = items.filter((i) => columnOf(i) === name && (customising || !i.hidden));
        const all = items.filter((i) => columnOf(i) === name);
        return peers.length
          ? h("div.home-column", { dataset: { column: name } },
              peers.map((item) => card(items, item, all.indexOf(item), all)))
          : null;
      }).filter(Boolean);

      board.classList.toggle("is-single", columns.length === 1);
      board.replaceChildren(...(columns.length ? columns
        : [h("p.muted.home-none", "Every card is hidden. Choose Customise to bring them back.")]));
    }

    root.append(h("div.page.home",
      heroSlot,
      h("div.home-actions",
        action("primary", "scan", "Ask about my screen", "Drag over any question, diagram or formula",
          () => G.try("app.capture")),
        action("", "plus", "New doubt", "Type it out or attach a photo",
          () => G.go("chat")),
        G.hasModule("lens") && action("", "search", "Google Lens", "Search a selection. No AI, no key",
          () => G.try("lens.search"))),
      h("div.home-toolbar", h("h2", "Your day"), h("div.spacer"), customise),
      board));

    drawHero();
    drawBoard();

    const off = G.on("settings.changed", ({ key }) => {
      if (key === "student.exam_date" || key === "student.exam" || key === "student.name") {
        if (!heroSlot.contains(document.activeElement)) drawHero();
      }
    });

    return () => { alive = false; off(); dispose(); };
  }

  G.view({ id: "home", title: "Home", icon: "house", order: 10, mount });
})();
