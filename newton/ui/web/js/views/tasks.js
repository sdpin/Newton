(function () {
  "use strict";
  const G = window.Newton;
  const h = G.h;
  const FILTERS = [["today", "Today"], ["upcoming", "Upcoming"], ["done", "Done"],
    ["lists", "Checklists"]];
  const PRIORITY = [["0", "Low"], ["1", "Normal"], ["2", "High"]];
  const REPEAT = [["", "No repeat"], ["daily", "Daily"], ["weekly", "Weekly"]];
  const subjectOptions = () => [["", "No subject"], ...Object.entries(G.subjects)];

  function fields(task = {}) {
    const title = h("input.input", { value: task.title || "", maxlength: 200, required: true,
      placeholder: "What needs doing?", "aria-label": "Task title" });
    const subject = G.select(subjectOptions(), task.subject || "");
    const priority = G.select(PRIORITY, task.priority ?? 1);
    const due = h("input.input", { type: "date", value: task.due || "", "aria-label": "Due date" });
    const recurrence = G.select(REPEAT, task.recurrence || "");
    return {
      title, subject, priority, due, recurrence,
      values: () => ({ title: title.value, subject: subject.value, priority: Number(priority.value),
        due: due.value, recurrence: recurrence.value }),
    };
  }

  async function edit(task) {
    const f = fields(task);
    const ok = await G.modal({
      title: "Edit task",
      body: h("div.stack", G.field("Title", f.title), G.field("Subject", f.subject),
        G.field("Priority", f.priority), G.field("Due", f.due), G.field("Repeat", f.recurrence)),
      actions: (close) => [G.button("Cancel", { onclick: () => close() }),
        G.button("Save", { kind: "primary", onclick: () => close(true) })],
    });
    if (ok) await G.try("tasks.update", { task_id: task.id, ...f.values() });
  }

  function row(task, compact) {
    const late = !task.done && task.due && task.due < G.fmt.isoDate();
    return h("li", { class: task.done ? "done" : "" },
      h("input", { type: "checkbox", checked: task.done, "aria-label": "Complete " + task.title,
        onchange: (e) => G.try("tasks.set_done", { task_id: task.id, done: e.target.checked }) }),
      G.subjectMark(task.subject),
      h("span.grow.truncate.title", { title: task.title }, task.title),
      task.priority === 2 && h("span.chip.warn", "High"),
      !compact && task.recurrence && h("span.chip", G.icon("repeat", 12), task.recurrence),
      task.due && h("span.chip", { class: late ? "danger" : "" }, G.fmt.day(task.due)),
      !compact && h("span.actions",
        G.button("", { icon: "pencil-line", kind: "ghost sm icon-only", title: "Edit", onclick: () => edit(task) }),
        G.button("", { icon: "x", kind: "ghost sm icon-only", title: "Delete", onclick: async () => {
          if (await G.confirm("Delete task?", task.title, { label: "Delete", danger: true }))
            G.try("tasks.delete", { task_id: task.id });
        } })));
  }

  let current = "today";

  async function listForm() {
    const data = await G.try("tasks.templates");
    if (!data) return null;
    const template = G.select(data.templates.map((t) => [t.id, t.name]), "chapter", () => {
      chapter.classList.toggle("hidden", template.value !== "chapter");
    });
    const chapter = h("select.input", { "aria-label": "Chapter" }, data.subjects.map((s) =>
      h("optgroup", { label: s.name }, s.chapters.map((c) => h("option", { value: c.id }, c.name)))));
    const due = h("input.input", { type: "date", "aria-label": "Target date" });
    return h("form.card.task-add", { onsubmit: async (e) => {
      e.preventDefault();
      await G.try("tasks.add_checklist", { template: template.value, chapter: chapter.value, due: due.value });
    } }, h("div.row.wrap", template, chapter, due,
      h("button.btn.primary", { type: "submit" }, G.icon("plus"), h("span", "Add checklist"))));
  }

  function checklist(list) {
    const percent = list.total ? (100 * list.done_count) / list.total : 0;
    return h("div.card.check-card",
      h("div.row", G.subjectMark(list.subject), h("h3.truncate.check-title", { title: list.title }, list.title),
        list.due && h("span.chip", G.fmt.day(list.due)),
        h("span.chip.num", { class: list.done_count === list.total ? "ok" : "" }, `${list.done_count}/${list.total}`),
        G.button("", { icon: "x", kind: "ghost sm icon-only", title: "Delete checklist", onclick: async () => {
          if (await G.confirm("Delete checklist?", list.title, { label: "Delete", danger: true }))
            G.try("tasks.delete_checklist", { checklist_id: list.id });
        } })),
      h("div.bar", { role: "progressbar", "aria-label": list.title + " progress",
        "aria-valuenow": String(Math.round(percent)) },
        h("i", { dataset: { subject: list.subject }, style: { width: percent + "%" } })),
      h("div.check-items", list.items.map((item) => h("label", { class: item.done ? "done" : "" },
        h("input", { type: "checkbox", checked: item.done,
          onchange: (e) => G.try("tasks.set_item", { item_id: item.id, done: e.target.checked }) }),
        h("span", item.title)))));
  }

  G.view({
    id: "tasks", title: "Tasks", icon: "list-checks", order: 30, module: "tasks",
    mount(root) {
      const f = fields();
      const body = h("div");
      let request = 0;
      const tabs = FILTERS.map(([id, label]) => h("button.tab", { type: "button", role: "tab",
        onclick: () => { current = id; load(); } }, label));
      async function load() {
        const mine = ++request;
        tabs.forEach((t, i) => t.setAttribute("aria-selected", String(FILTERS[i][0] === current)));
        const lists = current === "lists";
        form.classList.toggle("hidden", lists);
        adder.classList.toggle("hidden", !lists);
        if (lists) {
          const all = await G.try("tasks.checklists");
          if (mine !== request || !all) return;
          body.replaceChildren(all.length ? h("div.stack", all.map(checklist))
            : G.empty("No checklists yet", "Pick a chapter or a mock test day above to track preparation."));
          return;
        }
        const tasks = await G.try("tasks.list", { filter: current });
        if (mine !== request || !tasks) return;
        body.replaceChildren(tasks.length ? h("ul.list", tasks.map((t) => row(t)))
          : G.empty(current === "done" ? "Nothing completed yet" : "All clear",
            current === "done" ? "Finished tasks show up here." : "Add a task above to plan your study."));
      }
      const form = h("form.card.task-add", { onsubmit: async (e) => {
        e.preventDefault();
        if (!f.title.value.trim()) return f.title.focus();
        if (await G.try("tasks.add", f.values())) { f.title.value = ""; f.title.focus(); }
      } },
        h("div.row", f.title, h("button.btn.primary", { type: "submit" }, G.icon("plus"), h("span", "Add task"))),
        h("div.row.wrap", f.subject, f.priority, f.due, f.recurrence));
      const adder = h("div");
      root.append(h("div.page", G.pageHeader("Tasks"), h("div.tabs", { role: "tablist" }, tabs), form, adder, body));
      listForm().then((el) => el && adder.append(el));
      const off = G.on("tasks.changed", load);
      load();
      f.title.focus();
      return off;
    },
  });

  G.widget({
    id: "tasks.today", title: "Today's tasks", module: "tasks", order: 20, column: "main",
    render(el) {
      const body = h("div");
      el.append(body);
      let request = 0;
      async function load() {
        const mine = ++request;
        const tasks = await G.try("tasks.today");
        if (mine !== request || !tasks) return;
        body.replaceChildren(
          tasks.length ? h("ul.list", tasks.slice(0, 6).map((t) => row(t, true)))
            : h("p.muted", "Nothing due today."),
          G.button(tasks.length > 6 ? `All ${tasks.length} tasks` : "Open tasks",
            { kind: "ghost sm", onclick: () => G.go("tasks") }));
      }
      const off = G.on("tasks.changed", load);
      load();
      return off;
    },
  });
})();
