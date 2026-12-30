/* Research: ask, watch progress, read a cited report, keep past reports. */
(function () {
  "use strict";
  const G = window.Newton;
  const h = G.h;

  const cites = (nums) => nums.map((n) => `[${n}]`).join(" ");

  function asNote(data) {
    const from = (n) => data.sources.find((s) => s.n === n);
    const blocks = (list) => list.map((b) => (b.heading ? `### ${b.heading}\n\n` : "") +
      `${b.text} ${b.cites.length ? cites(b.cites) : "(not from sources)"}`).join("\n\n");
    return [
      blocks(data.blocks),
      "## Where sources disagree",
      (data.disagreements || []).length ? blocks(data.disagreements) : "No disagreement found in the checked quotes.",
      ...(data.followups || []).map((f) => `## Follow-up: ${f.question}\n\n${blocks(f.blocks)}`),
      "## Citations",
      data.evidence.map((e) => `[${e.n}] "${e.quote}" (${from(e.source).title}, ${from(e.source).url})`).join("\n\n"),
    ].join("\n\n");
  }

  G.view({
    id: "research",
    title: "Research",
    icon: "telescope",
    order: 65,
    module: "research",
    mount(root, arg) {
      let alive = true;
      let shown = Number(arg) || 0;
      let wasRunning = false;

      const input = h("textarea.input", { rows: 2, maxlength: 500, "aria-label": "Research question",
        placeholder: "What do you want to understand? e.g. Why does a spinning top precess?",
        onkeydown: (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); start(); } } });
      const go = G.button("Research", { icon: "telescope", kind: "primary", onclick: () => start() });
      const stop = G.button("Cancel", { icon: "circle-stop", onclick: () => G.try("research.cancel") });
      const progress = h("div.research-progress", { role: "status" });
      const report = h("article.research-report");
      const saved = h("ul.list");

      async function start() {
        const question = input.value.trim();
        if (!question || go.disabled) return;
        go.disabled = true;
        const state = await G.try("research.start", { question });
        if (!state && alive) go.disabled = false;
      }

      function status(state) {
        if (!alive) return;
        go.disabled = state.running;
        stop.classList.toggle("hidden", !state.running);
        progress.classList.toggle("running", state.running);
        progress.classList.toggle("error", !!state.error);
        const text = state.error || (state.stage === "idle" ? "" : state.message);
        progress.classList.toggle("hidden", !text);
        progress.replaceChildren(h("strong", text),
          state.running && state.queries.length
            ? h("div.row.wrap", state.queries.map((q) => h("span.chip", q))) : "");
        if (wasRunning && state.stage === "done") open(state.report_id);
        wasRunning = state.running;
      }

      async function open(id) {
        const data = await G.try("research.open", { id });
        if (!alive || !data) return;
        shown = data.id;
        const quotes = new Map();
        const jump = (n) => {
          const el = quotes.get(n);
          el.scrollIntoView({ block: "center" });
          el.focus();
        };
        const source = (n) => data.sources.find((s) => s.n === n);
        const block = (b) => h("section.research-block",
          b.heading && h("h3", b.heading),
          h("p", b.text, " ", b.cites.map((n) =>
            h("button.research-cite", { type: "button", title: "Show quote " + n, onclick: () => jump(n) }, `[${n}]`))),
          !b.cites.length && h("span.chip.warn", "Not from sources"),
          b.unchecked_numbers.length > 0 &&
            h("span.chip.warn", "Check numbers: " + b.unchecked_numbers.join(", ")));
        const followup = (f) => h("section.research-followup", h("h4", f.question), f.blocks.map(block));
        const thread = h("div.stack", (data.followups || []).map(followup));
        const subject = G.select([["", "No subject"], ...Object.entries(G.subjects)], "");
        subject.classList.add("auto");
        subject.setAttribute("aria-label", "Subject for the note");
        const save = G.button("Save to notes", { icon: "notebook-pen", kind: "sm", onclick: async () => {
          save.disabled = true;
          const fresh = await G.try("research.open", { id: data.id });
          const note = fresh && await G.try("notes.create",
            { title: fresh.question.slice(0, 200), body: asNote(fresh), subject: subject.value });
          if (note) G.toast("Saved to notes", { action: { label: "Open notes", run: () => G.go("notes/" + note.id) } });
          save.disabled = false;
        } });
        const follow = h("input.input", { maxlength: 500, "aria-label": "Follow-up question",
          placeholder: "Ask a follow-up about this report",
          onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); ask(); } } });
        const send = G.button("Ask", { onclick: () => ask() });
        const waiting = h("p.muted.small.hidden", { role: "status" }, "Writing an answer…");
        async function ask() {
          const question = follow.value.trim();
          if (!question || send.disabled) return;
          send.disabled = true;
          waiting.classList.remove("hidden");
          const answer = await G.try("research.ask", { id: data.id, question });
          send.disabled = false;
          waiting.classList.add("hidden");
          if (!answer) return;
          data.followups = [...(data.followups || []), answer];
          thread.append(followup(answer));
          follow.value = "";
        }
        report.replaceChildren(
          h("h2", data.question),
          G.hasModule("notes") && h("div.row", subject, save),
          h("p.muted.small", "Quote checked: each quote below was found on the fetched page. " +
            "That is not the same as fact checked."),
          ...data.blocks.map(block),
          h("h3", "Where sources disagree"),
          ...((data.disagreements || []).length ? data.disagreements.map(block)
            : [h("p.muted.small", data.disagreements
              ? "No disagreement found between the checked quotes. That does not mean none exists."
              : "This report was saved before disagreements were checked.")]),
          h("h3", "Follow-up questions"),
          thread,
          h("div.row", follow, send),
          waiting,
          h("p.muted.small", "Answered by your AI provider from this report's quotes. Nothing new is fetched."),
          h("h3", "Citations"),
          h("ol.research-evidence", data.evidence.map((e) => {
            const from = source(e.source);
            const item = h("li", { tabindex: "-1" },
              h("span.research-n", `[${e.n}]`),
              h("div", h("blockquote", e.quote),
                h("a", { href: from.url }, from.title),
                h("span.muted.small", ` · ${from.license}`)));
            quotes.set(e.n, item);
            return item;
          })));
        list();
      }

      async function list() {
        const rows = await G.try("research.list");
        if (!alive || !rows) return;
        saved.replaceChildren(...rows.map((r) => h("li", { class: r.id === shown ? "current" : "" },
          h("button.research-open.grow", { type: "button", onclick: () => open(r.id) },
            h("span.truncate", r.question), h("span.muted.small", G.fmt.ago(r.created_at))),
          h("span.actions", G.button("", { icon: "x", kind: "ghost sm icon-only", title: "Delete report",
            onclick: async () => {
              if (!(await G.confirm("Delete report?", r.question, { label: "Delete", danger: true }))) return;
              await G.try("research.delete", { id: r.id });
              if (shown === r.id) { shown = 0; report.replaceChildren(); }
              list();
            } })))));
        if (!rows.length) saved.replaceChildren(h("li.muted.small", "Saved reports appear here."));
      }

      root.append(h("div.page.research",
        G.pageHeader("Research"),
        h("div.card.stack", input,
          h("div.row", h("span.muted.small", "Searches Wikipedia, then your AI provider writes from checked quotes."),
            h("div.spacer"), stop, go)),
        progress,
        h("div.research-cols", report,
          h("aside.section", h("h3", "Saved reports"), saved))));

      const off = G.on("research.changed", status);
      G.try("research.status").then((s) => { if (s) status(s); });
      list();
      if (shown) open(shown);
      return () => { alive = false; off(); };
    },
  });
})();
