const SOURCE_LABELS = {
  migogaalborg: "MigogAalborg",
  migog: "Migog",
  musikkenshus: "Musikkens Hus",
  huset: "Huset",
  skraaen: "Skråen",
  motivu: "Motivu",
  ticketmaster: "Ticketmaster",
  instagram: "Instagram",
  website: "Butik",
  community: "Lokal tip",
  mock: "Eksempel",
};

const CATEGORY_LABELS = {
  all: "Alle",
  music: "Musik",
  sport: "Sport",
  comedy: "Comedy",
  culture: "Kultur",
  food: "Mad & drikke",
  family: "Familie",
  creative: "Kreativt",
  other: "Andet",
};

const CITY_PROFILES = {
  Aalborg: { lat: 57.0488, lon: 9.9217 },
  Aarhus: { lat: 56.1629, lon: 10.2039 },
  Odense: { lat: 55.4038, lon: 10.4024 },
  København: { lat: 55.6761, lon: 12.5683 },
};

const LIVE_CITIES = new Set(["aalborg", "aarhus", "odense", "københavn"]);

const state = {
  city: "Aalborg",
  category: "all",
  view: "today",
  search: "",
  allEvents: [],
  categories: [],
};

const els = {
  city: document.getElementById("city"),
  search: document.getElementById("search"),
  todayStat: document.getElementById("today-stat"),
  weekStat: document.getElementById("week-stat"),
  totalStat: document.getElementById("total-stat"),
  resultCount: document.getElementById("result-count"),
  categoryFilters: document.getElementById("category-filters"),
  featuredGrid: document.getElementById("featured-grid"),
  eventGroups: document.getElementById("event-groups"),
  viewTitle: document.getElementById("view-title"),
  viewHint: document.getElementById("view-hint"),
  emptyState: document.getElementById("empty-state"),
  emptyTitle: document.getElementById("empty-title"),
  emptyMessage: document.getElementById("empty-message"),
  emptyAction: document.getElementById("empty-action"),
  loading: document.getElementById("loading"),
  resetFilters: document.getElementById("reset-filters"),
  locationButton: document.getElementById("location-button"),
  locationStatus: document.getElementById("location-status"),
  dataBadge: document.getElementById("data-badge"),
  workflowBadge: document.getElementById("workflow-badge"),
  viewButtons: document.querySelectorAll(".view-btn"),
};

function normalizeText(value) {
  return String(value ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

function setLocationStatus(message = "") {
  els.locationStatus.textContent = message;
}

function updateHeroBadges() {
  const isLiveCity = LIVE_CITIES.has(normalizeText(state.city));
  els.dataBadge.textContent = isLiveCity
    ? `Live data i ${state.city}`
    : `Demo-data i ${state.city}`;
  els.workflowBadge.textContent = isLiveCity
    ? "Hurtige filtre og dags-overblik"
    : "Hurtige filtre og lokale forslag";
}

function distanceSquared(first, second) {
  const latDiff = first.lat - second.lat;
  const lonDiff = first.lon - second.lon;
  return latDiff * latDiff + lonDiff * lonDiff;
}

function getNearestCity(latitude, longitude) {
  const position = { lat: latitude, lon: longitude };
  return Object.entries(CITY_PROFILES).reduce(
    (best, [city, coordinates]) => {
      const score = distanceSquared(position, coordinates);
      if (!best || score < best.score) {
        return { city, score };
      }
      return best;
    },
    null
  )?.city;
}

function formatDateLabel(date) {
  return date.toLocaleDateString("da-DK", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
}

function formatSectionDate(date) {
  return date.toLocaleDateString("da-DK", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

function formatTime(dateLike) {
  return new Date(dateLike).toLocaleTimeString("da-DK", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function isSameDay(first, second) {
  return (
    first.getFullYear() === second.getFullYear() &&
    first.getMonth() === second.getMonth() &&
    first.getDate() === second.getDate()
  );
}

function isToday(isoString) {
  return isSameDay(new Date(isoString), new Date());
}

function isThisWeek(isoString) {
  const eventDate = new Date(isoString);
  const today = new Date();
  const weekStart = new Date(today);
  weekStart.setHours(0, 0, 0, 0);
  const weekEnd = new Date(weekStart);
  weekEnd.setDate(weekStart.getDate() + 7);
  return eventDate >= weekStart && eventDate < weekEnd;
}

function localDateKey(dateLike) {
  const date = new Date(dateLike);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function eventRange(event) {
  const startLabel = formatTime(event.start);
  if (!event.end) {
    return startLabel;
  }

  const start = new Date(event.start);
  const end = new Date(event.end);
  if (!isSameDay(start, end)) {
    return `${startLabel} - ${formatTime(event.end)}`;
  }

  return `${startLabel} - ${formatTime(event.end)}`;
}

function eventSearchText(event) {
  return normalizeText(
    [
      event.title,
      event.description,
      event.venue,
      event.city,
      event.address,
      event.source,
      CATEGORY_LABELS[event.category] || event.category,
    ]
      .filter(Boolean)
      .join(" ")
  );
}

function getVisibleEvents() {
  const searchValue = normalizeText(state.search);

  return state.allEvents.filter((event) => {
    if (normalizeText(event.city) !== normalizeText(state.city)) {
      return false;
    }

    if (state.category !== "all" && event.category !== state.category) {
      return false;
    }

    if (searchValue && !eventSearchText(event).includes(searchValue)) {
      return false;
    }

    return true;
  });
}

function groupByDate(events) {
  const groups = new Map();

  events.forEach((event) => {
    const key = localDateKey(event.start);
    if (!groups.has(key)) {
      groups.set(key, []);
    }
    groups.get(key).push(event);
  });

  return [...groups.entries()].map(([key, groupedEvents]) => ({
    date: new Date(`${key}T00:00:00`),
    events: groupedEvents,
  }));
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function buildEventCard(event) {
  const tag = CATEGORY_LABELS[event.category] || event.category;
  const sourceLabel = SOURCE_LABELS[event.source] || event.source;
  const timeLabel = isToday(event.start)
    ? eventRange(event)
    : `${formatSectionDate(new Date(event.start))} · ${eventRange(event)}`;

  const template = `
    <article class="event-card${event.featured ? " featured" : ""}">
      <div class="event-card-inner">
        <div class="event-card-head">
          <div class="event-card-copy">
            <p class="event-card-kicker">${isToday(event.start) ? "I dag" : formatSectionDate(new Date(event.start))}</p>
            <h3>${escapeHtml(event.title)}</h3>
          </div>
          <span class="category-tag">${escapeHtml(tag)}</span>
        </div>
        <div class="event-meta">
          <span class="meta-pill meta-time">${escapeHtml(timeLabel)}</span>
          <span class="meta-pill">${escapeHtml(event.venue)}</span>
          <span class="meta-pill">${escapeHtml(sourceLabel)}</span>
        </div>
        ${event.description ? `<p class="description">${escapeHtml(event.description)}</p>` : ""}
        <div class="event-footer">
          ${event.price ? `<span class="price">${escapeHtml(event.price)}</span>` : "<span></span>"}
          <span class="event-link">${event.url ? "Åbn event" : "Kunne være lokalt tip"}</span>
        </div>
      </div>
    </article>
  `;

  if (!event.url) {
    const wrapper = document.createElement("div");
    wrapper.innerHTML = template;
    return wrapper.firstElementChild;
  }

  const link = document.createElement("a");
  link.href = event.url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.className = "event-link-wrap";
  link.innerHTML = template;
  return link;
}

function renderFilters() {
  const searchableEvents = state.allEvents.filter(
    (event) =>
      normalizeText(event.city) === normalizeText(state.city) &&
      (!state.search || eventSearchText(event).includes(normalizeText(state.search)))
  );

  const categoryCounts = new Map();
  searchableEvents.forEach((event) => {
    categoryCounts.set(event.category, (categoryCounts.get(event.category) || 0) + 1);
  });

  els.categoryFilters.innerHTML = "";

  const categories = [{ id: "all", label: "Alle" }, ...state.categories];
  categories.forEach((category) => {
    const count = category.id === "all" ? searchableEvents.length : categoryCounts.get(category.id) || 0;
    const button = document.createElement("button");
    button.type = "button";
    button.className = `filter-chip${state.category === category.id ? " active" : ""}`;
    button.setAttribute("aria-pressed", state.category === category.id ? "true" : "false");
    button.dataset.category = category.id;
    button.textContent = count ? `${category.label} · ${count}` : category.label;
    button.addEventListener("click", () => {
      state.category = category.id;
      renderFilters();
      renderEvents();
    });
    els.categoryFilters.appendChild(button);
  });
}

function renderStats(filteredEvents) {
  const todayEvents = filteredEvents.filter((event) => isToday(event.start));
  const weekEvents = filteredEvents.filter((event) => isThisWeek(event.start));

  els.todayStat.textContent = String(todayEvents.length);
  els.weekStat.textContent = String(weekEvents.length);
  els.totalStat.textContent = String(filteredEvents.length);
  els.resultCount.textContent = String(filteredEvents.length);
}

function renderEventGroups(events) {
  els.eventGroups.innerHTML = "";

  if (events.length === 0) {
    return;
  }

  if (state.view === "today") {
    const section = document.createElement("section");
    section.className = "day-group";
    section.innerHTML = `
      <div class="day-group-head">
        <div>
          <p class="section-label">I dag</p>
          <h3>${formatDateLabel(new Date())}</h3>
        </div>
        <span class="count-badge">${events.length}</span>
      </div>
    `;

    const list = document.createElement("div");
    list.className = "event-list";
    events.forEach((event) => list.appendChild(buildEventCard(event)));
    section.appendChild(list);
    els.eventGroups.appendChild(section);
    return;
  }

  const groups = groupByDate(events);
  groups.forEach((group) => {
    const section = document.createElement("section");
    section.className = "day-group";
    section.innerHTML = `
      <div class="day-group-head">
        <div>
          <p class="section-label">Kommende</p>
          <h3>${formatSectionDate(group.date)}</h3>
        </div>
        <span class="count-badge">${group.events.length}</span>
      </div>
    `;

    const list = document.createElement("div");
    list.className = "event-list";
    group.events.forEach((event) => list.appendChild(buildEventCard(event)));
    section.appendChild(list);
    els.eventGroups.appendChild(section);
  });
}

function renderFeatured(events) {
  els.featuredGrid.innerHTML = "";

  const featured = events.filter((event) => event.featured);
  const picks = featured.length > 0 ? featured : events.slice(0, 2);

  picks.slice(0, 2).forEach((event) => {
    els.featuredGrid.appendChild(buildEventCard(event));
  });

  return picks.slice(0, 2);
}

function renderViewCopy(hasEvents) {
  if (state.view === "today") {
    els.viewTitle.textContent = hasEvents ? "Dagens bedste valg" : "Ingen events i dag";
    els.viewHint.textContent = hasEvents
      ? "Hurtigt overblik over det, der er værd at række ud efter i dag."
      : "Prøv at skifte til kommende events, eller fjern et filter.";
    return;
  }

  els.viewTitle.textContent = hasEvents ? "Kommende events" : "Ingen kommende events";
  els.viewHint.textContent = hasEvents
    ? "Events grupperet efter dag, så du hurtigt kan skimme næste mulighed."
    : "Prøv en anden kategori, eller vælg en by med flere events.";
}

function applyCity(city, message = "") {
  state.city = city;
  els.city.value = city;
  updateHeroBadges();
  setLocationStatus(message);
  loadEvents();
}

function findCityFromLocation() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("Din browser understøtter ikke placering."));
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        const nearestCity = getNearestCity(
          position.coords.latitude,
          position.coords.longitude
        );

        if (!nearestCity) {
          reject(new Error("Jeg kunne ikke finde en passende by."));
          return;
        }

        resolve(nearestCity);
      },
      () => {
        reject(new Error("Placering blev ikke delt."));
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 }
    );
  });
}

function renderEvents() {
  const visibleEvents = getVisibleEvents();
  const todayEvents = visibleEvents.filter((event) => isToday(event.start));
  const upcomingEvents = visibleEvents.filter((event) => !isToday(event.start));
  const sectionEvents = state.view === "today" ? todayEvents : upcomingEvents;

  renderStats(visibleEvents);
  renderViewCopy(sectionEvents.length > 0);
  const featuredEvents = renderFeatured(sectionEvents);
  const groupedEvents =
    featuredEvents.length > 0
      ? sectionEvents.filter(
          (event) => !featuredEvents.some((featured) => featured.id === event.id)
        )
      : sectionEvents;

  renderEventGroups(groupedEvents);

  const showEmpty = sectionEvents.length === 0;
  els.emptyState.classList.toggle("hidden", !showEmpty);

  if (showEmpty) {
    if (state.view === "today" && upcomingEvents.length > 0) {
      els.emptyTitle.textContent = "Der er intet i dag med de filtre";
      els.emptyMessage.textContent =
        "Der findes kommende events, men ikke noget i dag lige nu. Prøv visningen Kommende.";
      els.emptyAction.textContent = "Vis kommende";
      els.emptyAction.dataset.action = "upcoming";
    } else {
      els.emptyTitle.textContent = "Ingen events matcher dine filtre";
      els.emptyMessage.textContent =
        "Prøv at fjerne søgningen, vælge en anden kategori eller skift by.";
      els.emptyAction.textContent = "Nulstil filtre";
      els.emptyAction.dataset.action = "reset";
    }
  }
}

async function loadCategories() {
  const response = await fetch("/api/categories");
  const data = await response.json();
  state.categories = data.categories;
  renderFilters();
}

async function loadEvents() {
  els.loading.classList.remove("hidden");
  els.emptyState.classList.add("hidden");

  try {
    const params = new URLSearchParams({ city: state.city });
    const response = await fetch(`/api/events?${params.toString()}`);
    if (!response.ok) {
      throw new Error("Kunne ikke hente events");
    }

    const data = await response.json();
    state.allEvents = data.events;
    renderFilters();
    renderEvents();
  } catch (error) {
    els.emptyTitle.textContent = "Noget gik galt";
    els.emptyMessage.textContent =
      "Tjek at serveren kører, og prøv igen om lidt.";
    els.emptyAction.textContent = "Prøv igen";
    els.emptyAction.dataset.action = "reload";
    els.emptyState.classList.remove("hidden");
  } finally {
    els.loading.classList.add("hidden");
  }
}

els.city.addEventListener("change", () => {
  applyCity(els.city.value);
});

els.search.addEventListener("input", () => {
  state.search = els.search.value.trim();
  renderFilters();
  renderEvents();
});

els.viewButtons.forEach((button) => {
  button.addEventListener("click", () => {
    state.view = button.dataset.view;
    els.viewButtons.forEach((other) => other.classList.toggle("active", other === button));
    renderEvents();
  });
});

function resetFilters() {
  state.category = "all";
  state.search = "";
  state.view = "today";
  els.search.value = "";
  els.viewButtons.forEach((button) =>
    button.classList.toggle("active", button.dataset.view === state.view)
  );
  renderFilters();
  renderEvents();
}

els.resetFilters.addEventListener("click", resetFilters);
els.locationButton.addEventListener("click", async () => {
  els.locationButton.disabled = true;
  els.locationButton.textContent = "Finder nærmeste by...";
  setLocationStatus("");

  try {
    const nearestCity = await findCityFromLocation();
    applyCity(nearestCity, `Jeg foreslår ${nearestCity} ud fra din placering.`);
  } catch (error) {
    setLocationStatus(error.message || "Kunne ikke bruge din placering.");
  } finally {
    els.locationButton.disabled = false;
    els.locationButton.textContent = "Brug min placering";
  }
});
els.emptyAction.addEventListener("click", () => {
  if (els.emptyAction.dataset.action === "upcoming") {
    state.view = "upcoming";
    els.viewButtons.forEach((button) =>
      button.classList.toggle("active", button.dataset.view === state.view)
    );
    renderEvents();
    return;
  }

  if (els.emptyAction.dataset.action === "reload") {
    loadEvents();
    return;
  }

  resetFilters();
});

els.todayStat.textContent = "0";
els.weekStat.textContent = "0";
els.totalStat.textContent = "0";
updateHeroBadges();
setLocationStatus("");

loadCategories();
loadEvents();
