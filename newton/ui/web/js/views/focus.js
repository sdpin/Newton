(function () {
  "use strict";
  const G = window.Newton;
  const h = G.h;
  const PHASES = [["work", "Focus"], ["short", "Short break"], ["long", "Long break"]];
  const RADIUS = 92;
  const LENGTH = 2 * Math.PI * RADIUS;

  const svg = (tag, attrs) => {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    return el;
  };

  /* A ring that follows focus.state; returns {el, set(state), stop()}. */
  function ring(size, onState) {
    const circle = (cls) => svg("circle", { class: cls, cx: 100, cy: 100, r: RADIUS });
    const arc = circle("ring-arc");
    arc.setAttribute("stroke-dasharray", LENGTH);
    const art = svg("svg", { viewBox: "0 0 200 200", "aria-hidden": "true" });
    art.append(circle("ring-track"), arc);
    const time = h("span.ring-time.num", { role: "timer" }, "--:--");
    const caption = h("span.ring-caption");
    const el = h("div.ring", { class: size }, art, h("div.ring-text", time, caption));
    let state = null, end = 0, asking = false, alive = true;

    function draw() {
      if (!state) return;
      const left = state.running && !state.paused
        ? Math.max(0, (end - Date.now()) / 1000) : state.remaining_seconds;
      time.textContent = G.fmt.clock(Math.ceil(left));
      arc.setAttribute("stroke-dashoffset", LENGTH * (1 - (state.total_seconds ? left / state.total_seconds : 0)));
      if (left <= 0 && state.running && !asking) { asking = true; refresh(); }
    }
    function set(next) {
      if (!alive || !next) return;
      state = next;
      end = Date.now() + next.remaining_seconds * 1000;
      el.dataset.phase = next.phase;
      const name = PHASES.find((p) => p[0] === next.phase)[1];
      caption.textContent = next.paused ? name + " paused" : next.label || name;
      draw();
      if (onState) onState(next);
    }
    async function refresh() {
      set(await G.try("focus.state"));
      asking = false;
    }
    const off = G.on("focus.changed", set);
    const timer = setInterval(draw, 250);
    refresh();
    return { el, set, stop: () => { alive = false; off(); clearInterval(timer); } };
  }

  function controls(state, extra = {}) {
    const act = (method, params) => () => G.try(method, params);
    if (!state.running) {
      return [G.button("Start", { icon: "play", kind: "primary",
        onclick: () => G.try("focus.start", extra.params ? extra.params() : {}) }),
        state.phase !== "work" && G.button("Skip break", { icon: "skip-forward", onclick: act("focus.skip") })];
    }
    return [state.paused
      ? G.button("Resume", { icon: "play", kind: "primary", onclick: act("focus.resume") })
      : G.button("Pause", { icon: "pause", kind: "primary", onclick: act("focus.pause") }),
      G.button("Stop", { icon: "circle-stop", onclick: act("focus.stop") })];
  }

  /* Full-window timer. Returns a function that leaves it. */
  function focusMode(onLeave) {
    const before = document.activeElement;
    const buttons = h("div.row.focus-controls");
    const label = h("div.focus-full-label.truncate");
    let seen = "";
    const dial = ring("big", (state) => {
      label.textContent = state.label || "";
      const key = [state.running, state.paused, state.phase].join();
      if (key === seen) return;
      seen = key;
      buttons.replaceChildren(...controls(state).filter(Boolean),
        G.button("Exit", { kind: "ghost", keys: "Esc", onclick: leave }));
    });
    const overlay = h("div.focus-full", { role: "dialog", "aria-label": "Focus mode", tabindex: -1 },
      label, dial.el, buttons);
    const shell = document.getElementById("shell");
    const onKey = (e) => {
      if (e.key === "Escape" && !document.querySelector(".overlay")) { e.preventDefault(); leave(); }
    };
    function leave() {
      if (!overlay.isConnected) return;
      document.removeEventListener("keydown", onKey);
      document.body.classList.remove("focus-mode");
      shell.inert = false;
      dial.stop();
      overlay.remove();
      if (before && before.isConnected) before.focus();
      if (onLeave) onLeave();
    }
    document.addEventListener("keydown", onKey);
    document.body.classList.add("focus-mode");
    shell.inert = true;
    document.body.append(overlay);
    overlay.focus();
    return leave;
  }

  G.view({
    id: "focus", title: "Focus", icon: "timer", order: 40, module: "focus",
    mount(root) {
      const label = h("input.input", { placeholder: "What are you working on?", maxlength: 120, "aria-label": "Label" });
      const subject = G.select([["", "No subject"], ...Object.entries(G.subjects)], "");
      const custom = h("input.input.auto.focus-minutes", { type: "number", min: 1, max: 600, step: 1,
        placeholder: "Custom min", "aria-label": "Custom minutes" });
      let phase = "work", seen = "";
      const phaseButtons = PHASES.map(([id, name]) => G.button(name, { kind: "sm", onclick: () => {
        phase = id; custom.value = "";
        G.try("focus.start", params());
      } }));
      const params = () => ({ phase, minutes: custom.value ? Number(custom.value) : null,
        subject: subject.value, label: label.value });
      const buttons = h("div.row.focus-controls");
      const dial = ring("big", (state) => {
        const key = [state.running, state.paused, state.phase].join();
        if (key === seen) return;
        seen = key;
        phase = state.phase;
        if (state.running) { label.value = state.label; subject.value = state.subject; }
        phaseButtons.forEach((b, i) => b.setAttribute("aria-pressed", String(PHASES[i][0] === state.phase)));
        buttons.replaceChildren(...controls(state, { params }).filter(Boolean));
      });
      const stats = h("div.stack");
      const log = h("div");
      async function load() {
        const [summary, rows] = await Promise.all([G.try("focus.summary"), G.try("focus.sessions", { limit: 10 })]);
        if (!summary || !rows) return;
        const percent = Math.min(100, (summary.minutes / (summary.goal_minutes || 1)) * 100);
        stats.replaceChildren(
          h("div.row", h("strong.num", G.fmt.minutes(summary.minutes)),
            h("span.muted", `of ${G.fmt.minutes(summary.goal_minutes)} goal today, ${summary.sessions} sessions`)),
          h("div.bar", h("i", { style: { width: percent + "%" } })));
        log.replaceChildren(rows.length ? h("ul.list", rows.map((r) => h("li",
          G.subjectMark(r.subject),
          h("span.grow.truncate", r.label || "Focus session"),
          h("span.chip", G.fmt.minutes(r.minutes)),
          h("span.muted.small", G.fmt.ago(r.started_at)))))
          : h("p.muted", "Finished focus sessions are logged here."));
      }
      let leaveFull = null;
      const full = G.button("Focus mode", { icon: "target", onclick: () => { leaveFull = focusMode(); } });
      root.append(h("div.page", G.pageHeader("Focus", full),
        h("div.card.focus-card", h("div.row.wrap", phaseButtons), dial.el, buttons,
          h("div.row.wrap.focus-inputs", label, subject, custom)),
        h("div.card", stats),
        h("div.section", h("h3", "Recent sessions"), log)));
      const off = G.on("focus.finished", load);
      load();
      return () => { off(); dial.stop(); if (leaveFull) leaveFull(); };
    },
  });

  G.widget({
    id: "focus.timer", title: "Focus timer", module: "focus", order: 10, column: "side",
    render(el) {
      const buttons = h("div.row.focus-controls");
      let seen = "";
      const dial = ring("small", (state) => {
        const key = [state.running, state.paused, state.phase].join();
        if (key === seen) return;
        seen = key;
        buttons.replaceChildren(...controls(state).filter(Boolean));
      });
      el.append(h("div.focus-widget", dial.el, buttons));
      return dial.stop;
    },
  });
})();
