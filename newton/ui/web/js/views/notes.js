/* Notes: list on the left, autosaving markdown+LaTeX editor on the right. */
(function () {
  "use strict";
  const G = window.Newton;
  const h = G.h;

  const subjectOptions = (none) => [["", none], ...Object.entries(G.subjects)];

  async function mount(root, arg) {
    root.classList.add("flush");
    let note = null, dirty = false, timer = 0, saving = Promise.resolve();
    let preview = false, listToken = 0, openToken = 0, alive = true;
    const filter = { query: "", subject: "", formula: false };

    const list = h("ul.chat-list");
    const main = h("div.notes-main");
    const status = h("span.muted.small", { role: "status" });

    async function refresh() {
      const mine = ++listToken;
      const notes = await G.try("notes.list", filter);
      if (!notes || mine !== listToken || !alive) return;
      list.replaceChildren(...notes.map((n) =>
        h("li", h("button.chat-item", { type: "button", "aria-current": note && note.id === n.id ? "true" : "false",
          onclick: () => open(n.id) },
          G.subjectMark(n.subject), h("span.truncate", n.title),
          n.formula ? h("span.chip.accent", "ƒ") : null, n.pinned ? G.icon("pin", 13) : null))));
      if (!notes.length) list.append(h("li.group", "No notes found"));
    }

    /* Saves are chained so an older body can never overwrite a newer one. */
    function flush() {
      clearTimeout(timer);
      if (!note || !dirty) return saving;
      dirty = false;
      const target = note;
      const { id, title, body, subject, pinned, formula } = target;
      saving = saving.then(async () => {
        try {
          await G.api("notes.update", { id, title, body, subject, pinned: !!pinned, formula: !!formula });
          if (note === target && !dirty) status.textContent = "Saved";
          if (alive) refresh();
        } catch (err) {
          if (note === target) { dirty = true; status.textContent = "Not saved"; }
          G.toast(err.message, { kind: "error" });
        }
      });
      return saving;
    }

    function change(key, value) {
      note[key] = value;
      dirty = true;
      status.textContent = "Saving…";
      clearTimeout(timer);
      timer = setTimeout(flush, 600);
    }

    async function open(id) {
      const mine = ++openToken;
      await flush();
      const found = await G.try("notes.get", { id });
      if (!found || mine !== openToken || !alive) return;
      note = found; dirty = false; status.textContent = "";
      draw(); refresh();
    }

    async function create() {
      await flush();
      const made = await G.try("notes.create", { subject: filter.subject, formula: filter.formula });
      if (made) { preview = false; await open(made.id); }
    }

    async function remove() {
      const target = note;
      if (!(await G.confirm("Delete note", `Delete "${target.title}"? This cannot be undone.`,
        { label: "Delete", danger: true }))) return;
      clearTimeout(timer);
      dirty = false;
      await saving;
      await G.try("notes.delete", { id: target.id });
      if (note === target) { note = null; draw(); }
      refresh();
    }

    function flag(key, label, icon) {
      const button = G.button(label, { kind: "sm", icon, onclick: () => {
        change(key, note[key] ? 0 : 1);
        button.setAttribute("aria-pressed", String(!!note[key]));
        flush();
      } });
      button.setAttribute("aria-pressed", String(!!note[key]));
      return button;
    }

    function draw() {
      if (!note) {
        main.replaceChildren(G.empty("No note open", "Pick a note or start a new one. LaTeX works: $E = mc^2$",
          G.button("New note", { kind: "primary", icon: "plus", onclick: create })));
        return;
      }
      const title = h("input.input.notes-title", { value: note.title, maxlength: 200, "aria-label": "Title",
        oninput: (e) => change("title", e.target.value) });
      const subject = G.select(subjectOptions("No subject"), note.subject,
        (v) => { change("subject", v); flush(); });
      subject.classList.add("auto");
      const content = preview
        ? G.md(note.body || "*Nothing to preview yet.*")
        : h("textarea.input.notes-body", { value: note.body, "aria-label": "Note body",
            placeholder: "Markdown and LaTeX: $v = u + at$ or $$\\int_0^1 x^2\\,dx$$",
            oninput: (e) => change("body", e.target.value) });
      const tab = (label, value) => h("button.tab", { type: "button", role: "tab",
        "aria-selected": String(preview === value), onclick: () => { preview = value; draw(); flush(); } }, label);
      main.replaceChildren(
        title,
        h("div.row.wrap", subject, flag("pinned", "Pin", "pin"), flag("formula", "Formula", "star"),
          h("div.spacer"), status,
          G.button("", { kind: "ghost sm icon-only", icon: "trash-2", title: "Delete note", onclick: remove })),
        h("div.tabs", { role: "tablist" }, tab("Write", false), tab("Preview", true)),
        h("div.notes-content", content));
    }

    const search = h("input.input", { type: "search", placeholder: "Search notes…", "aria-label": "Search notes",
      oninput: (e) => { filter.query = e.target.value; refresh(); } });
    const formulas = h("label.row.small", h("input", { type: "checkbox",
      onchange: (e) => { filter.formula = e.target.checked; refresh(); } }), "Formulas only");

    root.append(
      h("aside.chat-side",
        G.button("New note", { kind: "primary", icon: "plus", onclick: create }),
        search,
        G.select(subjectOptions("All subjects"), "", (v) => { filter.subject = v; refresh(); }),
        formulas, list),
      main);
    draw();
    await refresh();
    if (Number(arg)) await open(Number(arg));

    const off = G.on("notes.changed", () => refresh());
    return () => { flush(); alive = false; off(); };
  }

  G.view({ id: "notes", title: "Notes", icon: "notebook-pen", order: 70, module: "notes", mount });
})();
