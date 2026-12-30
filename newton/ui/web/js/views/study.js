(function () {
  "use strict";
  const G = window.Newton;
  const h = G.h;

  /* Re-draws on data changes; returns the cleanup function. */
  function live(el, draw) {
    let run = 0, alive = true;
    const refresh = async () => {
      const mine = ++run;
      try {
        const nodes = await draw();
        if (alive && mine === run) el.replaceChildren(...nodes.filter(Boolean));
      } catch (err) {
        if (alive) el.replaceChildren(h("p.muted", err.message));
      }
    };
    const offs = ["study.changed", "focus.finished", "settings.changed"].map((t) => G.on(t, refresh));
    refresh();
    return () => { alive = false; offs.forEach((off) => off()); };
  }

  function ring(s) {
    const el = h("div.study-ring", { role: "img", "aria-label": `${s.today} of ${s.goal} minutes today` },
      h("div", h("strong", G.fmt.minutes(s.today)), h("span.muted.small", "of " + G.fmt.minutes(s.goal))));
    el.style.setProperty("--p", Math.min(100, (100 * s.today) / (s.goal || 1)));
    return el;
  }

  function chart(days, labels) {
    const peak = Math.max(60, ...days.map((d) => d.minutes));
    return h("div.study-chart", days.map((d) => {
      const bar = h("i");
      bar.style.height = `${(80 * d.minutes) / peak}%`;
      const date = new Date(d.day + "T00:00:00");
      return h("div.study-col", { title: `${G.fmt.day(d.day)}: ${G.fmt.minutes(d.minutes)}` }, bar,
        labels && h("span", date.toLocaleDateString(undefined, { weekday: "narrow" })));
    }));
  }

  function meter(value, subject) {
    const fill = h("i", { dataset: { subject: subject || "" } });
    fill.style.width = `${Math.round(100 * value)}%`;
    return h("div.bar", fill);
  }

  const section = (title, ...body) => h("section.card.stack", h("h3", title), ...body);

  function reviews(queue) {
    if (!queue.due.length) return h("p.muted", "Nothing due. Doubts you ask come back here for revision.");
    return h("ul.list", queue.due.map((item) =>
      h("li", G.subjectMark(item.subject),
        h("div.grow", h("div.truncate", item.name), item.label && h("div.muted.small.truncate", item.label)),
        item.conversation_id && G.button("Open", { kind: "ghost sm", onclick: () => G.go("chat/" + item.conversation_id) }),
        [["wrong", "Wrong"], ["helped", "Needed help"], ["shaky", "Shaky"], ["solid", "Solid"]].map(([v, text]) =>
          G.button(text, { kind: "sm", onclick: () => G.try("study.review", { id: item.id, outcome: v }) })))));
  }

  const subjectName = (id) => G.subjects[id] || id;

  function weekly(r) {
    const group = (title, items, none, line) => h("div.study-group", h("h4", title),
      items.length ? h("ul", items.map((i) => h("li", line(i)))) : h("p.muted.small", none));
    const chapter = (i, note) => [G.subjectMark(i.subject), h("span.grow", i.name), note && h("span.muted.small", note)];
    return [
      h("p", h("strong", `${G.fmt.minutes(r.minutes)} of ${G.fmt.minutes(r.goal_minutes)}`),
        ` studied on ${r.days_studied} of 7 days (${G.fmt.day(r.from)} to ${G.fmt.day(r.to)}).`),
      meter(Math.min(1, r.minutes / (r.goal_minutes || 1))),
      h("div.study-report",
        group("Strongest subjects", r.strongest, "Not enough attempts to judge yet.",
          (i) => [G.subjectMark(i.subject), h("span.grow", subjectName(i.subject)),
            h("span.muted.small", `${i.percent}% on ${i.attempts} attempts`)]),
        group("Weakest concepts", r.weakest, "None stand out yet.", (i) => chapter(i)),
        group("Repeatedly struggled with", r.struggled, "No repeats in the last four weeks.",
          (i) => chapter(i, `${i.times} times`)),
        group(`Not revised (${r.not_revised_total})`, r.not_revised, "Nothing is waiting.",
          (i) => chapter(i, i.reason))),
      h("h4", "Priorities for next week"),
      r.priorities.length
        ? h("ol.study-priorities", r.priorities.map((p) => h("li", p.text, h("span.muted.small", ` · ${p.reason}`))))
        : h("p.muted.small", "Nothing to flag. Keep the same rhythm."),
      h("p.muted.small", "Worked out on this computer from your study log, doubts and revision answers."),
    ];
  }

  async function logDialog() {
    const minutes = h("input.input", { type: "number", min: 1, max: 960, value: 30 });
    const subject = G.select([["", "Other"], ...Object.entries(G.subjects)], "");
    const day = h("input.input", { type: "date", value: G.fmt.isoDate(), max: G.fmt.isoDate() });
    const ok = await G.modal({ title: "Log study time",
      body: h("div.stack", G.field("Minutes", minutes), G.field("Subject", subject), G.field("Day", day)),
      actions: (close) => [G.button("Cancel", { onclick: () => close() }),
        G.button("Save", { kind: "primary", onclick: () => close(true) })] });
    if (ok) G.try("study.log", { minutes: minutes.value, subject: subject.value, day: day.value });
  }

  async function testDialog() {
    const name = h("input.input", { maxlength: 120, placeholder: "Mock 1" });
    const score = h("input.input", { type: "number" });
    const max = h("input.input", { type: "number", value: 300 });
    const ok = await G.modal({ title: "Add mock test score",
      body: h("div.stack", G.field("Test", name), G.field("Score", score), G.field("Out of", max)),
      actions: (close) => [G.button("Cancel", { onclick: () => close() }),
        G.button("Save", { kind: "primary", onclick: () => close(true) })] });
    if (ok && score.value !== "") G.try("study.add_test", { name: name.value, score: score.value, max_score: max.value });
  }

  async function goalDialog() {
    const value = await G.ask("Daily goal in minutes", String(G.settings["study.daily_goal_minutes"] || 240));
    if (value) G.try("study.set_goal", { minutes: value });
  }

  function mount(root) {
    const page = h("div.page");
    const body = h("div.stack");
    const open = new Set();
    page.append(G.pageHeader("Progress",
      G.button("Set goal", { kind: "ghost", onclick: goalDialog }),
      G.button("Add test score", { onclick: testDialog }),
      G.button("Log time", { kind: "primary", onclick: logDialog })), body);
    root.append(page);

    return live(body, async () => {
      const [s, subjects, queue, weak, mock, report] = await Promise.all(
        ["stats", "chapters", "queue", "weak", "tests", "report"].map((name) => G.api("study." + name)));
      const stat = (label, value) => h("div.card", h("span.muted.small", label), h("strong", value));
      const top = Math.max(1, ...Object.values(s.subjects));
      return [
        h("div.study-stats", h("div.card.row", ring(s)), stat("Streak", `${s.streak} day${s.streak === 1 ? "" : "s"}`),
          stat("Last 7 days", G.fmt.minutes(s.week.reduce((n, d) => n + d.minutes, 0))),
          stat("Last 30 days", G.fmt.minutes(s.month_total))),
        section("Weekly report", ...weekly(report)),
        section("This week", chart(s.week, true)),
        section("Last 30 days", chart(s.month, false),
          Object.entries(s.subjects).map(([id, mins]) =>
            h("div", h("div.row.small", h("span", G.subjects[id] || "Other"), h("span.spacer"), G.fmt.minutes(mins)),
              meter(mins / top, id)))),
        section(`Revise today (${queue.total})`, reviews(queue)),
        section("Weak chapters", weak.length
          ? h("div.row.wrap", weak.map((w) => h("span.chip.warn", w.name)))
          : h("p.muted", "None yet. A chapter needs three attempts before it can show here.")),
        section("Syllabus", subjects.map((subject) => {
          const done = subject.chapters.filter((c) => c.status === "done" || c.status === "revised").length;
          const details = h("details", { open: open.has(subject.id),
            ontoggle: (e) => open[e.target.open ? "add" : "delete"](subject.id) },
            h("summary", `${subject.name}: ${done} of ${subject.chapters.length} done`),
            subject.chapters.map((c) => h("div.study-chapter", h("span", c.name),
              h("select.input.auto", { "aria-label": `Status of ${c.name}`,
                onchange: (e) => G.try("study.set_chapter", { chapter: c.id, status: e.target.value }) },
                [["todo", "To do"], ["learning", "Learning"], ["done", "Done"], ["revised", "Revised"]]
                  .map(([v, text]) => h("option", { value: v, selected: v === c.status }, text))))));
          return h("div", meter(done / subject.chapters.length, subject.id), details);
        })),
        section("Mock tests",
          mock.trend !== null && h("p", `Latest is ${Math.abs(mock.trend)} points ${mock.trend >= 0 ? "above" : "below"} your recent average.`),
          mock.tests.length ? h("table.data", h("tbody", mock.tests.slice().reverse().map((t) =>
            h("tr", h("td", G.fmt.day(t.day)), h("td", t.name), h("td", `${t.score} / ${t.max_score}`),
              h("td", `${t.percent}%`),
              h("td", G.button("Delete", { kind: "ghost sm", onclick: async () => {
                if (await G.confirm("Delete score", `Delete ${t.name}?`, { label: "Delete", danger: true }))
                  G.try("study.delete_test", { id: t.id });
              } }))))))
            : h("p.muted", "No scores yet.")),
      ];
    });
  }

  G.view({ id: "study", title: "Progress", icon: "chart-column", order: 50, module: "study", mount });
  G.widget({ id: "study-goal", title: "Today's goal", module: "study", order: 20, column: "side",
    render: (el) => live(el, async () => {
      const s = await G.api("study.stats");
      return [h("div.row", ring(s), h("span.muted", `${s.streak} day streak`))];
    }) });
  G.widget({ id: "study-week", title: "This week", module: "study", order: 30, column: "side",
    render: (el) => live(el, async () => [chart((await G.api("study.stats")).week, true)]) });
  G.widget({ id: "study-report", title: "Weekly report", module: "study", order: 50, column: "main",
    render: (el) => live(el, async () => {
      const r = await G.api("study.report");
      return [
        h("p.small", `${G.fmt.minutes(r.minutes)} of ${G.fmt.minutes(r.goal_minutes)} this week`),
        meter(Math.min(1, r.minutes / (r.goal_minutes || 1))),
        r.priorities.length
          ? h("ol.study-priorities", r.priorities.slice(0, 3).map((p) => h("li", p.text, h("span.muted.small", ` · ${p.reason}`))))
          : h("p.muted.small", "No priorities to flag yet."),
        G.button("Full report", { kind: "ghost sm", onclick: () => G.go("study") })];
    }) });
  G.widget({ id: "study-revise", title: "Revise today", module: "study", order: 40, column: "main",
    render: (el) => live(el, async () => {
      const queue = await G.api("study.queue", { limit: 3 });
      return [reviews(queue), queue.total > 3 && G.button(`All ${queue.total}`, { kind: "ghost", onclick: () => G.go("study") })];
    }) });
})();
