/* Calendar: month grid + agenda, and the "Upcoming" dashboard widget. */
(function () {
  "use strict";
  const G = window.Newton;
  const h = G.h;

  const KINDS = [["exam", "Exam"], ["mock", "Mock test"], ["revision", "Revision"],
    ["assignment", "Assignment"], ["personal", "Personal"]];
  const KIND_LABEL = { ...Object.fromEntries(KINDS), task: "Task deadline" };
  const MODES = [["month", "Month"], ["week", "Week"], ["day", "Day"]];
  let mode = "month";
  const at = (iso) => new Date(iso + "T00:00:00");
  const shift = (date, n) => new Date(date.getFullYear(), date.getMonth(), date.getDate() + n);
  const countdown = (days) => (days === 0 ? "Today" : days === 1 ? "Tomorrow" : `${days} days`);

  function row(event, onDelete) {
    return h("li",
      h("span.cal-dot", { dataset: { kind: event.kind }, title: KIND_LABEL[event.kind] }),
      h("div.grow",
        h("div.truncate", { title: event.title }, event.title),
        h("div.muted.small", [G.fmt.day(event.date), event.time, KIND_LABEL[event.kind]].filter(Boolean).join(" · "))),
      event.days_left !== undefined && h("span.chip", { class: event.days_left <= 7 ? "warn" : "" },
        countdown(event.days_left)),
      onDelete && !event.builtin && h("div.actions",
        G.button("", { kind: "ghost sm icon-only", icon: "trash-2", title: "Delete event",
          onclick: () => onDelete(event) })));
  }

  async function remove(event) {
    if (await G.confirm("Delete event", `Delete "${event.title}"?`, { label: "Delete", danger: true }))
      await G.try("calendar.delete", { id: event.id });
  }

  async function addEvent(date) {
    const title = h("input.input", { maxlength: 200, placeholder: "e.g. Full syllabus mock" });
    const kind = G.select(KINDS, "mock");
    const day = h("input.input", { type: "date", value: date });
    const time = h("input.input", { type: "time" });
    const ok = await G.modal({
      title: "Add event",
      body: h("div.stack", G.field("Title", title), G.field("Type", kind),
        G.field("Date", day), G.field("Time", time, "Optional")),
      actions: (close) => [G.button("Cancel", { onclick: () => close() }),
        G.button("Add", { kind: "primary", onclick: () => close(true) })],
    });
    if (ok) return G.try("calendar.add", { title: title.value, kind: kind.value, date: day.value, time: time.value });
  }

  async function importFile(file) {
    if (!file) return;
    if (file.size > 1000000) return G.toast("Choose an .ics file smaller than 1 MB.", { kind: "error" });
    const done = await G.try("calendar.import_ics", { text: await file.text() });
    if (done) G.toast(`Imported ${done.added} events, skipped ${done.skipped} already present.`);
  }

  async function mount(root) {
    let selected = G.fmt.isoDate();
    let token = 0, alive = true;
    const page = h("div.page.cal-page");
    const file = h("input.hidden", { type: "file", accept: ".ics,text/calendar",
      onchange: async () => { await importFile(file.files[0]); file.value = ""; } });
    root.append(page, file);

    function move(delta) {
      const day = at(selected);
      selected = G.fmt.isoDate(mode === "month" ? new Date(day.getFullYear(), day.getMonth() + delta, 1)
        : shift(day, delta * (mode === "week" ? 7 : 1)));
      draw();
    }
    const pick = (iso, next = mode) => { selected = iso; mode = next; draw(); };

    async function add() {
      const made = await addEvent(selected);
      if (made) pick(made.date);
    }

    async function exportFile() {
      const path = await G.try("calendar.save_ics");
      if (path) G.toast("Calendar saved to " + path);
    }

    function entry(event) {
      return h("button.cal-entry", { type: "button", dataset: { kind: event.kind }, title: event.title,
        onclick: () => pick(event.date, "day") },
        h("span.muted.small", [event.time, KIND_LABEL[event.kind]].filter(Boolean).join(" · ")),
        h("span", event.title));
    }

    async function draw() {
      const mine = ++token;
      const day = at(selected);
      const monday = (d) => shift(d, -((d.getDay() + 6) % 7)); // weeks start on Monday
      const first = mode === "month" ? monday(new Date(day.getFullYear(), day.getMonth(), 1))
        : mode === "week" ? monday(day) : day;
      const days = Array.from({ length: { month: 42, week: 7, day: 1 }[mode] }, (_, i) => shift(first, i));
      const [events, next] = await Promise.all([
        G.try("calendar.agenda", { start: G.fmt.isoDate(days[0]), end: G.fmt.isoDate(days[days.length - 1]) }),
        G.try("calendar.upcoming", { limit: 8, today: G.fmt.isoDate() })]);
      if (!events || !next || mine !== token || !alive) return;

      const byDay = new Map();
      for (const e of events) byDay.set(e.date, [...(byDay.get(e.date) || []), e]);
      const today = G.fmt.isoDate();
      const chosen = byDay.get(selected) || [];
      const list = (items) => h("ul.list", items.map((e) => row(e, remove)));
      const short = (d) => d.toLocaleDateString(undefined, { day: "numeric", month: "short" });

      let title, main;
      if (mode === "month") {
        title = day.toLocaleDateString(undefined, { month: "long", year: "numeric" });
        main = h("div.cal-grid",
          ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((n) => h("span.cal-head", n)),
          days.map((d) => {
            const iso = G.fmt.isoDate(d), own = byDay.get(iso) || [];
            return h("button.cal-day", {
              type: "button",
              class: [d.getMonth() !== day.getMonth() && "outside", iso === today && "today"].filter(Boolean).join(" "),
              "aria-pressed": String(iso === selected),
              "aria-label": `${d.toDateString()}, ${own.length} items`,
              onclick: () => pick(iso),
            }, h("span.num", d.getDate()),
              own.slice(0, 2).map((e) => h("span.cal-event.truncate", { dataset: { kind: e.kind }, title: e.title }, e.title)),
              own.length > 2 && h("span.muted.small", `+${own.length - 2}`));
          }));
      } else if (mode === "week") {
        title = `${short(days[0])} to ${short(days[6])} ${days[6].getFullYear()}`;
        main = h("div.cal-week", days.map((d) => {
          const iso = G.fmt.isoDate(d), own = byDay.get(iso) || [];
          return h("div.cal-column", { class: iso === today ? "today" : "" },
            h("button.cal-column-head", { type: "button", onclick: () => pick(iso, "day") },
              d.toLocaleDateString(undefined, { weekday: "short", day: "numeric" })),
            own.map(entry));
        }));
      } else {
        title = day.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
        main = h("div.section", chosen.length ? list(chosen) : h("p.muted", "Nothing planned."));
      }

      const unit = mode;
      page.replaceChildren(
        G.pageHeader("Calendar",
          G.button("Import", { icon: "upload", title: "Import an .ics file", onclick: () => file.click() }),
          G.button("Export", { icon: "download", title: "Export events as .ics", onclick: exportFile }),
          G.button("Add event", { kind: "primary", icon: "plus", onclick: add })),
        h("div.row.wrap",
          h("div.row", MODES.map(([id, name]) => {
            const button = G.button(name, { onclick: () => pick(selected, id) });
            button.setAttribute("aria-pressed", String(id === mode));
            return button;
          })),
          h("div.spacer"),
          G.button("", { kind: "icon-only", icon: "chevron-left", title: "Previous " + unit, onclick: () => move(-1) }),
          h("strong.cal-month", title),
          G.button("", { kind: "icon-only", icon: "chevron-right", title: "Next " + unit, onclick: () => move(1) }),
          G.button("Today", { onclick: () => pick(G.fmt.isoDate()) })),
        mode === "week" ? main : h("div.grid-2", main,
          h("div.stack",
            mode === "month" && h("div.section", h("h3", G.fmt.day(selected)),
              chosen.length ? list(chosen) : h("p.muted", "Nothing planned.")),
            h("div.section", h("h3", "Upcoming"),
              next.length ? list(next) : h("p.muted", "No upcoming events.")))));
    }

    await draw();
    const offs = ["calendar.changed", "tasks.changed", "study.changed"].map((topic) => G.on(topic, draw));
    return () => { alive = false; offs.forEach((off) => off()); };
  }

  G.view({ id: "calendar", title: "Calendar", icon: "calendar", order: 60, module: "calendar", mount });

  G.widget({
    id: "upcoming", title: "Upcoming", module: "calendar", order: 20, column: "side",
    render(el) {
      let alive = true, token = 0;
      const draw = async () => {
        const mine = ++token;
        const events = await G.try("calendar.upcoming", { limit: 4, today: G.fmt.isoDate() });
        if (!events || !alive || mine !== token) return;
        el.replaceChildren(
          events.length ? h("ul.list", events.map((e) => row(e))) : h("p.muted", "No upcoming events."),
          G.button("Open calendar", { kind: "ghost sm", icon: "calendar", onclick: () => G.go("calendar") }));
      };
      draw();
      const off = G.on("calendar.changed", draw);
      return () => { alive = false; off(); };
    },
  });
})();
