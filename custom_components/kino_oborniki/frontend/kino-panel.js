// Panel „Kino" - lista seansów z sensora "Tydzień" integracji kino_oborniki.
// Nie wymaga żadnej konfiguracji. Treść pochodzi z zewnętrznej strony, więc
// budujemy DOM przez textContent (bez innerHTML).
const WEEKDAYS = ["niedziela", "poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota"];

function el(tag, props = {}, text) {
  const node = document.createElement(tag);
  Object.assign(node, props);
  if (text !== undefined) node.textContent = text;
  return node;
}

class KinoPanel extends HTMLElement {
  constructor() {
    super();
    this._stamp = null;
    this.attachShadow({ mode: "open" });
  }

  set hass(hass) {
    this._hass = hass;
    const sensor = Object.values(hass.states).find(
      (s) =>
        s.entity_id.startsWith("sensor.") &&
        s.attributes &&
        s.attributes.source === "kino_oborniki" &&
        s.attributes.days
    );
    const stamp = sensor ? sensor.last_updated : "none";
    if (stamp === this._stamp) return;
    this._stamp = stamp;
    this._render(sensor);
  }

  set narrow(_) {}
  set route(_) {}
  set panel(_) {}

  _render(sensor) {
    const root = this.shadowRoot;
    root.replaceChildren();

    const style = el("style");
    style.textContent = `
      :host { display: block; background: var(--primary-background-color); min-height: 100vh; }
      .bar { background: var(--app-header-background-color, var(--primary-color));
             color: var(--app-header-text-color, #fff); padding: 16px 24px; font-size: 20px; }
      .wrap { max-width: 800px; margin: 0 auto; padding: 16px; }
      h2 { color: var(--primary-text-color); margin: 24px 0 8px; text-transform: capitalize; }
      .film { background: var(--card-background-color); border-radius: 12px; padding: 12px 16px;
              margin-bottom: 8px; box-shadow: var(--ha-card-box-shadow, none); }
      .title { color: var(--primary-text-color); font-weight: 500; margin-bottom: 8px; }
      a.slot { display: inline-block; margin: 0 8px 6px 0; padding: 4px 10px; border-radius: 16px;
               background: var(--primary-color); color: #fff; text-decoration: none; font-size: 14px; }
      .empty { color: var(--secondary-text-color); padding: 24px 0; }`;
    root.append(style, el("div", { className: "bar" }, "🎬 Kino - repertuar"));

    const wrap = el("div", { className: "wrap" });
    root.append(wrap);

    const days = sensor ? sensor.attributes.days : null;
    const dates = days ? Object.keys(days).sort() : [];
    if (!dates.length) {
      wrap.append(
        el("div", { className: "empty" },
          sensor ? "Brak seansów w pobranym zakresie dni." : "Integracja Kino nie jest jeszcze skonfigurowana.")
      );
      return;
    }

    for (const date of dates) {
      const d = new Date(date + "T12:00:00");
      wrap.append(el("h2", {}, `${WEEKDAYS[d.getDay()]} ${String(d.getDate()).padStart(2, "0")}.${String(d.getMonth() + 1).padStart(2, "0")}`));

      const byTitle = new Map();
      for (const s of days[date]) {
        if (!byTitle.has(s.title)) byTitle.set(s.title, []);
        byTitle.get(s.title).push(s);
      }
      for (const [title, items] of byTitle) {
        const card = el("div", { className: "film" });
        card.append(el("div", { className: "title" }, title));
        for (const s of items) {
          const label = s.format ? `${s.start} ${s.format}` : s.start;
          const slot = el("a", { className: "slot", target: "_blank", rel: "noopener noreferrer" }, label);
          if (typeof s.url === "string" && s.url.startsWith("https://")) slot.href = s.url;
          card.append(slot);
        }
        wrap.append(card);
      }
    }
  }
}

customElements.define("kino-panel", KinoPanel);
