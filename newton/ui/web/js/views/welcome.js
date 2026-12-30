/* First run: age, mascot, AI key, shortcuts. Every step can be redone in Settings. */
(function () {
  "use strict";
  const G = window.Newton, h = G.h;
  const STEPS = 4;
  const KEYS = [["Meta+Alt+A", "Open the quick panel"], ["Meta+Alt+G", "Ask about part of the screen"],
    ["Meta+Alt+F", "Search part of the screen with Google Lens"]];

  const set = async (key, value) => { if (await G.try("app.set_setting", { key, value })) G.settings[key] = value; };

  function mount(root) {
    let off = null;
    const stop = () => { if (off) off(); off = null; };
    const finish = async (route) => { stop(); await set("onboarding.done", true); G.go(route); };

    const show = async (step) => {
      stop();
      const body = h("div.stack");
      const skip = step > 1 && G.button("Skip setup", { kind: "ghost sm", onclick: () => finish("home") });
      root.replaceChildren(h("div.page.welcome",
        h("div.row", h("p.muted.small.grow", `Step ${step} of ${STEPS}`), skip), body));
      await [age, mascot, provider, shortcuts][step - 1](body, () => show(step + 1));
    };

    function age(body, next) {
      const choose = async (value) => { await set("onboarding.age", value); next(); };
      body.append(
        h("h1", "Welcome to Newton"),
        h("p", "A study companion that sits in the corner of your screen. Four short steps, then ask your first question."),
        h("h3", "How old are you?"),
        h("div.row.wrap",
          G.button("18 or older", { kind: "primary", onclick: () => choose("adult") }),
          G.button("Under 18", { onclick: () => choose("under18") })),
        h("p.muted.small", "Some AI providers do not allow under-18s. Your answer stays on this computer."));
    }

    async function mascot(body, next) {
      const picker = h("div.stack");
      body.append(h("h1", "Choose your study buddy"), picker, h("div.row", G.button("Next", { kind: "primary", onclick: next })));
      await G.mascotPicker(picker);
    }

    async function provider(body, next) {
      const state = await G.api("providers.state");
      body.append(h("h1", "Connect an AI"),
        h("p", "Newton has no AI of its own. You connect an account you already have, and questions go straight from this computer to it."));
      if (G.settings["onboarding.age"] === "under18")
        body.append(h("p.settings-notice", "Ask a parent or guardian first: an online provider's account, key and bill should be theirs, and they should agree to you using it. Gemini and OpenRouter are left out because they require users to be 18 or older. Ollama runs on this computer and sends nothing out."));
      if (state.profiles.length)
        body.append(h("p", `Already connected: ${state.profiles.map((p) => p.name).join(", ")}.`),
          h("div.row", G.button("Next", { kind: "primary", onclick: next })));
      else
        body.append(G.connectCard(null, next), h("div.row", G.button("Skip for now", { kind: "ghost", onclick: next })));
    }

    function shortcuts(body) {
      const status = h("p.shortcut-check", { role: "status" }, "Press Meta+Alt+A now to check that shortcuts work.");
      off = G.on("app.shortcut", () => {
        status.textContent = "Shortcuts work.";
        status.classList.add("ok");
      });
      body.append(
        h("h1", "Shortcuts"),
        h("ul.list", KEYS.map(([keys, what]) => h("li", h("div.grow", what), h("kbd", keys)))),
        status,
        h("p.muted.small", "Nothing happens? Log out and in once, or check the KDE settings."),
        h("div.row", G.button("Open KDE shortcut settings", { kind: "sm", onclick: () => G.try("app.open_shortcut_settings") })),
        h("div.setting-row", h("div", "Start Newton when I log in"),
          G.toggle(G.settings["startup.autostart"], (v) => set("startup.autostart", v), "Start Newton when I log in")),
        h("div.row.wrap",
          G.button("Ask my first question", { kind: "primary", onclick: () => finish("chat") }),
          G.button("Look around first", { onclick: () => finish("home") })));
    }

    show(1);
    return stop;
  }

  G.view({ id: "welcome", title: "Welcome", nav: false, mount });
})();
