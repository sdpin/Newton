(function () {
  "use strict";
  const G = window.Newton, h = G.h;
  const SECTIONS = [["providers", "AI provider"], ["general", "General"], ["mascot", "Mascot"], ["features", "Features"], ["data", "Data & privacy"]];

  const save = async (key, value) => { if (await G.try("app.set_setting", { key, value })) G.settings[key] = value; };
  const row = (label, hint, control) => h("div.setting-row", h("div", h("div", label), hint && h("div.field-hint", hint)), control);
  const toggle = (key, label, hint) => row(label, hint, G.toggle(G.settings[key], (v) => save(key, v), label));
  const text = (key, label, type = "text") => {
    const el = h("input.input.auto", { type, value: G.settings[key], "aria-label": label,
      onchange: () => save(key, type === "number" ? Number(el.value) : el.value) });
    return row(label, null, el);
  };

  async function providers(body) {
    const state = await G.api("providers.state");
    const redraw = () => { body.replaceChildren(); providers(body); };
    const key = h("input.input", { type: "password", placeholder: "Paste your Gemini API key", "aria-label": "Gemini API key", autocomplete: "off" });
    const connect = G.button("Connect Gemini", { kind: "primary", onclick: async () => {
      connect.disabled = true;
      const saved = await G.try("providers.quick_gemini", { api_key: key.value });
      connect.disabled = false;
      if (saved) { G.toast(saved.key_storage === "session" ? "Connected. No keyring: the key lasts until you quit." : `Connected: ${saved.model}`); redraw(); }
    } });
    body.append(h("div.card.stack", h("h3", "Gemini in one step"),
      h("p.muted", "Create a key at ", h("a", { href: "https://aistudio.google.com/apikey" }, "aistudio.google.com/apikey"), ", paste it here. It is stored in KWallet."),
      h("p.chip.warn", "Google requires API users to be 18+. Free-tier content may be reviewed by people."),
      h("div.row", key, connect)));

    const list = h("ul.list");
    for (const p of state.profiles) {
      const status = h("span.small.muted");
      list.append(h("li",
        h("div.grow", h("div", p.name, " ", state.roles.default === p.id && h("span.chip.accent", "Default")),
          h("div.small.muted", `${p.model}${p.has_key ? "" : " · no key saved"}`), status),
        G.button("Test", { kind: "sm", onclick: async () => {
          status.textContent = "Testing with an image…";
          try {
            const r = await G.api("providers.test", { profile_id: p.id });
            status.textContent = r.vision ? `Works and reads images (${r.seconds}s)` : `Replied, but did not read the image: ${r.reply}`;
          } catch (err) { status.textContent = err.message; }
        } }),
        state.roles.default !== p.id && G.button("Make default", { kind: "sm", onclick: async () => {
          await G.try("providers.set_role", { role: "default", profile_id: p.id }); redraw(); } }),
        G.button("Edit", { kind: "sm", onclick: () => edit(state, p, redraw) }),
        G.button("", { kind: "sm ghost icon-only", icon: "trash-2", title: "Delete", onclick: async () => {
          if (await G.confirm("Remove provider?", "Its saved key is deleted.", { label: "Remove", danger: true })) {
            await G.try("providers.delete", { profile_id: p.id }); redraw(); } } })));
    }
    body.append(h("div.section", h("h3", "Providers"), list,
      h("div.row", G.button("Add another provider", { icon: "plus", onclick: () => edit(state, null, redraw) }))));

    const usage = await G.api("providers.usage");
    if (usage.length) {
      body.append(h("div.section", h("h3", "This month"), h("table.data",
        h("tr", ["Model", "Answers", "Input tokens", "Output tokens"].map((t) => h("th", t))),
        usage.map((u) => h("tr", h("td", u.model), h("td", u.answers), h("td", u.input_tokens), h("td", u.output_tokens))))));
    }
    body.append(toggle("chat.enter_sends", "Enter sends the message"));
  }

  async function edit(state, profile, done) {
    const p = profile || { kind: "gemini" };
    const info = () => state.kinds.find((k) => k.kind === kind.value);
    const kind = G.select(state.kinds.map((k) => [k.kind, k.label]), p.kind, () => {
      url.placeholder = info().default_base_url; model.value = info().default_model; });
    const name = h("input.input", { value: p.name || "", placeholder: "Optional" });
    const model = h("input.input", { value: p.model || "gemini-helium", placeholder: "Model ID" });
    const url = h("input.input", { value: p.base_url || "" });
    url.placeholder = state.kinds.find((k) => k.kind === p.kind).default_base_url;
    const key = h("input.input", { type: "password", autocomplete: "off", placeholder: p.id ? "Leave empty to keep" : "API key" });
    const vision = G.toggle(p.vision !== false, () => {}, "Model can read images");
    const ok = await G.modal({ title: profile ? "Edit provider" : "Add provider",
      body: h("div.stack", G.field("Type", kind), G.field("Name", name), G.field("Model", model),
        G.field("Endpoint", url, "Leave empty for the official one"), G.field("API key", key),
        h("label.row", vision, h("span", "Model can read images"))),
      actions: (close) => [G.button("Cancel", { onclick: () => close() }), G.button("Save", { kind: "primary", onclick: () => close(true) })] });
    if (!ok) return;
    if (await G.try("providers.save", { profile: { id: p.id, kind: kind.value, name: name.value, model: model.value,
      base_url: url.value, api_key: key.value, vision: vision.checked } })) done();
  }

  function general(body) {
    body.append(
      row("Theme", null, G.select([["dark", "Dark"], ["light", "Light"], ["system", "System"]], G.settings.theme, (v) => save("theme", v))),
      text("student.exam", "Target exam"), text("student.exam_date", "Exam date", "date"),
      text("study.daily_goal_minutes", "Daily study goal (minutes)", "number"),
      toggle("startup.autostart", "Start when I log in"), toggle("startup.open_window", "Open the window on start"),
      text("focus.work_minutes", "Focus length", "number"), text("focus.short_break_minutes", "Short break", "number"),
      text("focus.long_break_minutes", "Long break", "number"), toggle("focus.notifications", "Timer notifications"));
    body.querySelectorAll(".input.auto").forEach((el) => { el.style.width = "14rem"; });
  }

  function mascot(body) {
    const items = [["capture", "Ask about screen"], ["lens", "Google Lens"], ["chat", "Question box"], ["timer", "Timer"], ["tasks", "Tasks"], ["dashboard", "Open app"]];
    body.append(
      toggle("mascot.visible", "Show the mascot"),
      row("Size", null, G.select([[72, "Small"], [96, "Medium"], [128, "Large"]], G.settings["mascot.size"], (v) => save("mascot.size", Number(v)))),
      row("Colour", null, G.select([["default", "Teal"], ["ocean", "Ocean"], ["plum", "Plum"], ["coral", "Coral"], ["graphite", "Graphite"]], G.settings["mascot.style"], (v) => save("mascot.style", v))),
      h("h3", "Quick panel"),
      items.map(([id, label]) => row(label, null, G.toggle(G.settings["quick_panel.items"].includes(id), (on) =>
        save("quick_panel.items", items.map((i) => i[0]).filter((x) => (x === id ? on : G.settings["quick_panel.items"].includes(x)))), label))));
  }

  async function features(body) {
    for (const m of await G.api("app.modules")) {
      if (!m.optional) continue;
      body.append(row(m.title, m.description, G.toggle(m.enabled, async (on) => {
        if (await G.try("app.set_module", { module_id: m.id, enabled: on }))
          G.toast("Restart to apply", { action: { label: "Restart", run: () => G.try("app.restart") } });
      }, m.title)));
    }
  }

  function data(body) {
    body.append(
      h("p", "Everything is stored on this computer in ", h("code", G.info.data_dir), ". Messages and images leave it only when you send them to your AI provider or search with Google Lens."),
      row("Back up", "Database and screenshots, no API keys", G.button("Create backup", { onclick: async () => {
        const r = await G.try("app.backup"); if (r) G.toast(`Saved ${r.path}`, { timeout: 8000 }); } })),
      row("Data folder", null, G.button("Open", { onclick: () => G.try("app.open_data_folder") })),
      row("Delete everything", "Conversations, notes, tasks and saved keys", G.button("Delete…", { kind: "danger", onclick: async () => {
        const word = await G.ask("Type DELETE to erase all data", "", { label: "Erase" });
        if (word && await G.try("app.wipe", { confirm: word })) G.try("app.restart"); } })));
  }

  G.view({ id: "settings", title: "Settings", icon: "settings", order: 999, async mount(root, arg) {
    const current = SECTIONS.some((s) => s[0] === arg) ? arg : "providers";
    const body = h("div.stack");
    root.append(h("div.page", G.pageHeader("Settings"), h("div.settings",
      h("nav", SECTIONS.map(([id, label]) => G.button(label, { kind: "ghost", onclick: () => G.go("settings/" + id) }))), body)));
    root.querySelectorAll(".settings nav .btn")[SECTIONS.findIndex((s) => s[0] === current)].setAttribute("aria-pressed", "true");
    await ({ providers, general, mascot, features, data })[current](body);
  } });
})();
