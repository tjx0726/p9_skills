function readTournamentPage() {
  const host = location.hostname;
  const path = location.pathname;
  const body = document.body?.innerText || "";
  const visible = selector => [...document.querySelectorAll(selector)].filter(
    element => element.getClientRects().length && getComputedStyle(element).visibility !== "hidden"
  );
  const text = element => (element?.innerText || "").trim();
  const words = selector => visible(selector).map(text).filter(Boolean);
  const has = pattern => pattern.test(body);
  const result = { host, login: "unverified", view: "unknown", stores: [] };
  function verified(view, stores = []) {
    return { ...result, login: "authenticated", view, stores: [...new Set(stores.filter(Boolean))] };
  }

  if (host === "shp.cardgame-network.konami.net") {
    if (has(/Data Processing Agreement/i) && has(/Accept All/i)) {
      return { ...result, view: "agreement_required" };
    }
    if (path.startsWith("/mt/home/") && has(/Logged In/i) && has(/Tournaments\/Events/i)) {
      const lines = body.split(/\n/).map(line => line.trim()).filter(Boolean);
      const storeIndex = lines.findIndex(line => /^Store$/i.test(line));
      const store = storeIndex >= 0 ? lines[storeIndex + 1] : "";
      const table = visible("table").find(t => /Tournament No\./.test(text(t.tHead)));
      if (table && has(/Tournament\/Event Search/i)) {
        const rows = [...table.querySelectorAll("tbody tr")].filter(
          row => row.getClientRects().length && row.cells.length >= 4 && text(row.cells[3])
        );
        if (!rows.length && !/no (?:matching |search )?(?:results|tournaments|records|data)\b/i.test(text(table))) {
          return verified("event_list_loading", [store]);
        }
        return { ...verified("event_list", [store]), visibleEventRows: rows.length,
          sampleEventIds: rows.slice(0, 3).flatMap(row => text(row.cells[3]).match(/\bE\d{2}-\d+\b/) || []) };
      }
      if (has(/Tournament Status/i)) return verified("organizer_dashboard", [store]);
    }
  }

  if (host === "eventlink.wizards.com" && has(/Log out/i)) {
    const links = visible("a[href]").filter(a => /^\/stores\/\d+\/events$/.test(a.pathname));
    if (has(/Select a Store/i) && links.length) return verified("store_selector", links.map(text));
    if (/^\/stores\/\d+\/events$/.test(path) && has(/Calendar/i) && has(/Agenda/i)) {
      const ids = visible("a[href]").map(a => new URL(a.href).searchParams.get("show")).filter(Boolean);
      const calendar = verified("event_calendar");
      if (ids.length) calendar.visibleEventRows = new Set(ids).size;
      return calendar;
    }
  }

  if (host === "gem.fabtcg.com" && /^\/store\/[\w-]+\/$/.test(path) &&
      words("h1").includes("Store dashboard") && words("a").includes("Manage Events")) {
    const stores = words("h2").filter(t => /^P9 Card Game\b/i.test(t));
    const ids = visible("h4 a[href]").flatMap(a => a.pathname.match(/^\/gem\/(\d+)\/run\/$/)?.slice(1) || []);
    const dashboard = verified("organizer_dashboard", stores);
    if (ids.length) dashboard.visibleEventRows = new Set(ids).size;
    return dashboard;
  }
  if (host === "stores.fanfinity.agency" && ["/dashboard","/events"].includes(path) &&
      visible('a[href="/events"]').length && has(/Upcoming Events/i)) {
    const lines = body.split("\n").map(line => line.trim());
    const stores = lines.filter(t => /^P9 Card Game(?: [\w -]+)?$/i.test(t));
    if (stores.length) {
      const events = verified(path === "/events" ? "event_list" : "organizer_dashboard", stores);
      if (has(/There are no upcoming events(?: with your current filters)?\./i)) events.visibleEventRows = 0;
      return events;
    }
  }
  if (host === "distributor.bandai-tcg-plus.com" && has(/Event Applications/i) && has(/My Events/i)) {
    const stores = words(".navbar-text").filter(t => /^P9 Card Game\b/i.test(t));
    if (stores.length && location.hash.startsWith("#/my_event_list") && words("h2").includes("My Event List")) {
      const games = words(".calendar-nav-gametitle");
      const list = verified("event_list", stores);
      if (games.length) list.games = games;
      const rows = visible(".calendar-list-event");
      if (rows.length) list.visibleEventRows = rows.length;
      return list;
    }
    if (stores.length && has(/Home|Information/i)) return verified("organizer_dashboard", stores);
  }
  if (host === "rgn.playriftbound.com" && /^\/[\w-]+\/org\/[\w-]+\/events\/?$/.test(path) &&
      has(/Manage Organization/i) && has(/Add Event/i) && has(/Upcoming Events/i)) {
    const stores = words("h1").filter(t => /^P9 Card Game\b/i.test(t));
    if (stores.length) return verified("event_list", stores);
  }
  if (host === "play.elestrals.com" && document.querySelector('a[href*="/api/auth/signout"]') &&
      (has(/Happy Clashing[,! ]+\S/i) || words("a").includes("Logout") ||
       visible('nav button[aria-haspopup="menu"]').some(b => b.querySelector("img")))) {
    return verified("personal_account");
  }
  if (has(/verify you are human|verify that you are human|are you a human|security checkpoint|access denied|you have been blocked/i)) {
    return { ...result, view: "browser_check" };
  }
  if (visible('iframe[title*="challenge" i]').some(el => el.clientHeight > 100)) {
    return { ...result, view: "browser_check" };
  }
  if (has(/verification code|one.time (code|password)|two.factor authentication/i) &&
      visible('input[autocomplete="one-time-code"],input[name*="code" i]').length) {
    return { ...result, view: "verification_required" };
  }
  if (visible('input[type="password"]').length || has(/log in to|sign in to|log into|log in w\//i)) {
    return { ...result, login: "signed_out", view: "sign_in" };
  }
  return result;
}
