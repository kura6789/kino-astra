// Panel „Kino" - filmy z plakatem, opisem i godzinami seansów.
// Dane pochodzą z sensora „Tydzień" integracji kino_oborniki (atrybuty days i films).
// Treść pochodzi z zewnętrznej strony, więc DOM budujemy przez textContent (bez innerHTML).
const WEEKDAYS = ["niedziela", "poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota"];

function el(tag, props = {}, text) {
  const node = document.createElement(tag);
  Object.assign(node, props);
  if (text !== undefined) node.textContent = text;
  return node;
}

function dayLabel(iso) {
  const d = new Date(iso + "T12:00:00");
  const dd = String(d.getDate()).padStart(2, "0");
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  return `${WEEKDAYS[d.getDay()]} ${dd}.${mm}`;
}

const isHttps = (u) => typeof u === "string" && u.startsWith("https://");
const isPoster = (u) => isHttps(u) || (typeof u === "string" && u.startsWith("/api/kino_oborniki/poster/"));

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
      .wrap { max-width: 900px; margin: 0 auto; padding: 16px; }
      .film { display: flex; gap: 16px; background: var(--card-background-color);
              border-radius: 12px; padding: 16px; margin-bottom: 16px;
              box-shadow: var(--ha-card-box-shadow, none); }
      .poster { flex: 0 0 140px; width: 140px; align-self: flex-start; border-radius: 8px;
                background: var(--secondary-background-color); }
      .noposter { flex: 0 0 140px; height: 200px; border-radius: 8px; display: flex;
                  align-items: center; justify-content: center; font-size: 48px;
                  background: var(--secondary-background-color); }
      .body { flex: 1; min-width: 0; }
      .title { color: var(--primary-text-color); font-size: 20px; font-weight: 500; margin: 0 0 8px; }
      .meta { color: var(--secondary-text-color); font-size: 13px; margin: -4px 0 10px; }
      .desc { color: var(--secondary-text-color); font-size: 14px; line-height: 1.5;
              margin: 0 0 12px; white-space: pre-line; }
      .day { color: var(--primary-text-color); font-size: 14px; margin: 8px 0 4px; text-transform: capitalize; }
      a.slot { display: inline-block; margin: 0 8px 6px 0; padding: 4px 10px; border-radius: 16px;
               background: var(--primary-color); color: #fff; text-decoration: none; font-size: 14px; }
      .empty { color: var(--secondary-text-color); padding: 24px 0; }
      @media (max-width: 520px) {
        .film { flex-direction: column; }
        .poster, .noposter { width: 100%; max-width: 220px; flex-basis: auto; }
      }`;
    root.append(style, el("div", { className: "bar" }, "🎬 Kino - repertuar"));

    const wrap = el("div", { className: "wrap" });
    root.append(wrap);

    const days = sensor ? sensor.attributes.days : null;
    const films = (sensor && sensor.attributes.films) || {};
    const dates = days ? Object.keys(days).sort() : [];
    if (!dates.length) {
      wrap.append(
        el("div", { className: "empty" },
          sensor ? "Brak seansów w pobranym zakresie dni." : "Integracja Kino nie jest jeszcze skonfigurowana.")
      );
      return;
    }

    // jeden film = jedna karta; kolejność wg pierwszego seansu
    const groups = new Map();
    for (const date of dates) {
      for (const s of days[date]) {
        const key = s.event_id || s.title;
        if (!groups.has(key)) groups.set(key, { title: s.title, eventId: s.event_id, byDate: new Map() });
        const group = groups.get(key);
        if (!group.byDate.has(date)) group.byDate.set(date, []);
        group.byDate.get(date).push(s);
      }
    }

    for (const group of groups.values()) {
      const info = (group.eventId && films[group.eventId]) || {};
      const card = el("div", { className: "film" });

      if (isPoster(info.poster)) {
        card.append(el("img", {
          className: "poster", src: info.poster, alt: group.title,
          loading: "lazy",
        }));
      } else {
        card.append(el("div", { className: "noposter" }, "🎬"));
      }

      const body = el("div", { className: "body" });
      body.append(el("h2", { className: "title" }, group.title));
      const facts = [
        info.duration && `czas: ${info.duration}`,
        info.genre,
        info.production,
        info.language,
        info.director && `reż. ${info.director}`,
      ].filter(Boolean);
      if (facts.length) body.append(el("div", { className: "meta" }, facts.join(" · ")));
      if (info.description) body.append(el("p", { className: "desc" }, info.description));

      for (const [date, items] of group.byDate) {
        body.append(el("div", { className: "day" }, dayLabel(date)));
        const row = el("div");
        for (const s of items) {
          const label = s.format ? `${s.start} ${s.format}` : s.start;
          const slot = el("a", { className: "slot", target: "_blank", rel: "noopener noreferrer" }, label);
          if (isHttps(s.url)) slot.href = s.url;
          row.append(slot);
        }
        body.append(row);
      }
      card.append(body);
      wrap.append(card);
    }
  }
}

customElements.define("kino-panel", KinoPanel);
