/* Weather dashboard card. Nothing is fetched until the student saves a city. */
(function () {
  "use strict";
  const G = window.Newton;
  const h = G.h;

  G.widget({
    id: "weather",
    title: "Weather",
    module: "weather",
    order: 60,
    column: "side",
    render(el) {
      let alive = true, run = 0;

      function form(current) {
        const input = h("input.input", { value: current, maxlength: 80, placeholder: "Your city",
          "aria-label": "City for weather" });
        const save = async (city) => {
          if ((await G.try("weather.set_city", { city })) !== undefined) load();
        };
        el.replaceChildren(h("form.weather-form", { onsubmit: (e) => { e.preventDefault(); save(input.value); } },
          input, h("button.btn", { type: "submit" }, "Show")),
          h("p.muted.small", "The city name is sent to open-meteo.com. Your location is never detected."),
          current ? G.button("Remove city", { kind: "ghost sm", onclick: () => save("") }) : "");
      }

      async function load(refresh = false) {
        const mine = ++run;
        el.replaceChildren(h("p.muted.small", "Loading weather…"));
        let w;
        try {
          w = await G.api("weather.current", { refresh });
        } catch (err) {
          if (!alive || mine !== run) return;
          form(G.settings["weather.city"] || "");
          el.prepend(h("p.small.weather-error", { role: "alert" }, err.message));
          return;
        }
        if (!alive || mine !== run) return;
        if (!w.city) { form(""); return; }
        const rain = w.rain_chance === null ? "" : ` · rain ${w.rain_chance}%`;
        el.replaceChildren(
          h("div.weather-now", h("strong.num", `${w.temperature}°C`),
            h("div", h("div", w.condition), h("div.muted.small", w.place))),
          h("p.muted.small", `Feels ${w.feels_like}° · high ${w.high}° · low ${w.low}° · humidity ${w.humidity}%${rain}`),
          h("div.row.wrap",
            G.button("Change city", { kind: "ghost sm", onclick: () => form(w.city) }),
            G.button("", { icon: "refresh-cw", kind: "ghost sm icon-only", title: "Refresh weather",
              onclick: () => load(true) })),
          h("p.muted.small", "Data from open-meteo.com, updated ", G.fmt.ago(w.fetched_at), "."));
      }

      load();
      return () => { alive = false; };
    },
  });
})();
