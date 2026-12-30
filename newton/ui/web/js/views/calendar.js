/* Calendar: month grid + agenda, and the "Upcoming" dashboard widget. */
(function () {
  "use strict";
  const G = window.Newton;
  const h = G.h;

  const KINDS = [["exam", "Exam"], ["mock", "Mock test"], ["revision", "Revision"],
    ["assignment", "Assignment"], ["personal", "Personal"]];
  const KIND_LABEL = Object.fromEntries(KINDS);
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

  async function mount(root) {
    let selected = G.fmt.isoDate();
    let month = new Date(selected + "T00:00:00");
    month.setDate(1);
    let token = 0, alive = true;
    const page = h("div.page.cal-page");
    root.append(page);

    function move(delta) {
      month = new Date(month.getFullYear(), month.getMonth() + delta, 1);
      selected = G.fmt.isoDate(month);
      draw();
    }

    async function add() {
      const made = await addEvent(selected);
      if (made) {
        selected = made.date;
        month = new Date(made.date.slice(0, 7) + "-01T00:00:00");
        draw();
      }
    }

    async function draw() {
      const mine = ++token;
      const offset = (month.getDay() + 6) % 7; // weeks start on Monday
      const days = Array.from({ length: 42 }, (_, i) =>
        new Date(month.getFullYear(), month.getMonth(), 1 - offset + i));
      const [events, next] = await Promise.all([
        G.try("calendar.list", { start: G.fmt.isoDate(days[0]), end: G.fmt.isoDate(days[41]) }),
        G.try("calendar.upcoming", { limit: 8, today: G.fmt.isoDate() })]);
      if (!events || !next || mine !== token || !alive) return;

      const byDay = new Map();
      for (const e of events) byDay.set(e.date, [...(byDay.get(e.date) || []), e]);
      const today = G.fmt.isoDate();

      const cells = days.map((d) => {
        const iso = G.fmt.isoDate(d), own = byDay.get(iso) || [];
        return h("button.cal-day", {
          type: "button",
          class: [d.getMonth() !== month.getMonth() && "outside", iso === today && "today"].filter(Boolean).join(" "),
          "aria-pressed": String(iso === selected),
          "aria-label": `${d.toDateString()}, ${own.length} events`,
          onclick: () => { selected = iso; draw(); },
        }, h("span.num", d.getDate()),
          own.slice(0, 2).map((e) => h("span.cal-event.truncate", { dataset: { kind: e.kind }, title: e.title }, e.title)),
          own.length > 2 && h("span.muted.small", `+${own.length - 2}`));
      });

      const chosen = byDay.get(selected) || [];
      page.replaceChildren(
        G.pageHeader("Calendar",
          G.button("", { kind: "icon-only", icon: "chevron-left", title: "Previous month", onclick: () => move(-1) }),
          h("strong.cal-month", month.toLocaleDateString(undefined, { month: "long", year: "numeric" })),
          G.button("", { kind: "icon-only", icon: "chevron-right", title: "Next month", onclick: () => move(1) }),
          G.button("Today", { onclick: () => {
            selected = G.fmt.isoDate(); month = new Date(selected.slice(0, 7) + "-01T00:00:00"); draw(); } }),
          G.button("Add event", { kind: "primary", icon: "plus", onclick: add })),
        h("div.grid-2",
          h("div.cal-grid",
            ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((n) => h("span.cal-head", n)), cells),
          h("div.stack",
            h("div.section", h("h3", G.fmt.day(selected)),
              chosen.length ? h("ul.list", chosen.map((e) => row(e, remove)))
                : h("p.muted", "Nothing planned.")),
            h("div.section", h("h3", "Upcoming"),
              next.length ? h("ul.list", next.map((e) => row(e, remove)))
                : h("p.muted", "No upcoming events.")))));
    }

    await draw();
    const off = G.on("calendar.changed", draw);
    return () => { alive = false; off(); };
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
