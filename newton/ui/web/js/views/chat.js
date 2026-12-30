(function () {
  "use strict";
  const G = window.Newton, h = G.h;
  let draft = "", mode = "", filter = "";
  const MAX_PDF = 12 * 1024 * 1024;
  const subjectOptions = (none) => [["", none], ...Object.entries(G.subjects)];

  /* Drop tag comments, including one that is still streaming in. */
  const clean = (text) => (text || "").replace(/<!--\s*jee\b[^<>]*-->/g, "")
    .replace(/\n?<!(-(-(\s*(j(e(e[^<>]*)?)?)?)?)?)?$/, "");

  const isPdf = (a) => a.mime === "application/pdf";
  const pdfChip = (a) => h("div.pdf-chip", { title: a.name }, G.icon("file-text", 20),
    h("span.truncate", a.name), h("span.muted", `${a.pages} ${a.pages === 1 ? "page" : "pages"}`));

  /* Extra params for a send, or null if the user declined to upload their files. */
  async function consent(params) {
    if (!G.settings["privacy.confirm_external"]) return {};
    const out = await G.api("chat.outgoing", params);
    if (!out.confirm) return {};
    const ok = await G.modal({
      title: "Send these files?",
      body: h("div.stack",
        h("p", "They will leave this computer for ", h("strong", out.host), ", model ", h("strong", out.model), "."),
        h("div.consent-files", out.attachments.map((a) =>
          isPdf(a) ? pdfChip(a) : h("img", { src: a.url, alt: a.name })))),
      actions: (close) => [G.button("Cancel", { onclick: () => close(false) }),
        G.button("Send", { kind: "primary", onclick: () => close(true) })],
    });
    return ok === true ? { confirmed: true } : null;
  }

  async function mount(root, arg) {
    root.classList.add("flush");
    const saved = arg === "saved";
    let id = arg && !saved ? Number(arg) : null;
    let busy = false, sending = false, query = "", pending = [], disposed = false, picker = null;
    const offs = [], nodes = new Map(), live = new Map();
    const modes = await G.api("chat.modes");
    mode = mode || G.settings["chat.default_mode"] || "teacher";

    const list = h("ul.chat-list");
    const search = h("input.input", { type: "search", placeholder: "Search doubts…", "aria-label": "Search doubts",
      oninput: (e) => { query = e.target.value; loadList(); } });
    const subjectFilter = G.select(subjectOptions("All subjects"), filter, (v) => {
      filter = v; loadList(); if (saved) loadSaved(); });
    subjectFilter.setAttribute("aria-label", "Filter by subject");
    const savedButton = G.button("Saved", { icon: "bookmark", kind: "ghost", onclick: () => G.go("chat/saved") });
    savedButton.setAttribute("aria-pressed", String(saved));
    const savedList = h("div.thread");
    const title = h("h2.truncate", "New doubt");
    const headActions = h("div.row");
    const thread = h("div.thread");
    const scroller = h("div.messages", thread);
    const tray = h("div.tray");
    const input = h("textarea", { rows: 2, placeholder: "Ask a doubt. Paste or drop a screenshot or PDF.", "aria-label": "Your question",
      value: draft, oninput: () => { draft = input.value; grow(); } });
    const modeSelect = G.select(modes.map((m) => [m.id, m.label]), mode, (v) => { mode = v; });
    modeSelect.classList.add("auto");
    modeSelect.setAttribute("aria-label", "Tutor mode (Alt+M)");
    const sendButton = G.button("Send", { kind: "primary", icon: "arrow-up", onclick: () => (busy ? stop() : send()) });
    const file = h("input.hidden", { type: "file", accept: "image/*,application/pdf,.pdf", multiple: true,
      onchange: () => { addFiles(file.files); file.value = ""; } });
    const where = h("span"), note = h("div.composer-note", where, h("span", "Check important results."));
    const composer = h("div.composer",
      tray, input,
      h("div.composer-bar",
        G.button("", { icon: "scan", kind: "ghost icon-only", title: "Ask about a screen region (Meta+Alt+G)",
          onclick: () => G.try("app.capture") }),
        G.button("", { icon: "paperclip", kind: "ghost icon-only", title: "Attach images or PDFs", onclick: () => file.click() }),
        modeSelect, h("div.spacer"), sendButton, file));

    const main = saved
      ? h("div.chat-main", h("div.chat-head", h("h2.truncate", "Saved answers")), h("div.messages", savedList))
      : h("div.chat-main", h("div.chat-head", title, headActions), scroller,
        h("div.composer-wrap", composer, note));
    root.append(
      h("aside.chat-side",
        G.button("New doubt", { icon: "plus", onclick: () => G.go("chat") }),
        savedButton, search, subjectFilter, list),
      main);

    const grow = () => { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 192) + "px"; };
    const atBottom = () => scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 80;
    const toBottom = () => { scroller.scrollTop = scroller.scrollHeight; };
    const setBusy = (value) => {
      busy = value;
      sendButton.replaceChildren(G.icon(value ? "circle-stop" : "arrow-up"), h("span", value ? "Stop" : "Send"));
    };

    async function loadList() {
      const rows = await G.api("chat.list", { query, subject: filter });
      if (disposed) return;
      let group = "";
      list.replaceChildren();
      for (const row of rows) {
        const label = row.pinned ? "Pinned" : G.fmt.day(G.fmt.isoDate(new Date(row.updated_at * 1000)));
        if (label !== group) { group = label; list.append(h("li.group", label)); }
        list.append(h("li", h("button.chat-item", { "aria-current": row.id === id ? "true" : "false",
          onclick: () => G.go("chat/" + row.id) }, G.subjectMark(row.subject), h("span.truncate", row.title))));
      }
      if (!rows.length) list.append(h("li.group", query || filter ? "No matches" : "Your doubts will appear here"));
    }

    async function loadSaved() {
      const rows = await G.api("chat.bookmarks", { subject: filter });
      if (disposed) return;
      savedList.replaceChildren(...rows.map((m) => h("article.card.saved",
        h("div.row", G.subjectMark(m.subject), h("strong.truncate", m.conversation_title),
          h("div.spacer"), h("span.muted.small", G.fmt.ago(m.created_at))),
        m.question && h("p.muted.small.saved-question", m.question),
        G.md(clean(m.content)),
        h("div.turn-actions",
          G.button("Open conversation", { kind: "sm", onclick: () => G.go("chat/" + m.conversation_id) }),
          G.button("Remove from saved", { kind: "ghost sm", icon: "bookmark", onclick: async () => {
            await G.try("chat.bookmark", { message_id: m.id, on: false }); loadSaved(); } })))));
      if (!rows.length) savedList.replaceChildren(G.empty("Nothing saved yet",
        filter ? "No saved answers for this subject." : "Use the bookmark button under an answer to keep it here."));
    }

    function zoom(shot) {
      G.modal({ title: "Screenshot", body: h("img.shot-full", { src: shot.url, alt: "Attached screenshot" }) });
    }

    function assistantBody(message) {
      const body = h("div");
      if (message.content) body.append(G.md(clean(message.content)));
      if (message.status === "streaming" && !message.content) body.append(h("p.thinking-dots", "Working it out…"));
      if (message.error) {
        body.append(h("div.turn-error", { role: "alert" }, G.icon("triangle-alert"), h("span", message.error),
          G.button("Retry", { kind: "sm", onclick: () => regenerate(message.id) }),
          /provider|key/i.test(message.error) && G.button("Settings", { kind: "sm", onclick: () => G.go("settings/providers") })));
      }
      if (message.status !== "streaming" && message.content) {
        const feedback = (value, label, icon) => {
          const button = G.button(label, { kind: "ghost sm", icon, onclick: async () => {
            const next = button.getAttribute("aria-pressed") === "true" ? "" : value;
            await G.try("chat.feedback", { message_id: message.id, value: next });
            body.querySelectorAll("[data-feedback]").forEach((b) => b.setAttribute("aria-pressed", "false"));
            button.setAttribute("aria-pressed", String(next !== ""));
          } });
          button.dataset.feedback = value;
          button.setAttribute("aria-pressed", String(message.feedback === value));
          return button;
        };
        const mark = G.button("", { kind: "ghost sm icon-only", icon: "bookmark", title: "Bookmark", onclick: async () => {
          message.bookmarked = !message.bookmarked;
          await G.try("chat.bookmark", { message_id: message.id, on: message.bookmarked });
          mark.setAttribute("aria-pressed", String(message.bookmarked));
        } });
        mark.setAttribute("aria-pressed", String(message.bookmarked));
        body.append(h("div.turn-actions",
          feedback("got_it", "Got it", "check"), feedback("confused", "Still confused", "circle-help"), mark,
          G.button("", { kind: "ghost sm icon-only", icon: "copy", title: "Copy answer", onclick: () => {
            navigator.clipboard.writeText(clean(message.content)); G.toast("Copied"); } }),
          G.hasModule("notes") && G.button("", { kind: "ghost sm icon-only", icon: "notebook-pen", title: "Save to notes",
            onclick: async () => {
              const saved = await G.try("notes.create", { title: title.textContent, body: clean(message.content),
                subject: (message.tags && message.tags.subject) || "" });
              if (saved) G.toast("Saved to notes");
            } }),
          G.select([["", "Answer again as…"], ...modes.map((m) => [m.id, m.label])], "", (v) => v && regenerate(message.id, v))));
        body.lastChild.lastChild.classList.add("auto");
      }
      return body;
    }

    function turn(message) {
      if (message.role === "user") {
        return h("div.turn.user",
          message.attachments.length > 0 && h("div.shots", message.attachments.map((a) =>
            isPdf(a) ? pdfChip(a) : h("img.shot", { src: a.url, alt: "Attached screenshot", onclick: () => zoom(a) }))),
          message.content);
      }
      return h("div.turn.assistant",
        h("div.who", h("img", { src: "mascot/idle.svg", alt: "", width: 20, height: 20 }), h("span", "Newton"),
          message.model && h("span.chip", message.model),
          message.checked && h("span.chip.ok", "Checked with code")),
        assistantBody(message));
    }

    function put(message) {
      const node = turn(message), old = nodes.get(message.id);
      if (old) old.replaceWith(node); else thread.append(node);
      nodes.set(message.id, node);
      if (message.status === "streaming") live.set(message.id, { message, timer: 0 });
      else live.delete(message.id);
    }

    function welcome() {
      thread.replaceChildren(G.empty("What are you stuck on?",
        "Select a question anywhere on your screen, paste a screenshot, or just type it.",
        h("div.row.wrap", G.button("Ask about my screen", { kind: "primary", icon: "scan", onclick: () => G.try("app.capture") }),
          G.button("Add your API key", { icon: "key-round", onclick: () => G.go("settings/providers") }))));
    }

    async function load() {
      nodes.clear(); live.clear(); thread.replaceChildren(); headActions.replaceChildren(); picker = null;
      if (!id) { title.textContent = "New doubt"; setBusy(false); welcome(); return; }
      let data;
      try { data = await G.api("chat.get", { conversation_id: id }); }
      catch (err) { G.toast(err.message, { kind: "error" }); G.go("chat"); return; }
      const c = data.conversation;
      title.textContent = c.title;
      picker = G.select(subjectOptions("No subject"), c.subject, async (v) => {
        await G.try("chat.set_subject", { conversation_id: id, subject: v }); loadList(); });
      picker.classList.add("auto");
      picker.setAttribute("aria-label", "Subject of this conversation");
      headActions.append(picker,
        G.button("", { kind: "ghost icon-only", icon: "pin", title: c.pinned ? "Unpin" : "Pin", onclick: async () => {
          await G.try("chat.pin", { conversation_id: id, pinned: !c.pinned }); c.pinned = !c.pinned; loadList(); } }),
        G.button("", { kind: "ghost icon-only", icon: "pencil-line", title: "Rename", onclick: async () => {
          const name = await G.ask("Rename conversation", title.textContent);
          if (name) { await G.try("chat.rename", { conversation_id: id, title: name }); title.textContent = name; loadList(); } } }),
        G.button("", { kind: "ghost icon-only", icon: "trash-2", title: "Delete", onclick: async () => {
          if (await G.confirm("Delete conversation?", "Its screenshots and PDFs are deleted too.", { label: "Delete", danger: true })) {
            await G.try("chat.delete", { conversation_id: id }); G.go("chat"); } } }));
      data.messages.forEach(put);
      setBusy(data.busy);
      toBottom();
    }

    function drawTray() {
      tray.replaceChildren(...pending.map((a) => h("figure",
        isPdf(a) ? pdfChip(a) : h("img", { src: a.url, alt: "Screenshot to send" }),
        G.button("", { kind: "sm icon-only", icon: "x", title: "Remove", onclick: async () => {
          await G.try("chat.discard_attachment", { attachment_id: a.id });
          pending = pending.filter((p) => p.id !== a.id); drawTray(); } }))));
    }

    function addFiles(files) {
      for (const item of files) {
        const pdf = item.type === "application/pdf" || /\.pdf$/i.test(item.name);
        if (!pdf && !item.type.startsWith("image/")) {
          G.toast("Only images and PDFs can be attached.", { kind: "error" }); continue;
        }
        if (pdf && item.size > MAX_PDF) { G.toast("That PDF is larger than 12 MB.", { kind: "error" }); continue; }
        const reader = new FileReader();
        reader.onload = () => G.try("chat.attach", { data_b64: String(reader.result).split(",")[1],
          name: item.name || (pdf ? "document.pdf" : "pasted.png") });
        reader.readAsDataURL(item);
      }
    }

    async function send() {
      const text = input.value.trim();
      if (sending || (!text && !pending.length)) return;
      sending = true;
      try {
        const files = { conversation_id: id, attachment_ids: pending.map((a) => a.id) };
        const ok = await consent(files);
        if (!ok || disposed) return;
        const sent = await G.api("chat.send", { text, ...files, mode, ...ok });
        draft = ""; input.value = ""; pending = []; drawTray(); grow();
        if (!id) G.go("chat/" + sent.conversation_id);
      } catch (err) { G.toast(err.message, { kind: "error", action: /provider|key/i.test(err.message)
          ? { label: "Set up", run: () => G.go("settings/providers") } : undefined }); }
      finally { sending = false; }
    }

    const stop = () => G.try("chat.stop", { conversation_id: id });
    async function regenerate(messageId, as) {
      try {
        const ok = await consent({ message_id: messageId });
        if (ok && !disposed && await G.api("chat.regenerate", { message_id: messageId, mode: as, ...ok })) load();
      } catch (err) { G.toast(err.message, { kind: "error" }); }
    }

    async function destination() {
      const d = await G.api("chat.destination");
      if (disposed) return;
      where.textContent = d.error ? d.error : d.local ? `Stays on this computer · ${d.model}`
        : `Sends your message and files to ${d.host} · ${d.model}`
          + (d.host.includes("googleapis") ? " · free keys: Google may review content" : "");
    }

    offs.push(
      G.on("chat.started", (e) => {
        loadList();
        if (e.conversation_id !== id) return;
        thread.querySelector(".empty") && thread.replaceChildren();
        put(e.user_message); put(e.assistant_message); setBusy(true); toBottom();
      }),
      G.on("chat.delta", (e) => {
        const item = live.get(e.message_id);
        if (!item) return;
        item.message.content += e.text;
        if (item.timer) return;
        item.timer = setTimeout(() => {
          item.timer = 0;
          if (!live.has(e.message_id)) return;
          const follow = atBottom();
          const node = nodes.get(e.message_id);
          node.lastChild.replaceWith(assistantBody(item.message));
          if (follow) toBottom();
        }, 120);
      }),
      G.on("chat.done", (e) => {
        if (e.conversation_id === id) {
          const follow = atBottom(); put(e.message); setBusy(false); if (follow) toBottom();
          if (picker && !picker.value && e.message.tags) picker.value = e.message.tags.subject || "";
        }
        loadList();
      }),
      G.on("chat.attachment_added", (a) => {
        if (saved) { G.go("chat"); return; }
        if (!pending.some((p) => p.id === a.id)) pending.push(a); drawTray(); input.focus(); }),
      G.on("providers.changed", destination));

    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey && G.settings["chat.enter_sends"] !== false) { e.preventDefault(); if (!busy) send(); }
    });
    root.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && busy) stop();
      if (e.altKey && e.key.toLowerCase() === "m") {
        const at = modes.findIndex((m) => m.id === mode);
        mode = modes[(at + 1) % modes.length].id; modeSelect.value = mode; e.preventDefault();
      }
    });
    input.addEventListener("paste", (e) => {
      const files = [...e.clipboardData.files];
      if (files.length) { e.preventDefault(); addFiles(files); }
    });
    /* Accept a drop anywhere in the conversation, not only on the composer. */
    if (!saved) {
      main.addEventListener("dragover", (e) => {
        if (!e.dataTransfer.types.includes("Files")) return;
        e.preventDefault(); composer.classList.add("dragging"); });
      main.addEventListener("dragleave", (e) => { if (!main.contains(e.relatedTarget)) composer.classList.remove("dragging"); });
      main.addEventListener("drop", (e) => {
        composer.classList.remove("dragging");
        if (!e.dataTransfer.files.length) return;
        e.preventDefault(); addFiles(e.dataTransfer.files); });
    }

    if (saved) await loadSaved();
    else {
      pending = await G.api("chat.pending_attachments");
      drawTray();
      await load();
      destination();
      input.focus();
    }
    loadList();
    return () => { disposed = true; offs.forEach((off) => off()); };
  }

  G.view({ id: "chat", title: "Doubts", icon: "message-circle", order: 20, module: "chat", mount });
  G.command({ id: "ask-screen", title: "Ask about a screen region", icon: "scan", run: () => G.try("app.capture") });
  G.command({ id: "new-doubt", title: "New doubt", icon: "plus", run: () => G.go("chat") });
})();
