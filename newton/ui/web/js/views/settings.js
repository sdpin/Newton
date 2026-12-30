(function () {
  "use strict";
  const G = window.Newton, h = G.h;
  const SECTIONS = [["providers", "AI provider"], ["general", "General"], ["mascot", "Mascot"], ["features", "Features"], ["data", "Data & privacy"], ["about", "About"]];
  /* "custom" is the OpenAI-compatible provider pointed at your own endpoint. */
  const SERVICES = [
    { id: "gemini", label: "Google Gemini", url: "https://aistudio.google.com/apikey", where: "aistudio.google.com/apikey" },
    { id: "anthropic", label: "Anthropic (Claude)", url: "https://console.anthropic.com/settings/keys", where: "console.anthropic.com" },
    { id: "openai", label: "OpenAI", url: "https://platform.openai.com/api-keys", where: "platform.openai.com/api-keys" },
    { id: "openrouter", label: "OpenRouter", url: "https://openrouter.ai/keys", where: "openrouter.ai/keys" },
    { id: "custom", label: "Custom endpoint" },
    { id: "ollama", label: "Ollama (local)" },
  ];
  const ADULT_ONLY = ["gemini", "openrouter"]; // the same rule is enforced in newton/ai/manager.py
  const ROLES = [["default", "Chat", "Questions and follow-ups"], ["study", "Study explanations", "Teaching answers and practice"], ["research", "Research", "Research reports"]];

  const save = async (key, value) => { if (await G.try("app.set_setting", { key, value })) G.settings[key] = value; };
  const row = (label, hint, control) => h("div.setting-row", h("div", h("div", label), hint && h("div.field-hint", hint)), control);
  const toggle = (key, label, hint) => row(label, hint, G.toggle(G.settings[key], (v) => save(key, v), label));
  const text = (key, label, type = "text", hint) => {
    const el = h("input.input.auto.setting-input", { type, value: G.settings[key], "aria-label": label, min: type === "number" ? 0 : undefined,
      onchange: () => save(key, type === "number" ? Number(el.value) : el.value) });
    return row(label, hint, el);
  };

  /* Paste a key, list that account's models, test, save. */
  function connectCard(profile, done) {
    const serviceOf = (p) => (p.kind === "openai" && p.base_url ? "custom" : p.kind);
    const kind = () => (service.value === "custom" ? "openai" : service.value);
    const offered = SERVICES.filter((s) => !(G.settings["onboarding.age"] === "under18" && ADULT_ONLY.includes(s.id)));
    const service = G.select(offered.map((s) => [s.id, s.label]), profile ? serviceOf(profile) : offered[0].id, () => reset());
    service.setAttribute("aria-label", "Provider");
    const key = h("input.input", { type: "password", autocomplete: "off", oninput: () => stale() });
    const url = h("input.input", { value: (profile && profile.base_url) || "", oninput: () => stale() });
    const name = h("input.input", { value: (profile && profile.name) || "", placeholder: "Optional", maxlength: 80 });
    const model = h("select.input", { "aria-label": "Model", onchange: () => { vision = null; status.textContent = ""; } });
    const note = h("p.muted.small");
    const terms = h("p.settings-notice", "Google requires API users to be 18 or older. Content sent on the free tier may be reviewed by people and used to improve Google's products.");
    const status = h("p.small.muted", { role: "status" });
    const keyField = G.field("API key", key);
    const urlField = G.field("Endpoint", url);
    const modelField = G.field("Model", model);
    let vision = null, request = 0;

    const draft = () => ({ kind: kind(), api_key: key.value, base_url: urlField.classList.contains("hidden") ? "" : url.value,
      profile_id: profile ? profile.id : "" });
    const list = G.button("List models", { onclick: () => run(list, "Listing models…", async () => {
      const found = await G.api("providers.list_draft", draft());
      return () => {
        const keep = profile && found.models.some((m) => m.id === profile.model) ? profile.model : found.selected;
        model.replaceChildren(...found.models.map((m) => h("option", { value: m.id, selected: m.id === keep }, m.id)));
        show(true);
        status.textContent = `${found.models.length} models available to this account.`;
      };
    }) });
    const test = G.button("Test", { onclick: () => run(test, "Testing with an image…", async () => {
      const r = await G.api("providers.test_draft", { ...draft(), model: model.value });
      return () => {
        vision = r.vision;
        status.textContent = (r.vision ? `Works and reads images (${r.seconds}s).` : `Works, but did not read the test image (${r.seconds}s).`) +
          (r.model !== model.value ? ` Answered by ${r.model}.` : "");
      };
    }) });
    const connect = G.button("Save", { kind: "primary", onclick: () => run(connect, "Saving…", async () => {
      if (service.value === "custom" && !url.value.trim()) throw new Error("Enter the endpoint address.");
      const saved = await G.api("providers.save", { profile: { id: profile ? profile.id : "", ...draft(), model: model.value,
        name: name.value || SERVICES.find((s) => s.id === service.value).label,
        vision: vision === null && profile && profile.model === model.value ? profile.vision : vision } });
      return () => {
        G.toast(saved.key_storage === "session" ? "Saved. No keyring found: the key lasts until you quit." : `Saved: ${saved.model}`);
        done();
      };
    }) });

    /* Ignore an answer that arrives after the form has changed. */
    async function run(button, busy, work) {
      const mine = ++request;
      button.disabled = true;
      status.textContent = busy;
      try {
        const apply = await work();
        if (mine === request) apply();
      } catch (err) {
        if (mine === request) status.textContent = err.message;
      }
      button.disabled = false;
    }
    function show(listed) {
      modelField.classList.toggle("hidden", !listed);
      test.classList.toggle("hidden", !listed);
      connect.classList.toggle("hidden", !listed);
      list.classList.toggle("primary", !listed);
    }
    function stale() { request++; vision = null; status.textContent = ""; model.replaceChildren(); show(false); }
    function reset() {
      const id = service.value, info = SERVICES.find((s) => s.id === id);
      const saved = profile && serviceOf(profile) === id;
      key.value = "";
      key.placeholder = saved && profile.has_key ? "Leave empty to keep the saved key" : id === "custom" ? "API key (optional for a local server)" : `Paste your ${info.label} API key`;
      url.placeholder = id === "custom" ? "https://example.com/v1" : "http://localhost:11434";
      keyField.classList.toggle("hidden", id === "ollama");
      urlField.classList.toggle("hidden", id !== "custom" && id !== "ollama");
      terms.classList.toggle("hidden", id !== "gemini");
      note.replaceChildren(...(info.url ? ["Create a key at ", h("a", { href: info.url }, info.where), ". It is kept in your desktop keyring."]
        : [id === "ollama" ? "Runs models on this computer. No key needed." : "Any server with an OpenAI-compatible API, such as LM Studio, llama.cpp or vLLM."]));
      stale();
    }
    reset();
    return h("div.card.stack.connect-card",
      h("h3", profile ? `Edit ${profile.name}` : "Connect an AI provider"),
      h("p.muted.small", "Bring your own key: your account, your usage."),
      G.field("Provider", service), note, terms, urlField, keyField, modelField, G.field("Name", name),
      h("div.row.wrap", list, test, connect, profile && G.button("Cancel", { kind: "ghost", onclick: () => done() })),
      status);
  }

  async function providers(body) {
    const state = await G.api("providers.state");
    const usage = await G.api("providers.usage");
    const redraw = () => { body.replaceChildren(); providers(body); };
    const card = h("div");
    const edit = (p) => { card.replaceChildren(connectCard(p, redraw)); card.scrollIntoView({ block: "nearest" }); };
    edit(null);
    body.replaceChildren(card);

    if (state.profiles.length) {
      const list = h("ul.list");
      for (const p of state.profiles) {
        const status = h("span.small.muted");
        list.append(h("li",
          h("div.grow", h("div", p.name), h("div.small.muted", `${p.model}${p.has_key || p.kind === "ollama" ? "" : " · no key saved"}`), status),
          G.button("Test", { kind: "sm", onclick: async () => {
            status.textContent = "Testing with an image…";
            try {
              const r = await G.api("providers.test", { profile_id: p.id });
              status.textContent = r.vision ? `Works and reads images (${r.seconds}s)` : `Works, but did not read the image (${r.seconds}s)`;
            } catch (err) { status.textContent = err.message; }
          } }),
          G.button("Edit", { kind: "sm", onclick: () => edit(p) }),
          G.button("", { kind: "sm ghost icon-only", icon: "trash-2", title: `Delete ${p.name}`, onclick: async () => {
            if (await G.confirm("Remove provider?", "Its saved key is deleted.", { label: "Remove", danger: true })) {
              await G.try("providers.delete", { profile_id: p.id }); redraw(); } } })));
      }
      body.append(h("div.section", h("h3", "Saved providers"), list));
      const options = state.profiles.map((p) => [p.id, `${p.name} (${p.model})`]);
      body.append(h("div.section", h("h3", "Who answers"), ROLES.map(([role, label, hint]) => {
        const select = G.select(role === "default" ? options : [["", "Same as chat"], ...options], state.roles[role],
          (id) => G.try("providers.set_role", { role, profile_id: id }));
        select.classList.add("auto", "setting-input", "role-select");
        select.setAttribute("aria-label", label);
        return row(label, hint, select);
      })));
    }

    if (usage.length) {
      body.append(h("div.section", h("h3", "This month"), h("table.data",
        h("tr", ["Model", "Answers", "Input tokens", "Output tokens"].map((t) => h("th", t))),
        usage.map((u) => h("tr", h("td", u.model), h("td", u.answers), h("td", u.input_tokens), h("td", u.output_tokens))))));
    }
    body.append(h("div.section", h("h3", "Sending"),
      text("ai.monthly_token_limit", "Monthly token limit", "number", "0 means no limit"),
      toggle("privacy.confirm_external", "Ask before sending files", "Confirm before images or PDFs go to an online provider"),
      toggle("chat.enter_sends", "Enter sends the message")));
  }

  function general(body) {
    body.append(
      row("Theme", null, G.select([["dark", "Dark"], ["light", "Light"], ["system", "System"]], G.settings.theme, (v) => save("theme", v))),
      row("Your age", "Some providers do not allow under-18s", G.select([["", "Not said"], ["adult", "18 or older"], ["under18", "Under 18"]],
        G.settings["onboarding.age"], (v) => save("onboarding.age", v))),
      text("student.exam", "Target exam"), text("student.exam_date", "Exam date", "date"),
      text("study.daily_goal_minutes", "Daily study goal (minutes)", "number"),
      toggle("reminders.enabled", "Reminders", "Desktop notifications for what is due"),
      toggle("startup.autostart", "Start when I log in"), toggle("startup.open_window", "Open the window on start"),
      text("focus.work_minutes", "Focus length", "number"), text("focus.short_break_minutes", "Short break", "number"),
      text("focus.long_break_minutes", "Long break", "number"), toggle("focus.notifications", "Timer notifications"));
  }

  async function looks(box) {
    const data = await G.api("app.mascot");
    const pick = async (changes) => {
      for (const [key, value] of changes) await save(key, value);
      await looks(box);
    };
    const chosen = data.current;
    const gallery = h("div.mascot-gallery", data.presets.map((p) => h("button.mascot-card", {
      type: "button", title: p.about, "aria-pressed": String(p.id === chosen.preset),
      onclick: () => pick([["mascot.preset", p.id], ["mascot.style", "default"]]),
    }, h("img", { src: G.svgUrl(p.svg), alt: "", width: 72, height: 72 }), h("span", p.name))));
    const swatches = h("div.swatches", data.colors.map((c) => h("button.swatch", {
      type: "button", "aria-label": c.id === "default" ? "Colour as designed" : `Colour ${c.id}`,
      title: c.id === "default" ? "As designed" : null, "aria-pressed": String(c.id === chosen.color),
      style: { backgroundColor: c.hex }, onclick: () => pick([["mascot.style", c.id]]),
    })));
    const eyes = G.select(data.eyes.map((e) => [e.id, e.name]), chosen.eyes, (v) => pick([["mascot.eyes", v]]));
    eyes.setAttribute("aria-label", "Eyes");
    box.replaceChildren(
      h("div.mascot-preview", h("img", { src: G.svgUrl(chosen.svg), alt: "Your mascot", width: 112, height: 112 }),
        h("div.stack", h("h3", "Look"), h("p.muted.small", "Pick a character, then make it yours."))),
      gallery, row("Colour", null, swatches), row("Eyes", null, eyes));
  }

  function mascot(body) {
    const look = h("div.stack");
    looks(look);
    const items = [["capture", "Ask about screen"], ["lens", "Google Lens"], ["chat", "Question box"], ["timer", "Timer"], ["tasks", "Tasks"], ["dashboard", "Open app"]];
    body.append(
      look,
      toggle("mascot.visible", "Show the mascot"),
      toggle("mascot.hide_in_fullscreen", "Hide in full screen", "Stay out of the way of videos and games"),
      row("Size", null, G.select([[72, "Small"], [96, "Medium"], [128, "Large"]], G.settings["mascot.size"], (v) => save("mascot.size", Number(v)))),
      h("h3", "Quick panel"),
      ...items.map(([id, label]) => row(label, null, G.toggle(G.settings["quick_panel.items"].includes(id), (on) =>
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

  async function data(body) {
    const backups = await G.api("app.backups");
    const path = h("input.input", { value: backups.length ? backups[0].path : "", placeholder: "/path/to/newton-backup.zip", "aria-label": "Backup file" });
    const pick = backups.length > 1 && G.select(backups.map((b) => [b.path, b.name]), backups[0].path, (v) => { path.value = v; });
    if (pick) pick.setAttribute("aria-label", "Recent backups");
    const restore = G.button("Restore…", { onclick: async () => {
      if (!path.value.trim()) return G.toast("Choose a backup file first.", { kind: "error" });
      if (!(await G.confirm("Restore this backup?", "It replaces everything here now. Your current data is backed up first. Newton then restarts.", { label: "Restore", danger: true }))) return;
      restore.disabled = true;
      const r = await G.try("app.restore", { path: path.value, confirm: true });
      restore.disabled = false;
      if (!r) return;
      G.toast(`Restored. Previous data saved to ${r.previous}`, { timeout: 8000 });
      setTimeout(() => G.try("app.restart"), 2500);
    } });
    body.append(
      h("p", "Everything is stored on this computer in ", h("code.wrap-anywhere", G.info.data_dir), ". Messages and images leave it only when you send them to your AI provider or search with Google Lens."),
      row("Back up", "Database and screenshots, no API keys", G.button("Create backup", { onclick: async () => {
        const r = await G.try("app.backup");
        if (r) { G.toast(`Saved ${r.path}`, { timeout: 8000 }); body.replaceChildren(); data(body); } } })),
      toggle("backup.automatic", "Back up automatically", "Once a day, kept on this computer. The newest 7 are kept"),
      h("div.stack.restore", h("div", h("div", "Restore from a backup"), h("div.field-hint", "A zip made by Newton")),
        pick, h("div.row", path, restore)),
      row("Data folder", null, G.button("Open", { onclick: () => G.try("app.open_data_folder") })),
      row("Delete everything", "Conversations, notes, tasks and saved keys", G.button("Delete…", { kind: "danger", onclick: async () => {
        const word = await G.ask("Type DELETE to erase all data", "", { label: "Erase" });
        if (word && await G.try("app.wipe", { confirm: word })) G.try("app.restart"); } })));
  }

  async function about(body) {
    const info = await G.api("app.about");
    body.append(
      h("div.card.stack", h("h3", `Newton ${info.version}`),
        h("p.muted", "A study companion that runs on your computer, with your own AI key."),
        info.licenses_dir && h("p.small.muted", "Full licence texts: ", h("code.wrap-anywhere", info.licenses_dir))),
      info.notices ? G.md(info.notices, h("div.prose.notices")) : h("p.muted", "THIRD_PARTY_NOTICES.md was not found."));
  }

  G.connectCard = connectCard;
  G.mascotPicker = looks;

  G.view({ id: "settings", title: "Settings", icon: "settings", order: 999, async mount(root, arg) {
    const current = SECTIONS.some((s) => s[0] === arg) ? arg : "providers";
    const body = h("div.stack");
    root.append(h("div.page", G.pageHeader("Settings"), h("div.settings",
      h("nav", SECTIONS.map(([id, label]) => G.button(label, { kind: "ghost", onclick: () => G.go("settings/" + id) }))), body)));
    root.querySelectorAll(".settings nav .btn")[SECTIONS.findIndex((s) => s[0] === current)].setAttribute("aria-pressed", "true");
    await ({ providers, general, mascot, features, data, about })[current](body);
  } });
})();
